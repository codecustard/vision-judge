# vision-judge LoRA v0.3 (Qwen3.5-2B)

**Trained on all five games** of round 2. It replaces v0.2, which was trained on two games only. v0.1 was trained on frames with rig bugs and should not be used.

A LoRA adapter that checks a game screenshot against a short note:
- **Visitors:** are the listed visitors shown near their spots? `ok`, `missing` or `misplaced`.
- **Place:** does the scene match the note's setting (outdoor, indoor, underground, water) and light (lit, dark)? `ok` or `wrong`.

It answers with one JSON object: `{"visitors": "...", "place": "..."}`.

The easiest way to run it is the repo's `vj` command (README, "Use it"). Code, data pipeline and full results: https://github.com/codecustard/vision-judge

## Base model and how to load it
- **Base:** [`Qwen/Qwen3.5-2B`](https://huggingface.co/Qwen/Qwen3.5-2B), Apache 2.0.
- **Adapter:** LoRA, r = 16, alpha 32, dropout 0.05. It covers the language model's linear layers, not the vision encoder. 16.8M trainable parameters.

```python
import torch
from transformers import AutoProcessor, AutoModelForMultimodalLM
from peft import PeftModel
proc = AutoProcessor.from_pretrained("Qwen/Qwen3.5-2B")
base = AutoModelForMultimodalLM.from_pretrained("Qwen/Qwen3.5-2B", dtype=torch.bfloat16, device_map="cuda")
model = PeftModel.from_pretrained(base, "path/to/vision-judge-lora-v0.3")
```

Use the same prompt as training: the rubric plus the note, with the screenshot (at most 960×540) as the image. Both are in `src/vj/prompt.py` (`RUBRIC`, `note_text`). The note format is in `docs/vj-note.md`.

## Training
- **Data:** 1,400 synthetic frames (960×540), 280 from each game's train split. Every frame passed the repo's automatic quality gate. The games:
  - **Pixel Hop:** our side-scroller, MIT.
  - **godot-tiny-mmo** by SlayHorizon: MIT code. The art is used with permission; no frames are distributed.
  - **Godot 3D Multiplayer Template** by devmoreir4: MIT code. The frames show only its CC0 robot (AGChow) and Kenney's CC0 Prototype Textures.
  - **Starter Kit 3D Platformer** by Kenney: MIT code, CC0 art.
  - **Isometric demo** from godotengine/godot-demo-projects: MIT, assets included.
- **Labels:** taken from the render rigs' own draw logs, not from a model. Broken cases were made on purpose: a visitor hidden or moved, or the wrong setting or light drawn.
- **Setup:** 1 epoch, lr 1e-4, effective batch 8, fp16, seed 0, one free Colab T4, 33 min.

## Results (95% Wilson intervals)
**In-game:** all five games' test splits. Every test game was in training.

| Test game | n | Both right |
|---|---|---|
| Pixel Hop | 141 | 95.0% (90.1–97.6) |
| godot-tiny-mmo | 150 | 89.3% (83.4–93.3) |
| 3D template | 150 | 88.0% (81.8–92.3) |
| Kenney 3D Platformer | 150 | 90.7% (84.9–94.4) |
| Godot isometric | 150 | 98.0% (94.3–99.3) |
| **All** | 741 | **92.2% (90.0–93.9)**: place 94.9%, visitors 97.3% |

On the same 741 frames, a CLIP probe gets 79.5% and always guessing the most common answer 28.5%.

**On a game it hasn't seen:** v0.3 itself can't be tested on one, since it was trained on all five. The same recipe, trained on four games and tested on the fifth, averages 86.1% over the five folds, from 79.0% to 95.0% per game (RESULTS.md). Expect roughly that on a new game.

**Speed:** 0.87 s per frame on a T4. On CPU (4-bit, llama.cpp), see `docs/cpu-feasibility.md`.

## Limits
- **New games:** around 86% both-right on an unseen game, and as low as 79%. The place check is the weak part: on some games it flags correct places as wrong, on others it accepts the wrong setting or light.
- **Synthetic frames:** the visitors and broken cases were drawn by render rigs with each game's real art, not taken from live play.
- **Name tags:** a visitor is a figure with a name tag. Whether the model checks the figure itself, not just the tag, hasn't been tested.
- **Labels can be wrong:**
  - Occlusion isn't checked: a figure hidden behind a wall still counts as shown.
  - The setting categories are fuzzy at the edges, for example a stone dungeon vs a room.
- **Fixed format:** the note format and the 15% position tolerance are specific to this task.

## License
Apache 2.0, the same as the base model; see `LICENSE`. The repo's code is MIT.
