# Results

## Round 2 (Dec 13–18): leave-one-game-out, 5 games, 5 folds

**Question:** does the small model work on a game it has never seen?

**Setup:**
- Qwen/Qwen3.5-2B with LoRA, the same config as round 1 (r = 16, 1 epoch, lr 1e-4, seed 0).
- Each fold trains a fresh LoRA on 1,400 frames, drawn evenly from the other four games' train splits.
- It is then scored on 300 frames of the left-out game. The left-out game is never in that fold's training.
- Free Colab T4, $0. 95% Wilson CIs.
- Notebook: `notebooks/vlm_colab_folds.ipynb`. Predictions and scores: `results/colab-round2/`.

| Left-out game | Both right | Place | Visitors | n | Train frames | Train min | s/frame |
|---|---|---|---|---|---|---|---|
| Pixel Hop | **95.0%** (91.9–96.9) | 96.3% (93.6–97.9) | 98.0% (95.7–99.1) | 300 | 1,400 | 42.1 | 1.11 |
| godot-tiny-mmo | **79.0%** (74.0–83.2) | 84.7% (80.2–88.3) | 93.7% (90.3–95.9) | 300 | 1,400 | 35.9 | 0.98 |
| 3D template | **80.0%** (75.1–84.1) | 82.7% (78.0–86.5) | 96.7% (94.0–98.2) | 300 | 1,400 | 35.7 | 0.98 |
| Godot isometric | **91.3%** (87.6–94.0) | 92.7% (89.1–95.1) | 98.0% (95.7–99.1) | 300 | 1,400 | 41.5 | 1.11 |
| Kenney 3D Platformer | **85.3%** (80.9–88.9) | 90.7% (86.8–93.5) | 94.3% (91.1–96.4) | 300 | 1,400 | 39.3 | 1.01 |
| **Mean of 5 folds** | **86.1%** | 89.4% | 96.1% | | | | |

Pooled over all 1,500 left-out frames: 86.1% (84.3–87.8). The Kenney fold ran on Dec 18; the other four on Dec 13–15.

**Baselines on the same folds** (both checks right; each is trained on the other four games and tested on all frames of the left-out game):

| Left-out game | CLIP probe | CLIP place | CLIP visitors | Majority class | n |
|---|---|---|---|---|---|
| Pixel Hop | 34.6% (31.7–37.7) | 72.2% | 46.3% | 27.6% | 953 |
| godot-tiny-mmo | 22.1% (19.6–24.8) | 56.7% | 38.9% | 24.1% | 1,000 |
| 3D template | 37.4% (34.5–40.4) | 66.6% | 56.2% | 26.5% | 1,000 |
| Godot isometric | 29.7% (26.9–32.6) | 64.8% | 45.0% | 25.0% | 1,000 |
| Kenney 3D Platformer | 51.2% (48.1–54.3) | 69.8% | 73.3% | 24.5% | 1,000 |

The CLIP probe averages 35.0% over the five folds. Its folds use every frame of the left-out game; the LoRA's use 300 of them. All baselines are in `data/baselines.json`.

**What still fails:**
- **Visitors transfer well** (94–98%). `missing` is caught 98.6–100% of the time on every fold; `misplaced` 93–96%.
- **Place false alarms on tiny-mmo and the 3D template.** Correct places are called "ok" only 74.1% (tiny-mmo) and 67.3% (3D template) of the time. Real faults are caught 88–100% of the time.
- **Isometric goes the other way.** Correct places are called "ok" 99.3% of the time, but only 79.4% of wrong settings are caught (n = 68).
  - Isometric can only draw a dungeon. When the note says "indoor", the dungeon is accepted 13 of 38 times; "outdoor", 7 of 32; "water", 1 of 32.
  - This is the indoor/underground boundary, not a failure to see the game.
- **Kenney misses wrong light.** Correct places are called "ok" 100% of the time (n = 149) and wrong settings are caught 92.7%, but wrong light only 68.1% (n = 69). All 22 light misses are the same case: the note says lit, the scene is drawn dark, and the model accepts it. Of those 22, 15 are indoor and 7 underground. A possible reason, not yet checked: Kenney's toon look stays bright in the dark, and the rig raised the ambient light in dark caves so figures stay visible. Visitors: `misplaced` 82.9%, the lowest of the five folds.

**All five games, in-game (adapter v0.3).** One LoRA trained on 1,400 frames from all five games' train splits (33.3 min), scored on every game's test split. This is an in-game number: every test game was in training.

| Test game | Both right | n |
|---|---|---|
| Pixel Hop | 95.0% (90.1–97.6) | 141 |
| godot-tiny-mmo | 89.3% (83.4–93.3) | 150 |
| 3D template | 88.0% (81.8–92.3) | 150 |
| Kenney 3D Platformer | 90.7% (84.9–94.4) | 150 |
| Godot isometric | 98.0% (94.3–99.3) | 150 |
| **All** | **92.2% (90.0–93.9)** | 741 |

Place 94.9% (93.0–96.2), visitors 97.3% (95.9–98.2), 0.87 s per frame. On the same 741 frames: CLIP probe 79.5% (76.4–82.2), color histogram 74.0%, majority 28.5%.

**Next:** check that the model looks at the figure, not just the name tag.

**How to read this:**
- **Simulated scenes.** The frames are scenes drawn by our rigs with each game's real art, not screenshots of live play.
- **The frontier judge was measured on round-1 frames only:**
  - in-game, a 120-frame tie with the round-1 LoRA, 93.3 vs 91.7%;
  - 91.1% on a 180-frame subset.
  - It hasn't been run on round 2's games.
- **What counts as a visitor.** The rubric defines a visitor as a figure with a name tag, so "visitors are placed right" is the claim. Whether the model sees the figure itself, not just the tag, hasn't been tested yet.
- **Frame quality.** Every frame passes an automatic gate before any number is computed. In round 1's fix, the near-black 3D frames were about a fifth of that game (202 of 1,000).
- **Round 2 frame changes.** Before these runs, the gate's clear zone was widened to the label tolerance (15%) and measured over the whole "(you)" figure and tag. Dark isometric frames were brightened. 47 crowded Pixel Hop frames were dropped. Labels did not change.

---

# Round 1 (Dec 12, history)

> **Superseded by round 2.** Round 1 trained on two games and ran one held-out fold (tiny-mmo, 75.3%). Round 2 replaces that held-out claim with five folds (mean 86.1%). Round 1's frames were later partly re-rendered (see round 2's "How to read this"). Its baseline numbers are kept in `data/baselines_round1.json`.


Every number here comes from the re-rendered set. Every frame passed an automatic quality gate (`scripts/gate.py`) before any score was computed. The first numbers were posted earlier the same day and are now withdrawn: see [What changed](#what-changed) at the end.

## Small VLM (Qwen/Qwen3.5-2B, Apache 2.0), free Colab T4
Zero-shot first, then LoRA. The LoRA settings: r = 16, 16.8M trainable params, 1 epoch, fp16, seed 0. It was trained on the **Pixel Hop + 3D template** train split: 1,396 frames, 36 min.
- Tested on 300 in-game test frames from those two games.
- Also tested on 300 frames of **godot-tiny-mmo, which was never seen in training**.
- Notebook: `notebooks/vlm_colab.ipynb`. Predictions: `results/colab-rerun-2026-12-12/`.

| | n | Place | Visitors | Both right |
|---|---|---|---|---|
| Qwen3.5-2B zero-shot, in-game | 300 | 62.3% (56.7–67.6) | 52.0% (46.4–57.6) | 31.7% (26.7–37.1) |
| Qwen3.5-2B zero-shot, held-out tiny-mmo | 300 | 59.3% (53.7–64.7) | 50.3% (44.7–56.0) | 31.0% (26.0–36.4) |
| **Qwen3.5-2B + LoRA, in-game** | 300 | **98.7% (96.6–99.5)** | **96.0% (93.1–97.7)** | **94.7% (91.5–96.7)** |
| **Qwen3.5-2B + LoRA, held-out tiny-mmo** | 300 | 81.7% (76.9–85.6) | 92.7% (89.1–95.1) | **75.3% (70.2–79.9)** |
| CLIP probe, held-out tiny-mmo (for comparison) | 1,000 | 61.6% | 55.0% | 33.2% |

- **Against the frontier judge on the same frames:** both runs judged 120 in-game frames.
  - The LoRA got both checks right on 93.3% (87.4–96.6); the frontier got 91.7% (85.3–95.4). The intervals overlap, so this is a tie, not a win.
  - They agree on place for 93.3% of those frames and on visitors for 93.3%.
  - Where they differ: the frontier is better on visitors (99.2% vs 94.2%) and the LoRA on place (99.2% vs 92.5%).
- **In-game, by game:** Pixel Hop 97.3% (93.3–99.0), 3D template 92.0% (86.5–95.4), both n = 150.
- **In-game misses:** mostly `misplaced` (85.9% recall, n = 71); `missing` 100%, `ok` 98.7%.
- **Held-out tiny-mmo:**
  - Visitors are now mostly right: ok 96.7%, missing 100%, misplaced 76.1% (n = 71).
  - The place check is the weak part. It catches 89.0% of wrong settings and 78.1% of wrong light. It also flags 20.8% of correct tiny-mmo frames as the wrong place.
- **Latency on the T4:** 0.89 s per frame, batch 4. The T4 has no fast linear-attention kernels, so this runs on the plain-PyTorch fallback. Not measured on a laptop CPU yet.
- **Cost:** $0. Free Colab: 36 min of training plus about 20 min of evaluation.

# Round 1: dataset + baselines (history; 3 games)

Task: one game screenshot and a short note. The note says what the place is and which visitors should be visible and where.
Two answers: **visitors** `ok / missing / misplaced`, and **place** `ok / wrong`. Rubric: [judge/brief.md](judge/brief.md).

## Dataset
2,996 frames at 960×540, about 1,000 per game. The frames are private (other games' art); only code and numbers are here.

| Game | View | Drawn by | Settings drawn |
|---|---|---|---|
| Pixel Hop (ours, MIT) | side 2D | the real `side.html` (Continuum demo) in headless Chrome | outdoor, indoor, underground, water (real world records) |
| godot-tiny-mmo (our fork @ f4ed04f; art by permission) | top-down 2D | Godot 4.7 rig on the game's own maps + character sprites | outdoor (4 maps), indoor (6), underground (2); no water |
| Godot 3D Multiplayer Template (@ 51b2614) | 3D | Godot 4.7 rig on the template's arena, textures, robot | outdoor, indoor, underground, water (rooms built by the rig from the template's textures) |

**Labels come from the rigs' draw logs, not a model.**
- The note comes from a real world record: 24 places in 6 records. `meaning()` gives the setting, and night means dark.
- The rig then draws either what the record says or a broken version, and logs what it drew where.

Broken cases, made on purpose:
- **Visitors:** hide one (`missing`), or move one at least 0.3 of the frame away (`misplaced`). A frame is `ok` if each drawn visitor is within 0.15 of its spot.
- **Place:** draw another setting, or flip lit ↔ dark.

| Label | Pixel Hop | tiny-mmo | 3D template |
|---|---|---|---|
| visitors ok / missing / misplaced | 526 / 235 / 235 | 503 / 260 / 237 | 509 / 231 / 260 |
| place ok / wrong setting / wrong light | 473 / 307 / 216 | 500 / 299 / 201 | 485 / 312 / 203 |

- 1–3 visitors per frame (575 / 1,236 / 1,185).
- Each frame also has the camera player tagged `(you)`, and tiny-mmo maps keep their own NPCs as distractors. Both are kept clear of the note's spots.
- Log-derived visitor labels matched the intended fault on 2,996/2,996.

**Frame-quality gate.** `scripts/gate.py` runs on every frame and fails the build if any check fails:
- `black`: the frame's mean is below 15.
- `visible`: a visitor's figure box is flat (grey std below 8).
- `tag`: a name tag is not over its figure.
- `void`: tiny-mmo shows more than 8% of the empty grey around the map.
- `clear`: the player or an NPC is within 0.12 of a note spot.
- `inside`: a visitor is drawn off-screen.

Gate counts:
- After the fix: **0 rejected** in all three games.
- Excluded: 4 crowded Pixel Hop train frames, where no free spot for the player existed.
- Pixel Hop's name tags are drawn by the game itself, and its log has no tag position, so the `tag` check doesn't run there.

**Splits:** per game 70/15/15 (2,096 train / 450 val / 450 test).
**Held-out game:** train on two games and test on all frames of the third. All three folds are reported.

## Baselines, in-game test (n = 450; 95% Wilson CIs)

| Method | Place | Visitors (3-way) | Both right |
|---|---|---|---|
| Majority class | 52.0% (47.4–56.6) | 52.2% (47.6–56.8) | 30.0% (25.9–34.4) |
| Color histogram + logistic regression | 99.3% (98.1–99.8) | 72.9% (68.6–76.8) | 72.4% (68.1–76.4) |
| **CLIP ViT-B/32 linear probe** | **99.8% (98.8–100)** | **81.3% (77.5–84.7)** | **81.3% (77.5–84.7)** |

- **CLIP probe, visitors by true label:** ok 99.1%, missing 60.0%, misplaced 63.8%. It sees a figure on its spot well. It can't tell "one is gone" from "one moved".
- **Color histogram, place 99.3%:** within one game, the place check mostly comes down to learning that game's palette per setting.

## Frontier judge vs CLIP probe, same 180 test frames (60 per game)

| | Place | Visitors | Both right |
|---|---|---|---|
| **Frontier judge** (Claude Opus 5.5, cold, fixed rubric) | 92.2% (87.4–95.3) | **98.9% (96.0–99.7)** | **91.1% (86.0–94.5)** |
| CLIP probe | **99.4% (96.9–99.9)** | 81.7% (75.4–86.6) | 81.7% (75.4–86.6) |

- **Frontier visitors by label:** ok 97.8%, missing 100%, misplaced 100%.
- **Frontier place:** 98.9% on correct frames. It catches 84.5% of wrong settings and 85.7% of wrong light.
  - Most of its place errors are indoor vs underground in the 3D rig's rooms, where both are boxes of the same textures.
  - Another kind: Pixel Hop "water" records drawn as a cave with a pool.
  - Both are partly the rig's fault: the setting categories are fuzzy there.
- **Agreement frontier ↔ probe:** place 91.7%, visitors 80.6%.

## Held-out game (the honest generalization number)

| Held out | CLIP place | CLIP visitors | CLIP both | Histogram both | Majority both |
|---|---|---|---|---|---|
| Pixel Hop (n = 996) | 68.7% | 41.9% | 26.4% | 24.6% | 26.9% |
| tiny-mmo (n = 1,000) | 61.6% | 55.0% | 33.2% | 19.6% | 24.1% |
| 3D template (n = 1,000) | 56.7% | 57.2% | 31.6% | 32.3% | 26.5% |

**The CLIP probe does not transfer:** on a game it hasn't seen, it is near majority. The LoRA does much better on held-out tiny-mmo (75.3%), but that is one fold. The other two folds were not trained, because each fold is about 1 h of free GPU.

## Cost and latency
- **Frontier judge, this run:**
  - About 617k tokens for 180 frames (6 agents × 30 frames), roughly $2.5 at list price ($4 / M input, $20 / M output).
  - Per frame: about 3.4k tokens and about 2.2 s, agent overhead included. That is roughly $14 per 1,000 judgments as run here.
  - A single plain API call per frame would be about $5 per 1,000.
  - These are estimates, not a bill. All three frontier runs so far total about 1.85M tokens.
- **CLIP probe:** 0.036 s per image on a 2-core cloud CPU. That is about 0.11 s per frame: the frame plus about 2.2 visitor crops. Cost ≈ $0.
- **LoRA:** 0.89 s per frame on a free T4, $0.

## What changed
**The first numbers, posted earlier on Dec 12, are withdrawn.** They were computed on frames with rig bugs.

**How it was found.** After the first Colab run, a look at sample frames showed problems:
- About a quarter of the 3D-template frames were near-black (262 of 1,000 by the gate's threshold).
- Many tiny-mmo frames had the camera at the map's edge, showing empty grey.
- tiny-mmo name tags sat off their figures, because of transparent padding in the sprites.

An earlier write-up said both bugs had been fixed. It was wrong: the 3D fix had been checked on 12 frames, not all 1,000. This time every frame was checked by an automatic gate.

**The fixes:**
- **3D template:** the camera (up to 5.5 m) sat above the 4.5 m cave ceiling. The ceilings are now at 8 m, and dark scenes are lit enough to read.
- **tiny-mmo:**
  - The camera searches for a spot that keeps the map covering at least 97% of the frame.
  - Tags are children of the sprite, placed over its visible top.
  - NPCs near the note's spots are removed.
- **Pixel Hop:**
  - The player is kept away from the note spots.
  - It has a fresh id each frame, so figures don't ease in from the previous frame.
- **Labels and notes did not change.** Only camera, tint and player spot were re-sampled for rejected frames (`scripts/regen.py`), then re-rendered until the gate passed.

**Gate rejections, before → after:**

| Game | Before | Main reasons before | After |
|---|---|---|---|
| Pixel Hop | 487 / 1,000 | player too close to a note spot (487) | 0 (4 excluded) |
| tiny-mmo | 836 / 1,000 | grey void 712, visitor not visible 204, NPC/player on a spot 157, black 61 | 0 |
| 3D template | 404 / 1,000 | black 262, visitor not visible 246, player on a spot 132 | 0 |

The old logs had no tag or NPC positions, so those checks couldn't run on the old frames. The counts above are a floor.

**Old → new, both checks right:**

| | n | Old | New |
|---|---|---|---|
| Histogram, in-game | 450 | 61.3% | 72.4% (68.1–76.4) |
| CLIP probe, in-game | 450 | 80.0% | 81.3% (77.5–84.7) |
| CLIP probe, held-out Pixel Hop / tiny-mmo / 3D | ~1,000 each | 33.0 / 16.6 / 32.7% | 26.4 / 33.2 / 31.6% |
| Frontier judge (180) | 180 | 87.2% | 91.1% (86.0–94.5) |
| Qwen3.5-2B zero-shot, in-game / held-out | 300 | 32.3 / 31.3% | 31.7 / 31.0% |
| **Qwen3.5-2B + LoRA, in-game** | 300 | 92.7% | **94.7% (91.5–96.7)** |
| **Qwen3.5-2B + LoRA, held-out tiny-mmo** | 300 | 59.7% | **75.3% (70.2–79.9)** |
| LoRA vs frontier, same in-game frames | 120 | 92.5 vs 85.0% | 93.3 vs 91.7% (tie) |

**What this changes:**
- The old LoRA "beats the frontier" claim does not hold. On clean frames the frontier rose to 91.7% on the shared frames, and it's a tie.
- The held-out number rose from 59.7% to 75.3%. Much of the old held-out gap was broken tiny-mmo frames, not the model.
- The first judge runs are kept in `judge/out_v1/` and `judge/out_v2/` but not used. The old baseline scores are in `data/*_v1.json`, and the old Colab predictions in `results/colab-2026-12-12/`.

## Known limits
- **Occlusion isn't checked:** a robot behind a wall still counts as shown.
- tiny-mmo has only 2 underground maps.
- **Not the real bridges:** Continuum's `capture` step wasn't reused, because the integrated game forks live outside this repo. The rigs draw visitors the way those bridges do (a figure plus a name tag), but they are not the bridges.
- **Held-out folds:** only one fold (tiny-mmo) was run for the LoRA.
