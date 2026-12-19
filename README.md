# vision-judge

**Work in progress.** Checking game screenshots with a small local model instead of a frontier one.

Given one screenshot and a short note (what the place is, which visitors should be visible and where), answer two checks:
- **Visitors:** `ok` / `missing` / `misplaced`. Visitors are players from other games, shown as a figure with a name tag.
- **Place:** `ok` / `wrong`. Does it look like the setting (outdoor / indoor / underground / water) and the light (lit / dark) the record says?

Labels come from the game rigs' own draw logs, not from a model. Broken cases are made on purpose: a visitor is hidden or moved, or the wrong setting or light is drawn. The frontier model is only the baseline to beat. The rubric is in [judge/brief.md](judge/brief.md) and the details in [RESULTS.md](RESULTS.md).

## Results (round 2, Dec 13–18)
**Does it work on a game it never saw?** Five games, about 1,000 frames each. Each fold trains Qwen3.5-2B with a LoRA on 1,400 frames from four games and scores 300 frames of the fifth. Free Colab T4, $0. 95% Wilson CIs.

| Left-out game | Both checks right | CLIP probe, same fold |
|---|---|---|
| Pixel Hop | 95.0% (91.9–96.9) | 34.6% |
| godot-tiny-mmo | 79.0% (74.0–83.2) | 22.1% |
| 3D template | 80.0% (75.1–84.1) | 37.4% |
| Godot isometric | 91.3% (87.6–94.0) | 29.7% |
| Kenney 3D Platformer | 85.3% (80.9–88.9) | 51.2% |
| **Mean, 5 folds** | **86.1%** | 35.0% |

Always guessing the most common answer gets 24–28%.

- **Visitors transfer well:** 94–98% on every left-out game.
- **Place is the weak part:**
  - On tiny-mmo and the 3D template, it flags too many correct places as wrong.
  - On isometric, it accepts a dungeon as "indoor" about a third of the time.
  - On Kenney, it accepts a dark scene when the note says lit about a third of the time.
- **One LoRA on all five games (adapter v0.3):** 92.2% (90.0–93.9) on all 741 test frames. That is in-game: every test game was in its training. CLIP gets 79.5% on the same frames.
- **Speed:** about 1 s per frame on the T4.
- **Frontier judge:** measured on round-1 frames only, where the round-1 LoRA tied it in-game (93.3 vs 91.7%, n = 120). It hasn't been run on round 2's games.
- **Simulated scenes:** the frames are scenes drawn by our rigs with each game's real art, not live play.

Full tables, baselines, what fails and round-1 history: [RESULTS.md](RESULTS.md).

## Use it
`vj` checks your own screenshots. It runs on your machine; nothing is sent anywhere.

**1. Install.**
```
pip install "git+https://github.com/codecustard/vision-judge"
```
- **Mac (Apple Silicon) or any CPU:** also install llama.cpp, which runs the model. On a Mac: `brew install llama.cpp`. On Linux, use a [llama.cpp release](https://github.com/ggml-org/llama.cpp/releases) or build it, and make sure `llama-server` is on your PATH (or set `VJ_LLAMA_SERVER` to it).
- **NVIDIA GPU:** install with the GPU extra instead: `pip install "vj[gpu] @ git+https://github.com/codecustard/vision-judge"`.

**2. Write a note** for each shot: the setting, the light, and which visitors should be where. The format is [vj-note/0](docs/vj-note.md). For example:
```json
{"setting": "outdoor", "light": "lit",
 "visitors": [{"name": "lark", "from": "tiny-mmo", "x": 0.83, "y": 0.79}]}
```
`x` and `y` are where the visitor's feet should be, as fractions of the picture (0, 0 = top left).

**3. Check.**
```
vj check shot.png --note scene.json    # one shot
vj check shots/                        # a folder: each name.png uses name.json next to it
```
It writes `report.md` (a table to read) and `report.json` (every answer, for scripts) in the current folder; `--out` picks another. The exit code is 0 when every shot passes, 1 when any fails, 2 on an error, so it can gate a build.

**Where it runs.** vj picks for you, or set `--device`:
- `cuda`: NVIDIA GPU, full precision (bf16). About 1 s a shot on a T4.
- `metal`: Apple Silicon GPU, 4-bit model through llama.cpp.
- `cpu`: anything else, 4-bit model through llama.cpp. About 18–22 s a shot on 2 cloud cores, 3.6 GB of memory. The 4-bit model scores within a point of full precision ([docs/cpu-feasibility.md](docs/cpu-feasibility.md)).

**The model download.** The first run fetches the model (about 2 GB for CPU and Mac, 70 MB plus the Qwen3.5-2B base for CUDA), checks every file's sha256, and keeps it in `~/.cache/vj`. The model isn't hosted yet. Until it is, put the files in a folder or on a server and point vj at it, in any of these ways (first one wins):
- `--model-source /path/to/models/{version}`
- the `VJ_MODEL_SOURCE` environment variable
- `source = "/path/to/models/{version}"` in `~/.config/vj/config.toml`

`{version}` becomes the model version, e.g. `v0.3` (the default; `--model v0.2` picks the older one). The folder needs `vj-v0.3-Q4_K_M.gguf` and `mmproj-vj-v0.3-F16.gguf` (CPU and Mac) or `lora/adapter_config.json` and `lora/adapter_model.safetensors` (CUDA). The default source is where the model will live: `https://huggingface.co/codecustard/vision-judge/resolve/{version}`.

**How far to trust it.** It's a 2B model trained on five games' simulated scenes. On games it never saw, both checks are right about 86% of the time (table above); visitors are the stronger check. Treat a fail as "look at this shot", not as proof.

## Next
- Check that the model looks at the figure, not just the name tag (tags hidden; tags over no figure).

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
