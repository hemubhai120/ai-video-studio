# HKstories: direct AI video generation, feasibility report and proof-of-concept plan

Date: 2026-12-13. This is a research report only. Nothing was downloaded, no paid request was sent, no account was opened and no protected branch was changed.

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
- Wan 2.2 TI2V-5B / Wan 2.1 1.3B on Kaggle's free T4 GPU quota.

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
| Wan 2.2 on Kaggle | $0 | $0 (≈ 1–2 weeks of free GPU quota) |

Failed attempts usually cost money on paid APIs. Kling's API is reported not to charge for *failed* jobs (errors), but a finished clip that looks wrong is still charged.

---

## 4. Recommended architecture

| Option | Verdict |
|---|---|
| **A. Direct text-to-video** | **Not recommended.** It has no character identity, so Nakula looks different in every clip. It is also the most expensive per usable shot. |
| **B. Reference-image-to-video** | **Recommended core.** The approved character masters become the first frame or the references. Identity comes from the image; the prompt only describes one simple action. |
| **C. Local open-source** | **Yes, but on Kaggle, not here or on the laptop.** Wan 2.2 TI2V-5B (Apache-2.0) is the only good model that is free for commercial use and fits a free 16 GB GPU. |
| **D. Hybrid (AI video + existing Blender/HyperFrames/parallax)** | **Recommended overall.** Use AI video only for the shots that *need* real character action (drinking, emerging, walking after Yama). Keep parallax stills for establishing shots, dialogue holds and wide scenes; keep HyperFrames for cards. This controls cost and shot count. |

**Recommendation: D built on B.**

1. **First frame:** a good still for each action shot (current SSD-1B + IP-Adapter, or better, FLUX.1-schnell on the same Kaggle session) with *one* character per frame where possible.
2. **Video:** 5 s from that frame with **Wan 2.2 TI2V-5B on Kaggle (free)**. Only if it fails the quality bar, and only with your approval, compare the same frame on **one** paid service. On paper the best value is Kling 3.0 720p or Vidu Q3 reference; Veo 3.1 is the quality ceiling but about 5× the price.
3. **Assembly:** here, unchanged.
   - Mute the clips.
   - Time them to the narration lines (`timing.json`): trim, never stretch the voice.
   - Add the sound engine and the ASS captions.
   - Add an "AI-generated visuals" disclosure in the description, and YouTube's "altered or synthetic content" label where it applies.

---

## 5. Three-clip proof of concept

**Clips** (5 s each, one simple action, 720p, 16:9, 16–24 fps, generated audio discarded):

| # | Shot | First frame | Action prompt (short) |
|---|---|---|---|
| 1 | Nakula at the lake | Nakula standing at the lake shore (Ep2 reference) | "walks to the water's edge, kneels, cups water in both hands and lifts it toward his mouth; camera static" |
| 2 | Yaksha emerging | Calm lake with mist (scene plate) + Yaksha reference | "a towering figure slowly rises out of the lake, water streaming off him, ripples spreading; camera static" |
| 3 | Savitri following Yama | Savitri (forest) behind Yama on a forest path | "Yama walks away along the path; Savitri follows a few steps behind; slow tracking shot" |

**Important: the Ep2 references were deleted in the cleanup you approved.** Nakula and Yaksha masters can be regenerated exactly from `poc/ep2/characters_v2.json` (Nakula seed 231, Yaksha seed 271) with `poc/ep2/gen_refs.py`, about 5 min of CPU, or you can send me the images you approved. Ep3 Savitri/Yama masters still exist (`savitri_forest_ip/master_s303.png`, `yama_user/master_user.png`).

**Measurement** (filled in for every attempt; 2 attempts maximum per clip per model, then report the limitation):

| Measure | How |
|---|---|
| Face consistency at start / middle / end | Frames at 0 %, 50 %, 100 %. Face-embedding similarity to the master (InsightFace/ArcFace on Kaggle, or the IP-Adapter image encoder here), plus my visual check and yours. Pass if the score stays within 15 % of frame 0 and you recognise the character. |
| Costume and body | Side-by-side contact sheet (master vs 3 frames): crown, colours, jewellery, items (veena, noose), body build. |
| Natural movement | Watched at full speed: no melting limbs, no extra fingers or legs, no sliding feet, no flicker. Scored 1–5. |
| Action actually performed | Yes/no per required beat (kneel; hands to mouth; rises from water; Savitri walks behind Yama). Camera moves alone do not count. |
| Generation time | Wall clock per clip from the notebook log (GPU type noted). |
| Real cost per successful clip | (total spent) ÷ (clips that pass every measure). For Kaggle: $0 + GPU minutes used. |

The output is one contact sheet + one 15 s stitched preview per model + a results table.

---

## 6. Exact setup steps (nothing has been done; each step waits for your OK)

**Step 0, here, free, no download:** regenerate the Nakula/Yaksha masters from seeds (or you upload them). Make the three first-frame images at 1280×720.

**Step 1, Kaggle, free (needs your Kaggle account; I cannot reach Kaggle from this session):**
1. kaggle.com → sign in → Settings → verify your phone number (this enables the GPU and internet in notebooks).
2. Create Notebook → Session options: Accelerator **GPU T4 x2** (one is used), Internet **On**.
3. Upload the notebook I will write (`kaggle/wan22_poc.ipynb`) and add the three first-frame PNGs as a Kaggle Dataset (private).
4. The notebook will:
   - `pip install` diffusers/transformers;
   - download **Wan2.2-TI2V-5B-Diffusers** (about 20 GB, Apache-2.0) into Kaggle's own disk, not your laptop and not this container;
   - generate each clip with a fixed seed, using CPU offload to fit 16 GB;
   - save MP4 + timing log + face-similarity scores to `/kaggle/working`.
5. Download the outputs zip and upload it here. I then build the contact sheets and the stitched preview with FFmpeg and fill in the results table.
   - No API keys or tokens are put in the notebook. If Hugging Face asks for a login for this model (it normally doesn't), you add your token as a Kaggle *Secret*, never in a cell.

**Step 2, optional and paid, only after Step 1 results and your explicit approval for a named service and an amount:**
1. You create the account and buy the smallest pack yourself (e.g. Kling API trial pack ≈ $9.80, or a Vidu/Runway credit pack).
2. You store the key with the session's secure credential form, never in chat or in git.
3. I run the *same* three first frames, at most 2 attempts each, and add them to the same table.

---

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
