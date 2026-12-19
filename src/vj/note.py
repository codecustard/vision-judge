"""vj-note/0: what a screenshot should show. See docs/vj-note.md."""
import json
from pathlib import Path

FORMAT = "vj-note/0"
SETTINGS = ("outdoor", "indoor", "underground", "water")
LIGHTS = ("lit", "dark")

SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "$id": "https://raw.githubusercontent.com/codecustard/vision-judge/main/docs/vj-note.schema.json",
    "title": "vj-note/0",
    "type": "object",
    "required": ["setting", "light", "visitors"],
    "additionalProperties": False,
    "properties": {
        "format": {"const": FORMAT},
        "setting": {"enum": list(SETTINGS)},
        "light": {"enum": list(LIGHTS)},
        "visitors": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["name", "x", "y"],
                "additionalProperties": False,
                "properties": {
                    "name": {"type": "string", "minLength": 1},
                    "from": {"type": "string", "minLength": 1},
                    "x": {"type": "number", "minimum": 0, "maximum": 1},
                    "y": {"type": "number", "minimum": 0, "maximum": 1},
                },
            },
        },
    },
}


class NoteError(ValueError):
    pass


def validate(n, where="note"):
    """Check a note dict by hand (no jsonschema dependency). Returns the note."""
    def bad(msg):
        raise NoteError(f"{where}: {msg}")
    if not isinstance(n, dict):
        bad("must be a JSON object")
    extra = set(n) - {"format", "setting", "light", "visitors"}
    if extra:
        bad(f"unknown field(s): {', '.join(sorted(extra))}")
    if "format" in n and n["format"] != FORMAT:
        bad(f"format must be {FORMAT!r}, got {n['format']!r}")
    if n.get("setting") not in SETTINGS:
        bad(f"setting must be one of {', '.join(SETTINGS)}")
    if n.get("light") not in LIGHTS:
        bad(f"light must be one of {', '.join(LIGHTS)}")
    vs = n.get("visitors")
    if not isinstance(vs, list):
        bad("visitors must be a list (it can be empty)")
    for i, v in enumerate(vs):
        w = f"visitors[{i}]"
        if not isinstance(v, dict):
            bad(f"{w} must be an object")
        extra = set(v) - {"name", "from", "x", "y"}
        if extra:
            bad(f"{w}: unknown field(s): {', '.join(sorted(extra))}")
        if not isinstance(v.get("name"), str) or not v["name"]:
            bad(f"{w}.name must be a non-empty string")
        if "from" in v and (not isinstance(v["from"], str) or not v["from"]):
            bad(f"{w}.from must be a non-empty string")
        for k in ("x", "y"):
            x = v.get(k)
            if isinstance(x, bool) or not isinstance(x, (int, float)) or not 0 <= x <= 1:
                bad(f"{w}.{k} must be a number from 0 to 1 (a fraction of the picture)")
    return n


def load(path):
    p = Path(path)
    try:
        n = json.loads(p.read_text())
    except json.JSONDecodeError as e:
        raise NoteError(f"{p}: not valid JSON ({e})") from None
    return validate(n, str(p))
