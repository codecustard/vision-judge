"""vj check: judge game screenshots against vj-note/0 notes."""
import argparse
import sys
import time
from pathlib import Path

from . import __version__, backends, model, note, report
from .prompt import parse

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp"}


def log(msg):
    print(f"vj: {msg}", file=sys.stderr)


def collect(paths, note_path):
    """List (shot, note file) pairs. A shot uses <name>.json next to it, else --note."""
    shots = []
    for p in map(Path, paths):
        if p.is_dir():
            shots += sorted(f for f in p.iterdir() if f.suffix.lower() in IMAGE_EXT)
        elif p.exists():
            shots.append(p)
        else:
            raise SystemExit(f"vj: not found: {p}")
    if not shots:
        raise SystemExit("vj: no screenshots found (.png, .jpg, .jpeg, .webp)")
    pairs = []
    for s in shots:
        side = s.with_suffix(".json")
        n = Path(note_path) if note_path else side if side.exists() else None
        if n is None:
            raise SystemExit(f"vj: no note for {s}: add {side.name} next to it or pass --note")
        pairs.append((s, n))
    return pairs


def check(args):
    pairs = collect(args.paths, args.note)
    notes = {}
    for _, n in pairs:  # validate every note before loading the model
        if n not in notes:
            try:
                notes[n] = note.load(n)
            except (note.NoteError, OSError) as e:
                raise SystemExit(f"vj: {e}")
    device = backends.pick_device(args.device)
    source = model.resolve_source(args.model_source)
    try:
        be = backends.load(device, args.model, source, log, threads=args.threads)
    except model.ModelError as e:
        raise SystemExit(f"vj: {e}")
    results = []
    try:
        for i, (shot, n) in enumerate(pairs, 1):
            t = time.time()
            r = {"shot": str(shot), "note": str(n)}
            try:
                raw = be.ask(shot, notes[n])
                v, p, fell = parse(raw)
                r.update(visitors=v, place=p, fallback=fell, raw=raw)
            except Exception as e:  # one bad shot shouldn't lose the rest
                r.update(error=f"{type(e).__name__}: {e}")
            r["seconds"] = round(time.time() - t, 2)
            results.append(r)
            tag = r.get("error") or ("pass" if report.passed(r) else f"fail (visitors {r['visitors']}, place {r['place']})")
            log(f"[{i}/{len(pairs)}] {shot.name}: {tag}")
    finally:
        be.close()
    rep = report.build(results, {
        "vj_version": __version__, "model": args.model, "device": device,
        "backend": be.name, "precision": be.precision,
    })
    j, m = report.write(rep, args.out)
    s = rep["summary"]
    print(f"{s['pass']}/{s['shots']} pass · {j} · {m}")
    if s["error"]:
        return 2
    return 1 if s["fail"] else 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="vj", description="Check game screenshots against a note (vj-note/0).")
    ap.add_argument("--version", action="version", version=f"vj {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="judge screenshots; writes report.json and report.md")
    c.add_argument("paths", nargs="+", help="screenshots and/or folders of screenshots")
    c.add_argument("--note", help="note for every shot (default: <shot>.json next to each shot)")
    c.add_argument("--out", default=".", help="folder for report.json and report.md (default: here)")
    c.add_argument("--device", choices=backends.DEVICES, default="auto",
                   help="auto (default): cuda if there's an NVIDIA GPU, metal on Apple Silicon, else cpu")
    c.add_argument("--model", default=model.DEFAULT_MODEL, choices=sorted(model.MANIFEST), help="model version")
    c.add_argument("--model-source", help="folder or URL holding the model files (overrides VJ_MODEL_SOURCE and config)")
    c.add_argument("--threads", type=int, help="CPU threads for llama.cpp (default: its own choice)")
    args = ap.parse_args(argv)
    return check(args)


if __name__ == "__main__":
    sys.exit(main())
