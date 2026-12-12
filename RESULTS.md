# Results: dataset + baselines (step 1–2), Dec 12, 2026

Task: one game screenshot + a short note (what the place is, which visitors should be visible and where).
Two answers: **visitors** `ok / missing / misplaced`, **place** `ok / wrong`. Rubric: [judge/brief.md](judge/brief.md).

## Dataset
3,000 frames, 960×540, 1,000 per game. Private (other games' art); only code and numbers are here.

| Game | View | Drawn by | Settings drawn |
|---|---|---|---|
| Pixel Hop (ours, MIT) | side 2D | the real `side.html` (Continuum demo) in headless Chrome | outdoor, indoor, underground, water (real world records) |
| godot-tiny-mmo (our fork @ f4ed04f; art by permission) | top-down 2D | Godot 4.7 rig on the game's own maps + character sprites | outdoor (4 maps), indoor (6), underground (2); no water |
| Godot 3D Multiplayer Template (@ 51b2614) | 3D | Godot 4.7 rig on the template's arena, textures, robot | outdoor, indoor, underground, water (rooms built by the rig from the template's textures) |

**Labels come from the rigs' draw logs, not a model.** The note comes from a real world record (24 places in 6 records; `meaning()` gives setting, night → dark). The rig then draws either what the record says or a broken version, and logs what it drew where.

Broken cases, made on purpose:
- visitors: hide one (`missing`), or move one ≥ 0.3 of the frame away (`misplaced`); ok if each drawn visitor is within 0.15 of its spot.
- place: draw another setting, or flip lit ↔ dark.

| Label | Pixel Hop | tiny-mmo | 3D template |
|---|---|---|---|
| visitors ok / missing / misplaced | 526 / 235 / 239 | 503 / 260 / 237 | 509 / 231 / 260 |
| place ok / wrong setting / wrong light | 475 / 308 / 217 | 500 / 299 / 201 | 485 / 312 / 203 |

1–3 visitors per frame (575 / 1,236 / 1,189). Each frame also has the camera player tagged `(you)`, and tiny-mmo maps keep their own NPCs (distractors).
Log-derived visitor labels matched the intended fault on 3,000/3,000.

**Splits:** per game 70/15/15 (2,100 train / 450 val / 450 test). **Held-out game:** train on two games, test on all 1,000 frames of the third (all three folds reported).

## Baselines, in-game test (n = 450; 95% Wilson CIs)

| Method | Place | Visitors (3-way) | Both right |
|---|---|---|---|
| Majority class | 52.0% (47.4–56.6) | 52.2% (47.6–56.8) | 30.0% |
| Color histogram + logistic regression | 97.8% (96.0–98.8) | 62.4% (57.9–66.8) | 61.3% |
| **CLIP ViT-B/32 linear probe** | **99.3% (98.1–99.8)** | **80.7% (76.8–84.0)** | **80.0% (76.1–83.4)** |

CLIP probe, visitors by true label: ok 98.7%, missing 60.0%, misplaced 61.9%. It sees a figure on its spot well; it can't tell "one is gone" from "one moved".

## Frontier judge vs CLIP probe, same 180 test frames (60 per game)

| | Place | Visitors | Both right |
|---|---|---|---|
| **Frontier judge** (Claude Opus 5.5, cold, fixed rubric) | 91.7% (86.7–94.9) | **95.0% (90.8–97.3)** | **87.2% (81.6–91.3)** |
| CLIP probe | **99.4% (96.9–99.9)** | 80.0% (73.6–85.2) | 79.4% (73.0–84.7) |

- Frontier visitors by label: ok 93.5%, missing 100%, misplaced 92.3%. 7 of its 9 visitor errors are on the 3D template (small, far robots → "missing").
- Frontier place errors (15): mostly indoor vs underground in the 3D rig's rooms (both are boxes of the same textures), and Pixel Hop "water" records drawn as a cave with a pool. These are partly the rig's fault: the setting taxonomy is ambiguous there.
- Agreement frontier ↔ probe: place 91.1%, visitors 76.1%.

## Held-out game (the honest generalization number)

| Held out | CLIP place | CLIP visitors | Both | Histogram both | Majority both |
|---|---|---|---|---|---|
| Pixel Hop (n = 1,000) | 65.1% (62.1–68.0) | 52.4% (49.3–55.5) | 33.0% | 19.6% | 26.8% |
| tiny-mmo (n = 1,000) | 62.8% (59.8–65.7) | 25.9% (23.3–28.7) | 16.6% | 18.2% | 26.2% |
| 3D template (n = 1,000) | 59.0% (55.9–62.0) | 55.4% (52.3–58.5) | 32.7% | 29.2% | 26.5% |

**The probe does not transfer.** On a game it hasn't seen it is near or below majority. In-game, 97.8% for a color histogram on the place check says the in-game number is mostly "learn this game's palette per setting". The frontier judge needs no training per game.

## Cost and latency
- **Frontier judge:** ~103k tokens per 30-frame agent run (≈ 3.4k tokens per frame, agent overhead included); 60–73 s per 30 frames (≈ 2.2 s per frame, 6 agents in parallel). At list price ($4 / M input, $20 / M output) that is roughly **$14 per 1,000 judgments** as run here; a plain single API call per frame (≈ 1k image + rubric tokens) would be about $5 per 1,000. Estimate, not a bill. Run twice (see below): ~1.23M tokens total.
- **CLIP probe:** 0.036 s per image on this 2-core cloud CPU (≈ 0.11 s per frame: the frame + ~2.2 visitor crops); logistic regression is free. Not measured on Emmanuel's Mac yet. Cost ≈ $0.

## What went wrong, and fixes
- First render had two rig bugs, found by reading the judge's "false alarms": Pixel Hop reused visitor ids, so the game eased figures from the previous frame's spot; the 3D rig's dark scenes (and some lit caves) were pitch black. Both fixed, both games re-rendered, all numbers above are from the fixed set. The first judge run (on the buggy frames) is kept in `judge/out_v1/` and not used.
- Couldn't reuse Continuum's `capture` step: the integrated game forks (with the bridges) live only in the Continuum session's private outputs. The rigs here draw visitors the way those bridges do (sprite/robot + name tag), but they are not the bridges.
- Label noise left: occlusion isn't checked (a robot behind a wall still counts as shown); tiny-mmo has 2 underground maps only.

## Next (step 3, needs Emmanuel)
Small VLM zero-shot then LoRA on a free GPU notebook (Kaggle/Colab, he signs in). Targets to beat: frontier 87% both-right in-game, and the held-out game (where the probe falls to ~17–33%).
