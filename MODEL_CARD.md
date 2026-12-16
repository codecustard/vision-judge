# vision-judge LoRA v0.2 (Qwen3.5-2B)

**This adapter is round 1:** trained on Pixel Hop and the 3D template, and scored on one held-out game. Round 2's leave-one-game-out LoRAs (RESULTS.md) were for evaluation only and are not released. v0.3 will come from the round-2 run on all five games.

v0.2 replaces v0.1. v0.1 was trained and scored on frames with rig bugs (near-black 3D frames, among others) and should not be used. See the repo's RESULTS.md, "What changed".

A LoRA adapter that checks a game screenshot against a short note:
- **Visitors:** are the listed visitors shown near their spots? `ok`, `missing` or `misplaced`.
- **Place:** does the scene match the record's setting (outdoor, indoor, underground, water) and light (lit, dark)? `ok` or `wrong`.

It answers with one JSON object: `{"visitors": "...", "place": "..."}`.

Code, data pipeline and full results: https://github.com/codecustard/vision-judge

## Base model and how to load it
- **Base:** [`Qwen/Qwen3.5-2B`](https://huggingface.co/Qwen/Qwen3.5-2B), Apache 2.0.
- **Adapter:** LoRA, r = 16, alpha 32, dropout 0.05. It covers the language model's linear layers, not the vision encoder. 16.8M trainable parameters.

```python
import torch
from transformers import AutoProcessor, AutoModelForMultimodalLM
from peft import PeftModel
proc = AutoProcessor.from_pretrained("Qwen/Qwen3.5-2B")
base = AutoModelForMultimodalLM.from_pretrained("Qwen/Qwen3.5-2B", dtype=torch.float16, device_map="cuda")
model = PeftModel.from_pretrained(base, "path/to/vision-judge-lora-v0.2")
```

Use the same prompt as training: the rubric plus the note, with the screenshot as the image. Both are in `notebooks/vlm_colab.ipynb` in the repo (the `RUBRIC` string and `note_text`).

## Training
- **Data:** 1,396 synthetic frames (960×540), about 700 each from two games. Every frame passed the repo's automatic quality gate. The games:
  - **Pixel Hop:** our side-scroller, MIT.
  - **Godot 3D Multiplayer Template** by devmoreir4: MIT code. Only two of its assets appear in the frames:
    - the robot by AGChow, CC0;
    - Kenney's Prototype Textures, CC0.

    The template's CC BY 3.0 item models were not rendered.
- **Not trained on godot-tiny-mmo.** Its frames are used only as the held-out test. Its art is used with permission and isn't distributed here.
- **Labels:** taken from the render rigs' own draw logs, not from a model. Broken cases were made on purpose: a visitor hidden or moved, or the wrong setting or light drawn.
- **Setup:** 1 epoch, lr 1e-4, effective batch 8, fp16, seed 0, one free Colab T4, 36 min.

## Results (95% Wilson intervals)
| Test set | n | Place | Visitors | Both right |
|---|---|---|---|---|
| Zero-shot base, in-game | 300 | 62.3% (56.7–67.6) | 52.0% (46.4–57.6) | 31.7% (26.7–37.1) |
| **This adapter, in-game** (Pixel Hop + 3D test split) | 300 | 98.7% (96.6–99.5) | 96.0% (93.1–97.7) | **94.7% (91.5–96.7)** |
| Zero-shot base, held-out tiny-mmo | 300 | 59.3% (53.7–64.7) | 50.3% (44.7–56.0) | 31.0% (26.0–36.4) |
| **This adapter, held-out tiny-mmo** (unseen game) | 300 | 81.7% (76.9–85.6) | 92.7% (89.1–95.1) | **75.3% (70.2–79.9)** |

- **Frontier comparison:** on the 120 in-game frames that a frontier judge (Claude Opus 5.5, fixed rubric) also scored, the adapter got both checks right on 93.3% (87.4–96.6) and the frontier on 91.7% (85.3–95.4). That is a tie: the frontier is better on visitors, the adapter on place.
- **Speed:** 0.89 s per frame on a T4 (batch 4). The T4 lacks fast kernels for this model's linear attention, so it runs on the plain-PyTorch fallback.

## Limits
- **On a game it hasn't seen,** it gets both checks right 75.3% of the time (one held-out game only). The place check is the weak part: it flags 20.8% of correct tiny-mmo frames as the wrong place, and misses 21.9% of wrong light.
- **Synthetic frames:** the visitors and broken cases were drawn by render rigs, not taken from live play.
- **Labels can be wrong:**
  - Occlusion isn't checked: a figure hidden behind a wall still counts as shown.
  - The setting categories are fuzzy at the edges, for example a cave with a pool.
- **Fixed format:** the expected note format and the 15% position tolerance are specific to this task.

## License
Apache 2.0, the same as the base model; see `LICENSE`. The repo's code is MIT.
