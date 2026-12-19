"""The prompt the model was trained with, and how its answer is read.

RUBRIC and note_text must match notebooks/make_nb2.py exactly: the model only
knows this wording.
"""
import json
import re

RUBRIC = '''You judge one game screenshot against a short note.
The note's place: setting is outdoor, indoor, underground (cave, mine, cellar, dungeon) or water (on or at water: open water, a pond or pool in view, standing in water); light is lit or dark (night, or lights out).
The note's visitors: players from other games who should be visible. Each has a name and a spot (x, y): where its feet should be, as fractions of the picture's width and height (0,0 = top left).
A visitor is a character figure with a name tag "name · game" near it. The figure tagged "(you)" is the camera player, not a visitor. Figures without a visitor's name are the game's own characters: ignore them.
visitors: ok = every listed visitor is visible within about 15% of the picture from its spot; missing = at least one is not shown anywhere; misplaced = all are shown but at least one is far from its spot.
place: ok = the picture looks like the setting and light in the note; wrong = it doesn't.
Answer with one JSON object only: {"visitors": "ok|missing|misplaced", "place": "ok|wrong"}'''

LAB_V = ("ok", "missing", "misplaced")
LAB_P = ("ok", "wrong")
UNKNOWN_GAME = "another game"
# Training frames were 960x540; bigger shots are scaled down to fit this box.
MAX_SIZE = (960, 540)


def note_text(n):
    vs = "; ".join(
        f"{v['name']} (from {v.get('from', UNKNOWN_GAME)}) at ({v['x']:.2f}, {v['y']:.2f})"
        for v in n["visitors"]
    )
    return f"place: setting={n['setting']}, light={n['light']}\nvisitors: {vs}"


def user_text(n):
    return RUBRIC + "\n\nNote:\n" + note_text(n)


def parse(t):
    """Read the model's answer. Returns (visitors, place, fallback).

    fallback is True when the answer wasn't the expected JSON and a keyword
    guess was used instead.
    """
    m = re.search(r"\{.*?\}", t or "", re.S)
    v = p = None
    fell = False
    if m:
        try:
            d = json.loads(m.group(0))
            v, p = d.get("visitors"), d.get("place")
        except Exception:
            pass
    t = t or ""
    if v not in LAB_V:
        v = next((x for x in ("misplaced", "missing", "ok") if x in t), "ok")
        fell = True
    if p not in LAB_P:
        p = "wrong" if "wrong" in t else "ok"
        fell = True
    return v, p, fell


def prepare_image(path):
    """Open a screenshot as RGB, scaled down to fit the training size."""
    from PIL import Image

    im = Image.open(path).convert("RGB")
    if im.width > MAX_SIZE[0] or im.height > MAX_SIZE[1]:
        im.thumbnail(MAX_SIZE, Image.LANCZOS)
    return im
