# Phase Z0 — measured benchmarks and licence checks

Measured 2026-12 in the Claude Code cloud container: **4 vCPU Xeon 2.1 GHz, 15 GB RAM, no GPU**
(comparable to a mid-range CPU-only laptop; a 4-core/8-thread laptop should be in the same range).
All numbers are actual runs, not estimates.

## CPU measurements

| Step | Measured | Notes |
|---|---|---|
| SSD-1B image, 768×1344, 20 steps (bf16) | **~166 s / image** (13 images: 2161.6 s; re-generations 164.9–182.6 s) | ~350 % CPU, RSS ≈ 5.6 GB |
| Depth Anything V2 Small + parallax clip | **29.4 s per 6 s clip** | depth map cached per image |
| `studio build` from scratch (12 parallax clips, 4 HyperFrames cards, subs, music) | wall 309.1 s, user 796.8 s, sys 84.3 s, **peak RSS 2675 MB** | cards-only rebuild 134 s |
| `studio render` (Phase 1 produce.py, 1080×1920, 118.8 s) | wall ≈ 316 s, user ≈ 1039 s, sys ≈ 28 s, **peak RSS ≈ 2043 MB** | |
| `studio qc` | 28.6 s | ebur128, black/freeze detect, subtitle checks |
| Whisper small (CPU) | load 19.3 s; **101 s for 30 s audio (RTF 3.37)** | slower than real time; prefer exact-script captions |
| **End-to-end, new 2-min Short** | ≈ 36 min images + 5 min build + 5 min render + 0.5 min QC ≈ **47 min** | images dominate (≈ 77 %) |

## Disk

| Item | Size |
|---|---|
| SSD-1B weights (HF cache) | 4.2 GB |
| Depth Anything V2 Small | 95 MB |
| New Python packages (diffusers, transformers, accelerate, opencv-headless…) | ≈ 286 MB |
| One Short project folder (images, rejects, depth maps, clips, cards, subs) | 188 MB |
| Final master MP4 (1080×1920, CRF 18) | 116 MB |

## Kaggle free GPU — not yet run

`kaggle/z0_gpu_benchmark.ipynb` (SSD-1B / SDXL timings, Wan2.1-T2V-1.3B 832×480 49 frames,
optional Indic Parler-TTS) is ready but **must be run by you** in a Kaggle notebook (free T4/P100,
no credits). It writes `z0_gpu_results.json`. No numbers are claimed for GPU until it is run.

## Licence status

| Component | Licence | Commercial use | Status |
|---|---|---|---|
| SSD-1B (segmind) | Apache-2.0 | yes | verified (model card) — used |
| SDXL base 1.0 | CreativeML OpenRAIL++-M | yes, with use restrictions | verified — not used in prototype |
| Depth Anything V2 **Small** | Apache-2.0 | yes | verified — used (Base/Large are CC-BY-NC: excluded) |
| HyperFrames 0.10 | Apache-2.0 | yes | package.json |
| GSAP | Standard "no charge" licence | yes | vendored per build |
| Noto fonts | SIL OFL 1.1 | yes | |
| Whisper | MIT | yes | |
| Music + SFX | original (synthesised by `studio/production/music.py`) | yes | meta sidecar written |
| espeak-ng voice | GPL-3.0 tool, robotic | **never published** | QC hard-fails it |
| Wan2.1-T2V-1.3B | Apache-2.0 per model card | probably | **open**: LICENSE.txt not yet read in full |
| IndicF5 (AI4Bharat) | gated | unknown | **open**: gated (needs "Agree" on HF), training-data terms unverified |
| Indic Parler-TTS | gated | unknown | **open**: gated, licence + Telugu quality unverified |

IndicF5 and Indic Parler-TTS are **not used** anywhere in the output, per your instruction.
