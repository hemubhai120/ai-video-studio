# HKstories: direct AI video generation, feasibility report and proof-of-concept plan

Date: 2026-12-13, **revision 2** (Kaggle T4 x2 hardware check, small-model selection, image recovery: sections 4–6). This is a research report only. Nothing was downloaded, no paid request was sent, no account was opened and no protected branch was changed.

**Source status.** Prices and limits below come mostly from third-party pages (API resellers, blogs). Several official pages, such as `ai.google.dev`, cannot be reached from this cloud session. Every number is marked **(3rd-party)** or **(official)**. Check the provider's own pricing page on the day you pay; these numbers change monthly.

---

## 1. The existing image pipeline: what it really is

| Question | Answer (verified in the code: `studio/production/images.py`, cinematic worktree `studio/production/posed.py`, `poc/ep3/gen_scenes.py`) |
|---|---|
| Provider and model | **There is no hosted provider.** Images are made by **SSD-1B** (`segmind/SSD-1B`, Apache-2.0), a distilled, smaller SDXL. It runs locally on the cloud container's CPU through Hugging Face `diffusers` 0.43 (`StableDiffusionXLPipeline`, DPM-Solver++ Karras, bf16). Claude does not draw the images; Claude writes the prompts and the scripts. `sdxl` (SDXL base 1.0) is also registered but unused because it is about twice as slow. |
| Settings | 24 steps, CFG 6–6.5, scenes 1344×768, character sheets 832×1216. About 125–140 s per image on 4 CPU cores when nothing else runs, and 400–770 s when Whisper or a second job competes for the CPU. |
| Reference images / identity | **IP-Adapter Plus + Plus-Face** (`h94/IP-Adapter`, SDXL ViT-H, Apache-2.0), with weights remapped to SSD-1B. One approved "master" image per character is used for both the body and a face crop (`poc/ep3/refs.json`). Scales are 0.25–0.55, chosen so the prompt can still change the scene. |
| Pose control | **ControlNet OpenPose SDXL** (`xinsir/controlnet-openpose-sdxl-1.0`, Apache-2.0) is available in `posed.py` but is used only in tests. Ep3 scenes use pose from the text prompt only. |
| Editing / inpainting | None in the pipeline. There is no LoRA or identity training either. |
| Hosted vs local | 100 % local, CPU. There is no API key, no rate limit and no cost apart from time. Weights are in `data/models` (14 GB in total, including Depth Anything V2 Small and the Whisper models). |
| API usage, limits, cost | **$0.** The only limits are CPU time (about 2–2.5 min per image) and 15 GB RAM (two SSD-1B jobs at once ran out of memory). |

### Why faces and poses change between shots

1. **A small model.** SSD-1B is a distilled SDXL. It is weakest at faces, eyes, hands, held objects (veena, noose) and scenes with more than one person. This is the main cause of the "eyes not clear" problem.
2. **IP-Adapter is a hint, not an identity lock.** At 0.25–0.55 the prompt wins over the reference; above about 0.7 every shot copies the reference pose and framing. There is no setting that gives both.
3. **No regional conditioning.** One face embedding is applied to the whole image, so in two-person shots both people drift toward the same face. This caused Ep3 a01 (two women instead of Savitri and Satyavan) and Ep3 a03 (Yama missing).
4. **Pose comes only from text** (77-token CLIP limit), so "kneeling", "drinking" or "walking behind" are often ignored. The IP body reference also pulls shots toward a standing pose.
5. **A different seed per shot**, which is needed for variety, also means a different face.
6. **Every shot is a still.** Motion comes afterwards from depth parallax (Depth Anything V2 Small) and camera moves. **That is camera movement, not character animation**, and it is labelled as such.

### Components that a video workflow can reuse

- The approved character masters and `refs.json` become the reference/first-frame images for image-to-video.
- `scenes_full.py` shot list (61 shots tied to narration lines) and `timing.py` (line times from the WAV) become the clip list and the target length of each clip.
- The FFmpeg pipeline handles cutting, xfade, and the sound engine (cuesheets, CC0 library, ducking, -14 LUFS).
- ASS captions with complex Telugu shaping.
- HyperFrames title, shloka and end cards; the parallax fallback for shots video can't do.
- `studio` job lock, memory monitor, QC, provenance (it already labels AI voice; it would get a similar "AI-generated video" disclosure).

---

## 2. Direct video providers compared

Audio note for **all** providers: we only use the picture. The generated audio, if any, is discarded (`ffmpeg -an`) and the user's Telugu WAV stays the master track, unchanged. So "can Telugu narration stay separate" is **yes for every provider**. The real question is whether you pay extra for audio you throw away.

| | Google Veo 3.1 | Runway (Gen-4 / 4.5) | Kling 3.0 | Vidu Q3 / Q4 | Seedance 2.0 (ByteDance) | Wan 2.2 (open weights) |
|---|---|---|---|---|---|---|
| Image-to-video | Yes, first frame and first+last frame | Yes (Gen-4 Turbo, Gen-4.5) | Yes, start and end frame | Yes | Yes | Yes (TI2V-5B, I2V-14B) |
| Character references | **Up to 3 reference images** ("ingredients") (official blog) | Gen-4 "References" from one image (official launch post); an early independent test found it weaker than claimed | Elements/references on the Omni/O1 variants; plain 3.0 = start/end frame (3rd-party, conflicting) | **1–7 references (Q3), up to 15 (Q4)**: the strongest multi-character feature found (3rd-party) | **Up to 9 reference images + 3 videos** (3rd-party) | None built in; first frame only, which in practice is enough for a 5 s shot |
| Max clip | 4 / 6 / 8 s; scene extension exists | 5 or 10 s (Gen-4) | 3–15 s (3rd-party) | about 4–16 s depending on mode | 4–15 s | 5 s (121 frames at 24 fps for TI2V-5B) |
| Resolution | 720p, 1080p, 4K | 720p | 720p / 1080p | 540p–1080p | 480p–4K | TI2V-5B 720p; 14B 480p/720p |
| API | Gemini API / Vertex AI (paid, billing account required). **Note:** the `-preview` model IDs were shut down on 2026-10-22; use the GA IDs | Yes (developer portal, prepaid credits) | Yes, official API is separate from app subscriptions; also via resellers | Yes (official + resellers) | Via BytePlus and resellers | No API needed: runs on your own GPU (Kaggle) |
| Price per second (3rd-party) | Standard about **$0.40/s**; Fast about $0.10–0.15/s; Lite about $0.05/s (720p) | Gen-4 Turbo **$0.05/s**, Gen-4.5 $0.12/s | **$0.084/s** 720p, $0.112/s 1080p (no sound); sound ×1.5 | about $0.02–0.15/s (Q3 reference) | about $0.08–0.10/s (720p, resellers); cheapest 480p modes lower | **$0** on Kaggle (free GPU time) |
| Cost of one 5 s clip | Lite ≈ $0.25–0.40, Fast ≈ $0.50–0.75, Standard ≈ $2.00 (Veo bills 4/6/8 s, so a 5 s shot costs at least 6 s) | Turbo ≈ $0.25, 4.5 ≈ $0.60 | ≈ $0.42 (720p) | ≈ $0.10–0.75 | ≈ $0.40–0.50 | $0 (≈ 10–20 GPU-min) |
| Free access | **No free API tier** for Veo. The Gemini app's free/trial usage is watermarked and personal use only | **One-time** 125 credits on the free plan (≈ 25 s Turbo), watermarked: a **trial, not ongoing** | Web app: small **daily credits that expire**, watermark, no commercial use on the free plan. API: prepaid packs (trial pack ≈ $9.80) | Limited free credits on the web app (trial) | Trial credits on the Dreamina/CapCut apps | Free, but only while Kaggle keeps its free GPU quota (≈ 30 h/week, not guaranteed) |
| Commercial / YouTube monetisation | Paid API output: allowed under Google's terms; SynthID watermark is invisible and stays | Paid plans: you own outputs | Paid plans / API: commercial use allowed; **free plan: not** | Paid: yes | Paid: yes (check the BytePlus terms) | **Apache-2.0**: commercial use allowed; you are responsible for the content |
| Known limits | Expensive; strict person/likeness filters; audio is billed even if discarded | 720p; short; consistency weaker than the marketing says | Queue times on the web app; the API docs and reference support differ by variant | Mostly reseller documentation; quality varies by mode | No clear official rate card; reseller prices differ 5× | Needs a GPU; 5 s max; hands and faces drift at 480p; 5B model is less sharp than paid ones |

Other models I checked and set aside (no real advantage for this use case):
- **LTX-2.3:** community licence (free below $10M revenue), needs 24–32 GB VRAM.
- **HunyuanVideo:** Tencent licence with territory limits, needs 60–80 GB VRAM.
- **Wan 2.5/2.6:** API-only and paid, similar to Kling.
- **Pika / Hailuo / Sora:** free tiers are watermarked and non-commercial, and their API pricing gives no advantage over Kling or Vidu.

**On this machine (4 CPU cores, no GPU):** none of the video models can run here in practical time. Wan 2.2 TI2V-5B on CPU would need many hours per 5 s clip, plus a roughly 20 GB+ download. **On the laptop (i3, 8 GB, no GPU): impossible.** Local video generation is realistic only on a free Kaggle T4 (16 GB) or on paid GPUs.

---

## 3. Actual free versus paid costs

**Truly free, with no expiry:**
- the current local pipeline: SSD-1B images + parallax, $0;
- a small open model (Wan 2.1 VACE 1.3B; see revision 2, section 4) on Kaggle's free T4 GPU quota. The Wan 2.2 TI2V-5B estimate below is **superseded**: it is not credible on a T4.

The Kaggle quota is a weekly allowance that Kaggle can change; it is not a contract. It needs a phone-verified Kaggle account. Rough estimate for TI2V-5B on a T4: 10–20 min per 5 s 720p clip, because the T4 is slower than the consumer GPUs in published benchmarks. That gives about **90–180 clips per week**, before failed attempts. This is **not measured yet**; the PoC would measure it.

**Free but not usable for publishing:** the web-app free credits of Kling, Runway, Vidu, Seedance/Dreamina and the Gemini app. They are watermarked and/or for non-commercial use only, and most are one-time or expiring. They are useful only to judge quality by eye.

**Paid (needs your approval; none has been spent).** An episode like Ep3 has about 61 shots. If, say, 25 are done as AI video and 36 stay as parallax stills, at 5 s per clip and about 2 attempts per usable clip:

| Route | Per usable 5 s clip | 25 clips (≈ 50 attempts) |
|---|---|---|
| Vidu Q3 reference (cheap modes) | ≈ $0.20–1.50 | ≈ $5–40 |
| Kling 3.0 720p, no sound | ≈ $0.84 | ≈ $21 |
| Runway Gen-4 Turbo | ≈ $0.50 | ≈ $13 (720p only) |
| Seedance 2.0 720p | ≈ $0.80–1.00 | ≈ $20–25 |
| Veo 3.1 Fast (6 s billed) | ≈ $1.20–1.80 | ≈ $30–45 |
| Veo 3.1 Standard | ≈ $4.80 | ≈ $120 |
| Wan 2.1 VACE 1.3B on Kaggle (revision 2) | $0 | $0 (≈ 1–2 weeks of free GPU quota) |

Failed attempts usually cost money on paid APIs. Kling's API is reported not to charge for *failed* jobs (errors), but a finished clip that looks wrong is still charged.

---

## 3b. Recommended architecture (unchanged: hybrid D built on B; the local model is now Wan 2.1 VACE 1.3B, see section 4)

| Option | Verdict |
|---|---|
| **A. Direct text-to-video** | **Not recommended.** It has no character identity, so Nakula looks different in every clip. It is also the most expensive per usable shot. |
| **B. Reference-image-to-video** | **Recommended core.** The approved character masters become the first frame or the references. Identity comes from the image; the prompt only describes one simple action. |
| **C. Local open-source** | **Yes, but on Kaggle, not here or on the laptop.** Revision 2: Wan 2.2 TI2V-5B does **not** credibly fit a T4 (section 4.1); the selected model is **Wan 2.1 VACE 1.3B** (Apache-2.0, 480p). |
| **D. Hybrid (AI video + existing Blender/HyperFrames/parallax)** | **Recommended overall.** Use AI video only for the shots that *need* real character action (drinking, emerging, walking after Yama). Keep parallax stills for establishing shots, dialogue holds and wide scenes; keep HyperFrames for cards. This controls cost and shot count. |

**Recommendation: D built on B.**

1. **First frame:** a good still for each action shot (current SSD-1B + IP-Adapter, or better, FLUX.1-schnell on the same Kaggle session) with *one* character per frame where possible.
2. **Video:** 5 s from that frame with **Wan 2.1 VACE 1.3B on Kaggle (free, 480p; revision 2)**. Only if it fails the quality bar, and only with your approval, compare the same frame on **one** paid service. On paper the best value is Kling 3.0 720p or Vidu Q3 reference; Veo 3.1 is the quality ceiling but about 5× the price.
3. **Assembly:** here, unchanged.
   - Mute the clips.
   - Time them to the narration lines (`timing.json`): trim, never stretch the voice.
   - Add the sound engine and the ASS captions.
   - Add an "AI-generated visuals" disclosure in the description, and YouTube's "altered or synthetic content" label where it applies.

---

## 4. Revision 2: can it run on the free Kaggle GPU? (Kaggle hardware check, 2026-12-13)

This section supersedes the Kaggle assumptions in sections 2–3. Those sections assumed a single T4 and Wan 2.2 TI2V-5B. You pointed out that Kaggle retired the P100 on 15 Sep 2026 and now offers **GPU T4 x2**. That date matches Google Cloud's P100 end of support; I found no Kaggle announcement for it, only a third-party blog. Each card in T4 x2 is a 16 GB Turing GPU (compute capability 7.5).

### 4.1 Wan 2.2 TI2V-5B on Kaggle T4 x2: **not credible**. Not selected, not downloaded.

| Check | Finding (source) |
|---|---|
| Official VRAM requirement | `generate.py --task ti2v-5B … --offload_model True --convert_model_dtype --t5_cpu` "can run on a GPU with at least **24 GB** VRAM" (official Wan2.2 README). One T4 has 16 GB. |
| Do two T4s add up to 32 GB? | **No.** Each process sees its own 16 GB. Splitting the work needs a supported multi-GPU mode (below). |
| Supported multi-GPU mode | Official repo: `torchrun … --dit_fsdp --t5_fsdp --ulysses_size N` (FSDP shards the weights across cards, Ulysses splits the sequence). For the 5B model the official table runs multi-GPU *with* `--offload_model True --convert_model_dtype --t5_cpu`, so it was not designed to fit in less memory per card. Their multi-GPU tests used 4–8 large GPUs, and FlashAttention-3 on Hopper. |
| **Blocker: attention kernel** | The official model calls `flash_attention()` directly (`wan/modules/model.py`). Without FlashAttention-3 it `assert FLASH_ATTN_2_AVAILABLE`, and `flash_attn` is in `requirements.txt`. FlashAttention-2 supports **Ampere/Ada/Hopper only**; the T4 (Turing) is not supported (FlashAttention README). So the official single- and multi-GPU path **cannot run on a T4 without patching the model code**. Patching it is unsupported, so I did not plan it. |
| Blocker: number format | The official command converts the model to bf16. **bf16 is not native on Turing** (FlashAttention README; T4 = compute 7.5). fp16 would be needed, and it is untested for this model. |
| Diffusers route (uses PyTorch SDPA, which works on T4) | `WanImageToVideoPipeline` supports TI2V-5B, but it is **single-GPU only**: the official model cards list "Diffusers + Multi-GPU Inference" as not done. On one T4 it would need heavy CPU offload. Repo download **34.2 GB** (transformer 20.0 GB stored as fp32, text encoder 11.4 GB, VAE 2.8 GB; Hugging Face metadata, read today). Community claims of "runs on 16 GB" are unverified, and other community figures say about 28 GB in fp16. |
| Verdict | **Not a credible free option.** Worth trying only after a 1.3B model works, as a single-T4 diffusers stretch test, and only if the environment check shows enough disk and RAM. |

### 4.2 Smaller open models that fit on ONE 16 GB T4

Licences and download sizes below were read today from each Hugging Face model page (metadata API; no weights downloaded).

| Model | True image-to-video? | VRAM (source) | Download | Licence | Runs on T4? |
|---|---|---|---|---|---|
| **Wan 2.1 VACE 1.3B** (`Wan-AI/Wan2.1-VACE-1.3B-diffusers`) | **Yes, via conditioning.** VACE supports "Image/Video to Video (first frame, last frame…)" and "Subject to Video (faces, characters)" (diffusers docs). You give the first frame with a black mask and white masks for the frames to generate, plus optional `reference_images`. It is not a dedicated I2V model, so identity may weaken toward the end of the clip. | 8.19 GB is the official figure for the **T2V-1.3B** base at 480p with `--offload_model --t5_cpu` on a 4090. VACE adds control blocks, so expect about 10–12 GB (community 8–12 GB; to be measured). | **19.0 GB** (text encoder 11.4, transformer 7.2 as fp32, VAE 0.5) | **Apache-2.0**: commercial use allowed | **Likely.** Official diffusers class `WanVACEPipeline` uses PyTorch attention (no FlashAttention needed); fp16 + CPU offload of the text encoder. 480p (832×480), 81 frames = 5 s at 16 fps. |
| **Wan 2.1 Fun V1.1 1.3B InP** (`alibaba-pai`) | **Yes, dedicated start/end-frame model** ("supports first- and last-frame prediction", model card) | Similar to the above (1.3B); offload modes documented | **19.8 GB** (adds a 4.8 GB CLIP image encoder) | **Apache-2.0** | **Likely**, but it runs through Alibaba-PAI's own VideoX-Fun code, not diffusers, which is more setup risk. Backup choice. |
| Wan 2.1 T2V 1.3B | **No: text-to-video only.** The official Wan 2.1 I2V models are 14B only. | 8.19 GB | 28.9 GB (diffusers repo, fp32 text encoder) | Apache-2.0 | Runs, but cannot start from our character image, so **rejected** (no identity). |
| Wan 2.2 TI2V-5B (single T4) | Yes | 24 GB official | 34.2 GB | Apache-2.0 | Doubtful (4.1) |
| Wan 2.1 I2V 14B / Wan 2.2 A14B | Yes | far above 16 GB | 90 GB+ | Apache-2.0 | No |
| LTX-Video 2B (0.9.x) | Yes | low (about 8–12 GB, community) | 4.5–6.3 GB per checkpoint | **LTX-Video Open Weights License** (custom; commercial use with conditions) | Technically likely, but the licence is not Apache and needs your review. Kept as a fallback only if both Wan 1.3B options fail. |
| CogVideoX-5B-I2V | Yes | about 16 GB+ with offload | 21.6 GB | **CogVideoX License** (custom) | Borderline VRAM + custom licence: **rejected** |

### 4.3 Selection

**Selected: Wan 2.1 VACE 1.3B (diffusers `WanVACEPipeline`), fp16, one T4, 832×480, 81 frames (5 s at 16 fps).**
- Backup: Wan 2.1 Fun V1.1 1.3B InP.
- The second T4 is not needed. It could at most run a second clip in parallel; it does not enlarge memory.

Honest limits of the selected model:
- It is a **small 480p model**. Faces will be softer than our 1344×768 stills, and identity can drift by the end of 5 s.
- The output needs upscaling to 1080p (FFmpeg lanczos; no new model).
- Two-person action (clip 3) is its weakest case.
- Expect about **5–15 min per clip on a T4**. This is an estimate: the official figure is about 4 min on an RTX 4090, and a T4 is several times slower. The notebook will measure it.

---

## 5. Approved Nakula and Yaksha images: recovery result

- **Original master files: not recoverable.**
  - Git history: no character images were ever committed. The repository holds only 2 images in its whole history, neither of them a character.
  - Disk, uploads and scratch: no copies. Only the generation logs remain (Nakula master seed 231, Yaksha master seed 271).
  - `data/projects/ep2-yaksha-prashna/characters/v2` was deleted in the cleanup you approved.
- **Recovered instead: the approved look, taken from your published, approved Ep2 final video** (`output/HKstories-ep2-yaksha-full.mp4`, kept). Nothing was regenerated.
  - Frames were taken from the Nakula shots s15, s16, s18 and the Yaksha shots s29, s34, s37 of that video.
  - Saved in `output/HKstories-ep2-recovered-frames/`, with a contact sheet at `output/HKstories-ep2-recovered-nakula-yaksha.jpg`.
  - These frames carry the burned-in Telugu caption (bottom) and the HKstories logo (top right). A first frame for the video model would be cropped above the caption, or the clean scene frame chosen by you.
  - Shot **s16 (Nakula kneeling at the lake)** and **s29 (Yaksha rising from the lake)** are almost exactly the first frames needed for PoC clips 1 and 2.
- **No images were recreated.** If you prefer clean images without captions, recreating the masters from seeds 231/271 is possible (about 5 min of CPU each). It would be shown to you for approval first.
- Ep3 Savitri (forest) and Yama references still exist (`savitri_forest_ip/master_s303.png`, `yama_user/master_user.png`). Clip 3 needs one new first frame with both of them, which would be shown to you for approval before any video run.

---

## 6. Three-clip PoC plan (revised) and setup steps

**Clips** (5 s each, 832×480, fp16, one T4; generated audio: none, these models make no sound):

| # | First frame | Action prompt |
|---|---|---|
| 1 | Ep2 s16 frame (Nakula kneeling at the lake, caption cropped) | "he leans down, cups water in both hands and lifts it to his mouth to drink; ripples; camera static" |
| 2 | Ep2 s29 frame, or the calm-lake frame s26, with the Yaksha as `reference_images` | "a towering green spirit slowly rises out of the lake, water streaming off him, mist; camera static" |
| 3 | New Ep3 still (Yama walking ahead, Savitri behind), **for your approval first** | "Yama walks away along the forest path; Savitri follows a few steps behind; slow tracking shot" |

**Measurements** are unchanged from the first version:
- face similarity at the start, middle and end (and visual review by you);
- costume and items;
- natural movement (1–5);
- whether the action is performed (yes/no);
- wall-clock time per clip;
- cost per good clip ($0, plus GPU minutes used).

At most 2 attempts per clip; if it still fails, the limit is reported.

**Steps:**

| Step | What | Status |
|---|---|---|
| 0 | `kaggle/hk_env_check.ipynb`. It checks GPU type, VRAM, fp16/bf16 behaviour, PyTorch attention, peer access between the two T4s, CPU RAM, disk space, library versions and whether the three candidate model pages are reachable (metadata only). It writes `hk_env_check.json` with a verdict per candidate. **It downloads no weights, installs nothing, and needs no token.** Tested here without a GPU: it runs to the end and correctly reports "BLOCKED". | **Ready now** |
| 1 | You run step 0 on Kaggle (Settings → phone verification; New Notebook → File → Import notebook; Accelerator **GPU T4 x2**; Internet **On**; Run All) and send me the JSON. | Waiting for you |
| 2 | If the verdict for VACE 1.3B is "OK to try": I write `kaggle/wan_vace_poc.ipynb`. It downloads **19.0 GB** to Kaggle's disk (not your laptop, not this container) and generates the 3 clips. | **Needs your approval** (model download + generation) |
| 3 | You upload the outputs zip here. I measure, build contact sheets and a stitched preview, and report. | Later |

## 7. Risks and licensing limitations

- **Trials are not free access.** Runway's 125 credits are one-time; Kling's daily web credits expire and are non-commercial; the Gemini app's Veo use is not for commercial publishing. Using free-plan output on a monetised channel can break those terms.
- **Kaggle free GPU** is a policy, not a contract. The quota and rules can change, sessions are limited to about 9–12 h, and outputs must be downloaded before the session ends.
- **Licences:**
  - Wan 2.2: Apache-2.0, commercial use OK.
  - Our images: SSD-1B, IP-Adapter and ControlNet are Apache-2.0; the image encoder is MIT.
  - LTX: community licence with a revenue cap. HunyuanVideo: territory limits. Both are avoided.
  - Paid APIs: you own outputs on paid plans, but each provider restricts real-person likeness and certain content. Mythological figures are fine.
- **Disclosure:** AI-generated motion must not be presented as real footage. Label the video as AI-generated (YouTube's altered/synthetic content setting) and keep the existing provenance notes (AI voice declaration).
- **Quality risk:**
  - 5 s clips from 5B open models still drift in faces and hands, especially with two people (clip 3).
  - Durations are fixed (5 s Wan, 4/6/8 s Veo), so shots are trimmed to the narration, which itself is never stretched.
  - If a model cannot perform the action in 2 attempts, I will report it and use the parallax still instead, without repeated paid retries.
- **Cost drift:** reseller prices differ up to 5× and change often; confirm on the provider's page before buying. Veo bills generated audio you don't use.
- **Data/privacy:** no personal information, voice or tokens go into notebooks or git. The repository is public: `data/` and `output/` stay gitignored, and only scripts and this report are committed.
- **Storage:** the Wan weights stay on Kaggle. This container has 33 GB free and nothing large needs to be downloaded here for the PoC.

---

## Sources (third-party unless marked)

- Veo:
  - [Google Developers Blog: Introducing Veo 3.1 in the Gemini API](https://developers.googleblog.com/en/introducing-veo-3-1-and-new-creative-capabilities-in-the-gemini-api/) (official)
  - [Gemini API Veo docs](https://ai.google.dev/gemini-api/docs/veo?hl=en) (official; not reachable from this session, cited via search)
  - [Veo reference-image forum thread](https://discuss.ai.google.dev/t/veo-3-1-reference-images-docs-say-available-api-says-not-supported/111853)
  - [magichour: Veo 3 pricing](https://magichour.ai/blog/veo-3-pricing)
  - [layer3labs: Veo 3 pricing](https://www.layer3labs.io/guides/veo-3-pricing)
  - [benchlm: Veo pricing](https://benchlm.ai/media-pricing/veo)
- Runway:
  - [Runway Gen-4 research post](https://runwayml.com/research/introducing-runway-gen-4) (official)
  - [Runway Help: Creating with Gen-4](https://help.runwayml.com/hc/en-us/articles/37327109429011-Creating-with-Gen-4) (official)
  - [DataCamp Gen-4 test](https://www.datacamp.com/tutorial/runway-gen-4)
  - [activepieces: Runway API pricing](https://www.activepieces.com/blog/runway-api-pricing-per-second-for-every-video-model)
  - [eesel: Runway pricing](https://www.eesel.ai/blog/runway-ai-pricing)
- Kling:
  - [costbench: Kling API](https://costbench.com/software/ai-media-apis/kling-api/)
  - [aireiter: Kling API pricing](https://aireiter.com/blog/kling-api-pricing)
  - [Krea: Kling 3.0 API guide](https://www.krea.ai/blog/kling-3-0-api-access-guide-pricing-code-examples-for-multi-shot-ai-video)
  - [GetImg: Kling 3 Pro](https://getimg.ai/developers/kling-3)
  - [WaveSpeed: Kling v3.0 Std](https://www.wavespeed.ai/models/kwaivgi/kling-v3.0-std/image-to-video)
  - [Novita: Kling 3.0](https://blogs.novita.ai/kling-v3-0-on-novita/)
- Vidu:
  - [magichour: Vidu review](https://magichour.ai/blog/vidu-ai-review)
  - [aiapiplaybook: Vidu Q3 reference-to-video](https://aiapiplaybook.com/blog/vidu-q3-reference-to-video-api-complete-developer-guide/)
  - [unifically: Vidu Q4](https://unifically.com/blogs/vidu-q4)
- Seedance:
  - [unifically: Seedance 2.0](https://unifically.com/vi/blogs/seedance-2.0)
  - [Atlas Cloud: Seedance 2.0](https://www.atlascloud.ai/blog/ai-updates/seedance-2-0-api-complete-guide-to-multimodal-video-generation-2026)
  - [WaveSpeed: Seedance 2.0](https://www.wavespeed.ai/blog/posts/introducing-bytedance-seedance-2-0-image-to-video-on-wavespeedai/)
  - [Dreamina: Seedance pricing](https://dreamina.capcut.com/seedance/seedance-2-0-pricing)
  - [DEV: Seedance cost breakdown](https://dev.to/lee_315dd1e13420e63e2b813/video-generation-pricing-fully-itemized-what-a-second-of-seedance-20-actually-costs-2min)
- Revision 2 (Kaggle and small models):
  - [Wan2.2-TI2V-5B model card](https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B) (official: 24 GB requirement, multi-GPU flags)
  - [Wan2.2 attention.py](https://github.com/Wan-Video/Wan2.2/blob/main/wan/modules/attention.py) and [requirements.txt](https://github.com/Wan-Video/Wan2.2/blob/main/requirements.txt) (official)
  - [FlashAttention README](https://github.com/Dao-AILab/flash-attention) (official: Turing/T4 not supported, bf16 needs Ampere+)
  - [Wan2.1-VACE-1.3B](https://huggingface.co/Wan-AI/Wan2.1-VACE-1.3B) and [-diffusers](https://huggingface.co/Wan-AI/Wan2.1-VACE-1.3B-diffusers) (official)
  - [Wan2.1-T2V-1.3B](https://huggingface.co/Wan-AI/Wan2.1-T2V-1.3B) (official: 8.19 GB)
  - [Diffusers Wan docs](https://github.com/huggingface/diffusers/blob/main/docs/source/en/api/pipelines/wan.md) (official: VACE first-frame/subject conditioning)
  - [Wan2.1-Fun-V1.1-1.3B-InP](https://huggingface.co/alibaba-pai/Wan2.1-Fun-V1.1-1.3B-InP)
  - [LTX-Video licences](https://huggingface.co/Lightricks/LTX-Video)
  - [CogVideoX-5b-I2V licence](https://huggingface.co/THUDM/CogVideoX-5b-I2V/blob/main/LICENSE)
  - [Google Cloud P100 end of support](https://docs.cloud.google.com/compute/docs/eol/p100-eos)
  - [Colab vs Kaggle 2026 (3rd-party, P100 retirement claim)](https://aiagentskit.com/blog/google-colab-vs-kaggle-notebooks-free-gpu/)
  - [willitrunai: Wan 2.2 TI2V 5B VRAM](https://willitrunai.com/video-models/wan-video-2-2-ti2v-5b)
  - [aifilms: VACE overview](https://studio.aifilms.ai/blog/vace-wan-2-1-open-source-all-in-one-video-editing)
  - [runpod-wan-5b (diffusers ≥ 0.36 for TI2V-5B)](https://github.com/ic4pi/runpod-wan-5b)
- Wan / open models:
  - [computingforgeeks: run Wan locally](https://computingforgeeks.com/run-wan-video-generation-locally/)
  - [localaimaster: Wan guide](https://localaimaster.com/blog/wan-video-generation-guide)
  - [framesurfer: Wan](https://framesurfer.com/blogs/wan-ai-video-generator)
  - [8frame: Wan 2.5 free](https://www.8frame.co/blog/how-to-use-wan-2-5-for-free)
  - [spheron: GPU guide](https://spheron.network/blog/ai-video-generation-gpu-guide)
  - [magichour: LTX-2.3 vs Wan 2.2](https://magichour.ai/blog/ltx-2-3-vs-wan-2-2)
- Free tiers:
  - [fast.io: free AI video generators](https://fast.io/resources/best-free-ai-video-generators-2026/)
  - [wavespeed: no-watermark generators](https://wavespeed.ai/blog/posts/free-ai-video-generator-no-watermark/)
