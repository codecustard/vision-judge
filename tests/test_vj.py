import json
import os
import shutil
import stat
import sys
from pathlib import Path

import pytest
from PIL import Image

from vj import backends, cli, model, note, prompt, report

HERE = Path(__file__).parent
FIX = HERE / "fixtures"


# ---------- note ----------

def good():
    return json.loads((FIX / "shot.json").read_text())


def test_fixture_note_is_valid():
    assert note.load(FIX / "shot.json")["setting"] == "outdoor"


def test_examples_in_docs_are_valid():
    text = (HERE.parent / "docs" / "vj-note.md").read_text()
    blocks = [b.split("```", 1)[0] for b in text.split("```json\n")[1:]]
    notes = [json.loads(b) for b in blocks]
    examples = [n for n in notes if "$schema" not in n]
    assert len(examples) >= 2
    for n in examples:
        note.validate(n)


def test_schema_in_docs_matches_code():
    text = (HERE.parent / "docs" / "vj-note.md").read_text()
    blocks = [json.loads(b.split("```", 1)[0]) for b in text.split("```json\n")[1:]]
    assert note.SCHEMA in blocks


@pytest.mark.parametrize("change, msg", [
    ({"setting": "space"}, "setting"),
    ({"light": "dim"}, "light"),
    ({"visitors": None}, "visitors"),
    ({"extra": 1}, "unknown field"),
    ({"format": "vj-note/9"}, "format"),
])
def test_bad_notes(change, msg):
    n = {**good(), **change}
    with pytest.raises(note.NoteError, match=msg):
        note.validate(n)


@pytest.mark.parametrize("v, msg", [
    ({"name": "a", "x": 1.2, "y": 0.5}, "x"),
    ({"name": "a", "x": 0.2}, "y"),
    ({"name": "", "x": 0.2, "y": 0.5}, "name"),
    ({"name": "a", "x": True, "y": 0.5}, "x"),
    ({"name": "a", "x": 0.2, "y": 0.5, "z": 1}, "unknown field"),
])
def test_bad_visitors(v, msg):
    with pytest.raises(note.NoteError, match=msg):
        note.validate({**good(), "visitors": [v]})


def test_empty_visitors_ok():
    note.validate({"setting": "water", "light": "dark", "visitors": []})


# ---------- prompt ----------

def test_note_text_matches_training_format():
    # Same string the training notebook builds for this note.
    n = {"setting": "outdoor", "light": "dark",
         "visitors": [{"name": "lark", "from": "tiny-mmo", "x": 0.828, "y": 0.79}]}
    assert prompt.note_text(n) == "place: setting=outdoor, light=dark\nvisitors: lark (from tiny-mmo) at (0.83, 0.79)"


def test_note_text_without_from():
    n = {"setting": "indoor", "light": "lit", "visitors": [{"name": "bix", "x": 0.5, "y": 0.5}]}
    assert "bix (from another game)" in prompt.note_text(n)


def test_rubric_matches_notebook():
    src = (HERE.parent / "notebooks" / "make_nb2.py").read_text()
    assert prompt.RUBRIC in src.replace("\\n", "\n") or prompt.RUBRIC in src


@pytest.mark.parametrize("raw, want", [
    ('{"visitors": "ok", "place": "ok"}', ("ok", "ok", False)),
    ('x {"visitors": "misplaced", "place": "wrong"} y', ("misplaced", "wrong", False)),
    ("visitors missing, place wrong", ("missing", "wrong", True)),
    ("", ("ok", "ok", True)),
])
def test_parse(raw, want):
    assert prompt.parse(raw) == want


def test_prepare_image_scales_down(tmp_path):
    p = tmp_path / "big.png"
    Image.new("RGB", (1920, 1080)).save(p)
    assert prompt.prepare_image(p).size == (960, 540)
    assert prompt.prepare_image(FIX / "shot.png").size == (64, 36)


# ---------- model files ----------

@pytest.fixture
def fake_model(tmp_path, monkeypatch):
    """A fake model version whose files live in a local folder."""
    src = tmp_path / "src" / "v9"
    files = {"vj-v9-Q4_K_M.gguf": b"weights", "mmproj-vj-v9-F16.gguf": b"vision"}
    man = {}
    for name, data in files.items():
        (src / name).parent.mkdir(parents=True, exist_ok=True)
        (src / name).write_bytes(data)
        import hashlib
        man[name] = (len(data), hashlib.sha256(data).hexdigest())
    monkeypatch.setitem(model.MANIFEST, "v9", {"gguf": man, "lora": {}})
    monkeypatch.setenv("VJ_CACHE", str(tmp_path / "cache"))
    return str(tmp_path / "src" / "{version}")


def test_ensure_copies_and_verifies(fake_model, tmp_path):
    got = model.ensure("v9", "gguf", fake_model, log=lambda m: None)
    assert got["vj-v9-Q4_K_M.gguf"].read_bytes() == b"weights"
    # second call uses the cache: no log lines
    seen = []
    model.ensure("v9", "gguf", fake_model, log=seen.append)
    assert seen == []


def test_ensure_rejects_bad_sha(fake_model, tmp_path):
    (tmp_path / "src" / "v9" / "vj-v9-Q4_K_M.gguf").write_bytes(b"tampered")
    with pytest.raises(model.ModelError, match="sha256 mismatch"):
        model.ensure("v9", "gguf", fake_model, log=lambda m: None)
    assert not (tmp_path / "cache" / "v9" / "vj-v9-Q4_K_M.gguf").exists()


def test_source_precedence(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.delenv("VJ_MODEL_SOURCE", raising=False)
    assert model.resolve_source() == model.DEFAULT_SOURCE
    (tmp_path / "vj").mkdir()
    (tmp_path / "vj" / "config.toml").write_text('source = "/models/vj/{version}"\n')
    assert model.resolve_source() == "/models/vj/{version}"
    monkeypatch.setenv("VJ_MODEL_SOURCE", "/env")
    assert model.resolve_source() == "/env"
    assert model.resolve_source("/cli") == "/cli"


def test_real_manifest_is_complete():
    v = model.MANIFEST[model.DEFAULT_MODEL]
    assert any(n.startswith("mmproj") for n in v["gguf"]) and len(v["gguf"]) == 2
    assert "lora/adapter_model.safetensors" in v["lora"]
    for kind in v.values():
        for size, digest in kind.values():
            assert size > 0 and len(digest) == 64


# ---------- device ----------

def test_pick_device(monkeypatch):
    assert backends.pick_device("cpu") == "cpu"
    monkeypatch.setattr(backends, "has_cuda", lambda: True)
    assert backends.pick_device() == "cuda"
    monkeypatch.setattr(backends, "has_cuda", lambda: False)
    monkeypatch.setattr(backends, "is_apple_silicon", lambda: True)
    assert backends.pick_device() == "metal"
    monkeypatch.setattr(backends, "is_apple_silicon", lambda: False)
    assert backends.pick_device() == "cpu"


# ---------- CLI with a mocked model ----------

class FakeBackend:
    name, precision = "fake", "none"

    def __init__(self, answers):
        self.answers = answers
        self.closed = False

    def ask(self, shot, n):
        a = self.answers[Path(shot).name]
        if isinstance(a, Exception):
            raise a
        return a

    def close(self):
        self.closed = True


def run_cli(monkeypatch, answers, argv):
    fb = FakeBackend(answers)
    monkeypatch.setattr(backends, "load", lambda *a, **k: fb)
    return cli.main(argv), fb


def test_check_one_shot_passes(monkeypatch, tmp_path):
    code, fb = run_cli(monkeypatch, {"shot.png": '{"visitors": "ok", "place": "ok"}'},
                       ["check", str(FIX / "shot.png"), "--note", str(FIX / "shot.json"),
                        "--out", str(tmp_path), "--device", "cpu"])
    assert code == 0 and fb.closed
    rep = json.loads((tmp_path / "report.json").read_text())
    assert rep["summary"] == {"shots": 1, "pass": 1, "fail": 0, "error": 0}
    assert rep["device"] == "cpu" and rep["model"] == model.DEFAULT_MODEL
    assert "1 of 1 pass" in (tmp_path / "report.md").read_text()


def test_check_folder_pairs_notes_and_fails(monkeypatch, tmp_path):
    d = tmp_path / "shots"
    d.mkdir()
    for s in ("a", "b"):
        shutil.copy(FIX / "shot.png", d / f"{s}.png")
        shutil.copy(FIX / "shot.json", d / f"{s}.json")
    (d / "notes.txt").write_text("ignored")
    out = tmp_path / "out"
    code, _ = run_cli(monkeypatch, {"a.png": '{"visitors": "ok", "place": "ok"}',
                                    "b.png": '{"visitors": "missing", "place": "ok"}'},
                      ["check", str(d), "--out", str(out), "--device", "cpu"])
    assert code == 1
    rep = json.loads((out / "report.json").read_text())
    assert [r["visitors"] for r in rep["results"]] == ["ok", "missing"]
    md = (out / "report.md").read_text()
    assert "**fail**" in md and "a visitor isn't shown" in md


def test_check_error_on_one_shot_keeps_others(monkeypatch, tmp_path):
    d = tmp_path / "shots"
    d.mkdir()
    for s in ("a", "b"):
        shutil.copy(FIX / "shot.png", d / f"{s}.png")
    code, fb = run_cli(monkeypatch, {"a.png": RuntimeError("boom"), "b.png": '{"visitors": "ok", "place": "ok"}'},
                       ["check", str(d), "--note", str(FIX / "shot.json"), "--out", str(tmp_path), "--device", "cpu"])
    assert code == 2 and fb.closed
    rep = json.loads((tmp_path / "report.json").read_text())
    assert rep["summary"]["error"] == 1 and rep["summary"]["pass"] == 1


def test_missing_note_is_a_clear_error(monkeypatch, tmp_path):
    shutil.copy(FIX / "shot.png", tmp_path / "x.png")
    with pytest.raises(SystemExit, match="no note for"):
        run_cli(monkeypatch, {}, ["check", str(tmp_path / "x.png"), "--device", "cpu"])


def test_bad_note_fails_before_model_loads(monkeypatch, tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text('{"setting": "space", "light": "lit", "visitors": []}')
    monkeypatch.setattr(backends, "load", lambda *a, **k: pytest.fail("model loaded"))
    with pytest.raises(SystemExit, match="setting"):
        cli.main(["check", str(FIX / "shot.png"), "--note", str(bad)])


# ---------- llama.cpp path against a fake llama-server ----------

def test_llama_backend_end_to_end(fake_model, monkeypatch, tmp_path):
    exe = tmp_path / "llama-server"
    exe.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{HERE / "fake_llama_server.py"}" "$@"\n')
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("VJ_LLAMA_SERVER", str(exe))
    dark = tmp_path / "dark.json"
    dark.write_text(json.dumps({"setting": "outdoor", "light": "dark", "visitors": []}))
    out = tmp_path / "out"
    code = cli.main(["check", str(FIX / "shot.png"), "--note", str(dark), "--out", str(out),
                     "--device", "cpu", "--model", "v9", "--model-source", fake_model])
    assert code == 1
    r = json.loads((out / "report.json").read_text())["results"][0]
    assert (r["visitors"], r["place"], r["fallback"]) == ("missing", "wrong", False)
    assert json.loads((out / "report.json").read_text())["backend"] == "llama.cpp"
