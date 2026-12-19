"""report.json and report.md."""
import json
from pathlib import Path

MEANING = {
    ("visitors", "ok"): "every visitor is near its spot",
    ("visitors", "missing"): "a visitor isn't shown",
    ("visitors", "misplaced"): "a visitor is far from its spot",
    ("place", "ok"): "setting and light match the note",
    ("place", "wrong"): "setting or light doesn't match the note",
}


def passed(r):
    return r.get("error") is None and r["visitors"] == "ok" and r["place"] == "ok"


def summary(results):
    n = len(results)
    err = sum(1 for r in results if r.get("error"))
    ok = sum(1 for r in results if passed(r))
    return {"shots": n, "pass": ok, "fail": n - ok - err, "error": err}


def build(results, meta):
    return {"tool": "vj", **meta, "summary": summary(results), "results": results}


def to_markdown(rep):
    s = rep["summary"]
    lines = [
        "# vj report",
        "",
        f"Model {rep['model']} · {rep['backend']} {rep['precision']} on {rep['device']} · vj {rep['vj_version']}",
        "",
        f"**{s['pass']} of {s['shots']} pass**" + (f" · {s['fail']} fail" if s["fail"] else "")
        + (f" · {s['error']} error" if s["error"] else ""),
        "",
        "| Shot | Result | Visitors | Place |",
        "|---|---|---|---|",
    ]
    for r in rep["results"]:
        if r.get("error"):
            lines.append(f"| `{r['shot']}` | error | {r['error']} | |")
            continue
        res = "pass" if passed(r) else "**fail**"
        v = f"{r['visitors']}: {MEANING[('visitors', r['visitors'])]}"
        p = f"{r['place']}: {MEANING[('place', r['place'])]}"
        lines.append(f"| `{r['shot']}` | {res} | {v} | {p} |")
    if any(r.get("fallback") for r in rep["results"]):
        lines += ["", "Some answers weren't clean JSON and were read by keyword (`fallback` in report.json)."]
    lines += [
        "",
        "A small model judged these shots; it can be wrong. Accuracy by game is in the repo's RESULTS.md.",
        "",
    ]
    return "\n".join(lines)


def write(rep, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(rep, indent=2) + "\n")
    (out / "report.md").write_text(to_markdown(rep))
    return out / "report.json", out / "report.md"
