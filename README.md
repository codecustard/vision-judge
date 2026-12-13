# vision-judge

> **Numbers under correction (Dec 12):** some 3D-template frames were near-black; re-render and re-run in progress.

**Work in progress.** Checking game screenshots with a small local model instead of a frontier one.

Given one screenshot and a short note (what the place is, which visitors should be visible and where), answer two checks:
- **Visitors:** `ok` / `missing` / `misplaced`. Visitors are players from other games, shown as a figure with a name tag.
- **Place:** `ok` / `wrong`. Does it look like the setting (outdoor / indoor / underground / water) and the light (lit / dark) the record says?

Labels come from the game rigs' own draw logs, not from a model. Broken cases are made on purpose: a visitor is hidden or moved, or the wrong setting or light is drawn. The frontier model is only the baseline to beat. The rubric is in [judge/brief.md](judge/brief.md) and the details in [RESULTS.md](RESULTS.md).

## Results so far (Dec 12, 2026)
3,000 frames, 1,000 from each of 3 games, split 70/15/15 per game. 95% Wilson confidence intervals.

| Method | n | Place | Visitors | Both right |
|---|---|---|---|---|
| Majority class | 450 | 52.0% (47.4–56.6) | 52.2% (47.6–56.8) | 30.0% (25.9–34.4) |
| Color histogram + logistic regression | 450 | 97.8% (96.0–98.8) | 62.4% (57.9–66.8) | 61.3% (56.8–65.7) |
| CLIP ViT-B/32 linear probe | 450 | 99.3% (98.1–99.8) | 80.7% (76.8–84.0) | 80.0% (76.1–83.4) |
| Frontier judge (Claude Opus 5.5, cold, fixed rubric) | 180 | 91.7% (86.7–94.9) | 95.0% (90.8–97.3) | 87.2% (81.6–91.3) |
| CLIP probe on the frontier's 180 frames | 180 | 99.4% (96.9–99.9) | 80.0% (73.6–85.2) | 79.4% (73.0–84.7) |

**The CLIP probe doesn't transfer to a game it hasn't seen.** Trained on two games and tested on all 1,000 frames of the third, it gets both checks right on 33.0% (Pixel Hop), 16.6% (tiny-mmo) and 32.7% (3D template). Always guessing the most common answer gets about 27%. In-game, a color histogram alone scores 97.8% on the place check: within one game, the place check mostly comes down to learning that game's palette. The visitor check is the hard part. The probe can tell an `ok` frame apart (98.7%) but not `missing` from `misplaced` (about 60% each).

**Small model (Qwen3.5-2B, LoRA on a free Colab T4).** The LoRA was trained on Pixel Hop and the 3D template only.
- **In-game:** both checks right on **92.7%** (89.1–95.1, n = 300), up from 32.3% zero-shot. On the 120 frames the frontier judge also saw: 92.5% vs its 85.0%.
- **Held-out tiny-mmo**, never trained on: **59.7%** (54.0–65.1, n = 300), against 31.3% zero-shot and 16.6% for the CLIP probe. Better, but not solved.
- 0.92 s per frame on the T4, $0.

**Cost and latency:**
- **Frontier judge:** about 3.4k tokens and 2.2 s per frame when run as an agent, roughly $14 per 1,000 judgments at list price. A single plain API call per frame would be about $5 per 1,000. Both figures are estimates.
- **CLIP probe:** 0.11 s per frame on a 2-core cloud CPU, about $0.

## Next
- Close the held-out gap: more varied training games and visitor looks, or train on all three games and hold out a fourth.
- Run the adapter on a laptop CPU and measure it (quantized).

## Reproduce
Needs Godot 4.7, xvfb, Chrome with Playwright, Python with open_clip, torch (CPU), scikit-learn and opencv, and local checkouts of the three games. No game art is in this repo: the rigs load it from your local checkouts.
1. **Pixel Hop:** in the [Continuum](https://github.com/codecustard/continuum) repo, run `npm install` and `node demo/portals/scripts/build.mjs`, then serve `demo/portals/public` on port 8899.
2. **godot-tiny-mmo** and the **Godot 3D Multiplayer Template:** copy `rigs/tinymmo_rig.gd` and `rigs/mp3d_rig.gd` into each project as `vj_rig/rig.gd` and `vj_rig/rig3d.gd`, each with a one-node scene, then run `godot --headless --import` once.
3. Run:
```
python3 scripts/gen.py --n 1000 --seed 7
TINY_MMO=/path/to/godot-tiny-mmo MP3D=/path/to/godot-3d-multiplayer-template scripts/render_all.sh
python3 scripts/label.py && python3 scripts/features.py && python3 scripts/baselines.py
python3 scripts/score_judge.py      # after the judge's answers are in judge/out/
```
The dataset itself (frames and labels) isn't published, because one game's art is used with permission only.

## Credits
- **Pixel Hop:** ours, MIT.
- **godot-tiny-mmo** by SlayHorizon: MIT code. The art is used with permission and is not included here.
- **Godot 3D Multiplayer Template** by devmoreir4: MIT. Robot CC0, item models CC BY 3.0 (Poly by Google), Kenney textures CC0 (see that repo's ATTRIBUTIONS.md). No assets are included here.

Code: MIT, see [LICENSE](LICENSE).
