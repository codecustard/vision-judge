# Can it run on a plain CPU? (Dec 18, 2026)

**Short answer: yes.** A 4-bit build loses 0.7 points against the full-precision model on the same 300 frames, which is within noise. It runs in about 18 s per frame on a 2-core cloud CPU, with no GPU.

This measures the method, not the final model. It uses the released adapter v0.2, which is the round-1 adapter. The all-games v0.3 replaces it later and gets the same treatment.

## What was done
1. **Merged** LoRA v0.2 into Qwen/Qwen3.5-2B (bf16, PEFT `merge_and_unload`). The adapter's `adapter_model.safetensors` sha256 starts `809ccfc4`.
2. **Converted** to GGUF with llama.cpp (`2af3213`): the language model, plus a separate vision projector (`mmproj`).
   - llama.cpp supports Qwen3.5 vision through `mtmd`.
   - It uses the same image size as transformers: the prompt-token counts match frame for frame (e.g. 830 and 828).
3. **Quantized** the language model to Q4_K_M. The vision projector stays F16.
4. **Scored both builds on the same 300 frames**, with the same prompt and greedy decoding, 24 tokens:
   - **Full precision:** the merged model in bf16 through transformers.
   - **4-bit:** Q4_K_M through `llama-server`.

**The 300 frames** are round 1's held-out tiny-mmo set, a game v0.2 never trained on. These are the same frame ids as the published round-1 75.3%. They're used here to compare two builds of one model, not as a new unseen-game result.

## Results (both checks right, 95% Wilson CI)

| Build | Both right | Place | Visitors | Unparsed answers |
|---|---|---|---|---|
| Full precision (bf16, transformers) | 74.3% (69.1–78.9) | 80.7% | 92.7% | 0 |
| **4-bit (Q4_K_M, llama.cpp)** | **73.7%** (68.4–78.3) | 81.0% | 92.0% | 0 |
| Difference | **−0.7 points** (221 vs 223 of 300) | +0.3 | −0.7 | |

- **Same answer on 275 of 300 frames.** Of the 25 that differ, the full model alone is right on 13 and the 4-bit alone on 11.
- The flips are mostly borderline place calls. That's well inside the ~3-point stop rule.
- **Sanity check:** the round-1 Colab GPU run got 75.3% on these ids, and the CPU bf16 run agrees with it on 289 of 300. The remaining gap is fp16 vs bf16, plus 12 frames re-rendered since round 1.

## Speed, memory, size (2-core cloud CPU)

| Build | Size on disk | s/frame (median, p90) | Peak RAM |
|---|---|---|---|
| bf16, transformers | 4.2 GB | 8.5, 9.0 | 5.3 GB |
| Q4_K_M + F16 vision projector, llama.cpp | 1.29 + 0.67 = **1.95 GB** | **18.2**, 18.7 | **3.6 GB** |

- **This cloud CPU is not a laptop.** It is a 2-core Xeon at 2.3 GHz with AMX bf16. AMX is why bf16 in PyTorch beats the 4-bit build here; most laptops don't have it.
  - On a typical laptop without AMX, the 4-bit build is the one to use.
  - Expect roughly 5–20 s per frame there, depending on cores. That's to be measured on real machines.
- **Where the time goes:** about 17 of 18 s is reading the picture and prompt (about 830 tokens, the image encoder included). Writing the 14-token answer takes about 1.5 s.
- **Memory:** run `llama-server` with `-np 1 -cram 0`. The default prompt cache (8 GB) and 4 parallel slots ran this 8 GB machine out of memory.

## Verdict
**Go** on the method. The 4-bit build keeps the accuracy (−0.7 points, inside the CI), fits in under 2 GB on disk and about 3.6 GB of RAM, and needs no GPU.

**Next, when queued:**
- The same steps on v0.3 (the all-games adapter).
- Measure on an ordinary laptop.
- Try a Q8_0 vision projector to cut another ~0.3 GB.

Nothing is uploaded, and no model files are in this repo.

## Re-check on adapter v0.3 (Dec 18)
Same method, same 300 frames, same machine. v0.3 was trained on all five games, and 200 of these 300 frames come from tiny-mmo's train split, so it may have seen some of them. This compares the two builds; it is not an unseen-game score.

| Build | Both right | s/frame (median) | Peak RAM |
|---|---|---|---|
| Full precision (bf16, transformers) | 88.7% (84.6–91.8) | 9.3 | 5.3 GB |
| 4-bit Q4_K_M (llama.cpp) | 88.0% (83.8–91.2) | 22.4 | 3.6 GB |

- **Difference: −0.7 points** (264 vs 266 of 300), the same gap as v0.2.
- Same answer on 282 of 300 frames. Of the 18 that differ, the full model alone is right on 10, the 4-bit alone on 8.
- Size on disk: 1.29 GB model + 0.67 GB vision projector.
- The 4-bit model is slower here than on the v0.2 run (22.4 vs 18.2 s). Same file size and settings, so this is likely the shared cloud box, not the model.

`vj` now uses v0.3 by default.
