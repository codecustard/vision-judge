# vision-judge

**Work in progress.** Checking game screenshots with a small local model instead of a frontier one.

Given one screenshot and a short note (what the place is, which visitors should be visible and where), answer two checks:
- **Visitors:** `ok` / `missing` / `misplaced`. Visitors are players from other games, shown as a figure with a name tag.
- **Place:** `ok` / `wrong`. Does it look like the setting (outdoor / indoor / underground / water) and the light (lit / dark) the record says?

Labels come from the game rigs' own draw logs, not from a model. Broken cases are made on purpose: a visitor is hidden or moved, or the wrong setting or light is drawn. The frontier model is only the baseline to beat. The rubric is in [judge/brief.md](judge/brief.md) and the details in [RESULTS.md](RESULTS.md).

## Results (round 2, Dec 13–15)
**Does it work on a game it never saw?** Five games, about 1,000 frames each. Each fold trains Qwen3.5-2B with a LoRA on 1,400 frames from four games and scores 300 frames of the fifth. Free Colab T4, $0. 95% Wilson CIs.

| Left-out game | Both checks right | CLIP probe, same fold |
|---|---|---|
| Pixel Hop | 95.0% (91.9–96.9) | 34.6% |
| godot-tiny-mmo | 79.0% (74.0–83.2) | 22.1% |
| 3D template | 80.0% (75.1–84.1) | 37.4% |
| Godot isometric | 91.3% (87.6–94.0) | 29.7% |
| **Mean, 4 of 5 folds** | **86.3%** | 30.9% |

Always guessing the most common answer gets 24–28%.

- **Visitors transfer well:** 94–98% on every left-out game.
- **Place is the weak part:**
  - On tiny-mmo and the 3D template, it flags too many correct places as wrong.
  - On isometric, it accepts a dungeon as "indoor" about a third of the time.
- **Speed:** about 1 s per frame on the T4.
- **Frontier judge:** measured on round-1 frames only, where the round-1 LoRA tied it in-game (93.3 vs 91.7%, n = 120). It hasn't been run on round 2's games.
- **Simulated scenes:** the frames are scenes drawn by our rigs with each game's real art, not live play.

Full tables, baselines, what fails and round-1 history: [RESULTS.md](RESULTS.md).

## Next
- The Kenney 3D Platformer fold, then one LoRA on all five games (it becomes adapter v0.3).
- Check that the model looks at the figure, not just the name tag (tags hidden; tags over no figure).
- Run the adapter on a laptop CPU and measure it (quantized).

## Reproduce
Needs Godot 4.7, xvfb, Chrome with Playwright, Python with open_clip, torch (CPU), scikit-learn and opencv, and local checkouts of the games. No game art is in this repo: the rigs load it from your local checkouts.
1. **Pixel Hop:** in the [Continuum](https://github.com/codecustard/continuum) repo, run `npm install` and `node demo/portals/scripts/build.mjs`, then serve `demo/portals/public` on port 8899.
2. **godot-tiny-mmo** and the **Godot 3D Multiplayer Template:** copy `rigs/tinymmo_rig.gd` and `rigs/mp3d_rig.gd` into each project as `vj_rig/rig.gd` and `vj_rig/rig3d.gd`, each with a one-node scene, then run `godot --headless --import` once.
3. Run:
```
python3 scripts/gen.py --n 1000 --seed 7
TINY_MMO=/path/to/godot-tiny-mmo MP3D=/path/to/godot-3d-multiplayer-template scripts/render_all.sh
python3 scripts/gate.py             # fails on any bad frame; scripts/redo.sh <game> <attempt> re-renders those
python3 scripts/label.py && python3 scripts/features.py && python3 scripts/baselines.py
python3 scripts/score_judge.py      # after the judge's answers are in judge/out/
```
The dataset itself (frames and labels) isn't published, because one game's art is used with permission only.

## Credits
- **Pixel Hop:** ours, MIT.
- **godot-tiny-mmo** by SlayHorizon: MIT code. The art is used with permission and is not included here.
- **Godot 3D Multiplayer Template** by devmoreir4: MIT. Robot CC0, item models CC BY 3.0 (Poly by Google), Kenney textures CC0 (see that repo's ATTRIBUTIONS.md). No assets are included here.
- **Starter Kit 3D Platformer** by Kenney: MIT code, CC0 art. No assets are included here.
- **Isometric demo** from godotengine/godot-demo-projects: MIT, assets included in that license. No assets are included here.

Code: MIT, see [LICENSE](LICENSE).
