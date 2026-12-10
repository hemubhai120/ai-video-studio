# HKstories AI Video Studio: Phase 2 architecture proposal (v3, zero-cost)

**Status: PROPOSAL, awaiting approval.** No code is written and nothing is
installed for Phase 2. Phase 1 (`main`) is unchanged.
Revised 2026-12-09.

**This version replaces:**

- **v1:** paid providers with a ₹1,500/month budget.
- **v2:** the zero-cost feasibility report given in chat.

**Labels used in this document:**

- *(verify)*: a fact to re-check at the official source before we rely on it.
- *(estimate)*: a number to benchmark in Phase Z0.

## 0. What changed from v1/v2

| Topic | v1 (paid) | v3 (this document) |
|---|---|---|
| Budget | ₹1,500 target, ₹2,000 cap, paid APIs | **₹0 additional spending.** No paid APIs, subscriptions, credits or purchases |
| "AI" text work | Claude/Gemini **API** called by scripts | **Claude Pro, interactively, in Claude Code sessions.** Scripts never call an LLM. Pro is not treated as API credit |
| Structure | One generation pipeline | **Two separate modes:** Mode A (real footage) and Mode B (facts and storytelling), on a **shared production layer** and a **shared publishing layer** |
| Topics | Telugu stories and mythology | **All categories:** biology, science, space, mythology, devotional, history, mysteries, nature, world facts, … |
| Research | none | Research and fact verification, a claims register, three angles, hooks, and rules for tradition-aware mythology |
| Writing | script only | Retention engine: hook, curiosity transitions, conclusion, engagement question, repetition and clickbait checks |
| Quality | Phase 1 report | **QC gate:** coverage gaps, pacing, audio balance, subtitle sync, unsupported claims |
| Formats | Shorts ≤ 60 s | **Shorts up to 2 min** (9:16, user-selectable); **long-form 5–6 min by default** (16:9); custom durations |
| Discovery | none | **Topic Discovery:** 10 ideas, each with why it should work, format, hooks and angles |
| Publishing | API upload | Publish pack, thumbnail, Instagram caption, **internal** SEO score, quality report, and **approval before publishing**. Official APIs only |

## 1. Rules this architecture obeys

1. **Zero additional spending.**
   - Only free and open-source tools, free official APIs, and the user's own hardware.
   - Claude Pro is used only through its own interactive apps, within its usage limits.
   - No Pro login is ever turned into an API key.
   - No billing or authentication is bypassed.
   - Any paid option is listed only as "not used" unless the user explicitly approves it.
2. **Phase 1 stays untouched.** Phase 2 *writes inputs* for the existing engine
   (`project.json`, media, narration, subtitles) and *reads its outputs*. Two
   small, backward-compatible additions to Phase 1 might help later (§10). Each
   one needs separate approval, and nothing depends on them.
3. **No duplicated functionality.** Every Phase 2 stage first maps to an existing
   script (§9). New code covers only real gaps.
4. **Commercial-safe licences only.** YouTube monetisation counts as commercial
   use, so non-commercial models are excluded (§11).
5. **Human approval gates:**
   - brief → research → angle → script → storyboard → assets → render → **publish**.
   - Nothing is ever published without an explicit approval record.
6. **Honesty in content:**
   - Unsupported claims are flagged and kept out of narration by default.
   - Mythology is labelled by source or tradition.
   - No exaggerated clickbait.
7. **Secrets never enter the repo.** OAuth tokens are stored outside the repo, or
   as environment network secrets.

## 2. Where the work runs (the key design decision)

There is no Anthropic API budget, so the system is split into three execution contexts:

| Context | Who or what | Does | Cost |
|---|---|---|---|
| **C1: Claude Code session** (Claude Pro, interactive) | Claude working with the user, guided by repo playbooks (`studio/playbooks/*.md`) | Topic discovery, web research and claim checking, angles, hooks, Telugu script, retention review, storyboard and visual specs, choosing clips from contact sheets, SEO text | Included in Pro, within its usage limits |
| **C2: local CPU** (this cloud container, or the user's PC) | Deterministic Python/Node tools: Phase 1 plus new ones | Footage analysis, schema validation, timing, subtitles (Whisper), assembly, QC, Shorts, thumbnails, publish pack, API upload | Free |
| **C3: free GPU** (Kaggle, Colab, or the user's own NVIDIA GPU) | A notebook generated from a **job manifest**, run by the user | Image generation, character LoRA, optional AI video clips, optional IndicF5 voice | Free quota |

**How the contexts connect:**

- Every C1 step writes a **versioned file** (Markdown and JSON) into the project.
- C2 tools validate those files against JSON schemas and continue from them.
- This keeps the pipeline repeatable and auditable, and lets an approved step be
  re-run without Claude.

If Claude usage runs out mid-month, the user can still edit the files by hand.

An optional fallback is a local open LLM (for example through Ollama). It is
**not recommended** for writing Telugu (quality is weak and CPU is slow) and
is out of scope unless the user asks for it.

## 3. Architecture overview

```
 ┌────────── MODE A: Real-Life Footage Editor ──────────┐  ┌──── MODE B: Facts & Storytelling Creator ────┐
 │ A1 ingest + proxies         (C2)                     │  │ B0 Topic Discovery (10 ideas)      (C1)      │
 │ A2 footage analysis         (C2: ffmpeg/Whisper)     │  │ B1 brief: topic | full script | partial(C1)  │
 │ A3 contact sheets + moment scoring (C2)              │  │ B2 research + claims register      (C1)      │
 │ A4 moment selection w/ user context (C1 + user)      │  │ B3 3 angles + hooks + recommendation (C1)    │
 │ A5 narration: create | match user VO (C1/C2)         │  │ B4 script: write | improve | expand (C1)     │
 │ A6 edit decision list -> storyboard.json             │  │ B5 retention review + storyboard   (C1)      │
 └───────────────────────────┬──────────────────────────┘  └──────────────────────┬───────────────────────┘
                             └──────────────► storyboard.json ◄───────────────────┘
                                             (one shared contract)
 ┌──────────────────────────── SHARED PRODUCTION LAYER ─────────────────────────────────────────────────┐
 │ P1 asset resolver: library reuse → user footage → licensed/public-domain stock → HyperFrames         │
 │    motion graphic → free-GPU generation (C3 job manifest) → else "MISSING VISUAL" (never filler)      │
 │ P2 narration: user recording | IndicF5 own-voice (C3) | per-scene WAVs, cleanup + loudness (C2)       │
 │ P3 timing: per-scene durations from narration; sentence-level Telugu subtitles + highlighted words    │
 │ P4 compile storyboard → project.json (existing format)                                                │
 │ P5 ▶ Phase 1 engine, unchanged: scripts/produce.py (Ken Burns, transitions, cards, music/SFX ducking, │
 │    -14 LUFS master, thumbnail, report)                                                                │
 │ P6 smart QC gate (coverage, pacing, audio, subtitle sync, claims, duration) → qc_report               │
 │ P7 derivatives: Shorts (≤ 2 min, 9:16) cut from long-form, or native Shorts                           │
 └──────────────────────────────────────────────┬────────────────────────────────────────────────────────┘
 ┌──────────────────────────── SHARED PUBLISHING LAYER ─────────────────────────────────────────────────┐
 │ X1 publish pack: YouTube title/description/chapters/tags/keywords, Instagram caption + hashtags (C1)  │
 │ X2 thumbnail concept + image (make_thumbnail.py + library/generated background)                       │
 │ X3 internal SEO score (heuristic, NOT a YouTube score) + quality report                              │
 │ X4 approval record (hash of final files) → X5 upload: manual, or official YouTube / Instagram API     │
 └───────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

### Proposed layout (all new; no existing file is moved or renamed)

```
studio/
  schemas/            brief, research, angles, storyboard, media_index, qc_report, publish_pack (JSON Schema)
  playbooks/          Markdown instructions Claude follows in C1 (research, mythology rules,
                      retention, storyboard, topic discovery, SEO, Telugu style guide)
  mode_a/             ingest.py, analyze.py, contact_sheet.py, edl.py
  mode_b/             brief.py (scaffolds files), claims.py (register checks), script_lint.py
  production/         resolve_assets.py, narration_prep.py, timing.py, subtitles_plus.py,
                      compile_project.py, qc.py, shorts.py, gpu_jobs.py (manifest + notebook)
  publishing/         publish_pack.py, seo_score.py, approve.py, youtube_api.py, instagram_api.py
  library/            index tooling for the reusable asset library
scripts/studio.py     one CLI: `studio.py new|analyze|research-check|storyboard|produce|qc|shorts|publish`
templates/hyperframes/{location-card, fact-card, diagram-card, chapter-card}   new templates (additive)
tests/                pytest + an extension of the test_studio.sh style (separate script; test_studio.sh untouched)
```

## 4. Shared data contracts (per project: `projects/<slug>/`)

| File | Written by | Contents |
|---|---|---|
| `brief.json` | user + C1 | mode (A/B), category, topic or input script, audience, language (te), **format** (`shorts`/`youtube`), **target duration**, tone, constraints |
| `research.md` + `claims.json` | C1 (B2) | Sources, plus a claims register (§6.2) |
| `angles.json` | C1 (B3) | 3 angles, 5+ hooks, recommendation and reasons |
| `script.te.md` | C1 (B4) | Telugu narration split into sentences; each sentence links to claim IDs |
| `storyboard.json` | C1 (A6/B5) | **The shared contract**, described below |
| `media_index.json` | C2 (A2) | Mode A: per-clip metadata, analysis scores, candidate moments |
| `gpu_job.json` + `.ipynb` | C2 (P1) | Images or clips to generate, prompts, seeds, model and licence, character LoRA |
| `project.json` | C2 (P4) | **The existing Phase 1 format, generated, not hand-written** |
| `qc_report.json/.md` | C2 (P6) | Pass, warn or fail checks |
| `publish_pack.json/.md` | C1 + C2 | Metadata, SEO score, approval status |

`storyboard.json` holds, **per scene**:

- id, chapter, narration sentence IDs, target and actual duration;
- **visual**:
  - source type (footage / library / stock / generated / motion-graphic) and the asset reference;
  - subject, characters (bible IDs) and environment (bible ID);
  - shot type, camera angle, camera movement and lens feel;
  - lighting, atmosphere and colour grade;
- the transition in and out;
- music cue (mood, intensity) and SFX cues with offsets;
- **emphasis words** (subtitle highlights);
- on-screen text;
- relevance note (why this visual supports this sentence);
- `status` (planned / resolved / missing).

The character and environment bibles (`library/characters/*.json`,
`library/environments/*.json`) fix the following, reused across episodes:

- for characters: appearance, costume, colour palette, prompt fragments and
  negative prompts, LoRA name, and reference images;
- for environments: the equivalent fixed descriptions and references.

## 5. MODE A: Real-Life Footage Editor

**Input:**

- Raw travel, event or personal clips, in `projects/<slug>/footage/`.
- The user's context: location, date, people, story intent, the must-include moments, and what to avoid.
- Optionally, the user's own voice-over.

| Step | How (free) | Existing or new |
|---|---|---|
| A1 Ingest | ffprobe metadata: duration, fps, rotation, creation time, GPS tags if present. Normalise VFR phone footage and make 540p proxies for fast analysis | ffprobe helpers exist in `scripts/lib/studio.py`; **new**: `mode_a/ingest.py` |
| A2 Analyse | FFmpeg filters, all present in the installed 6.1 build (checked): `scdet` (shot boundaries), `blurdetect` (focus), `signalstats` (exposure and colour), `vidstabdetect` (shake), `freezedetect`, `ebur128`/`silencedetect` (audio). Whisper on clip audio (speech, crowd noise) | Whisper wrapper exists (`make_subtitles.transcribe`); **new**: `mode_a/analyze.py` → `media_index.json` |
| A3 Score and contact sheets | Rule-based score per moment (sharpness, stability, exposure, motion, speech, not a duplicate) plus keyframe contact-sheet PNGs | **new** |
| A4 Select moments | Claude (C1) **looks at the contact sheets** together with the user's context and the scores, and proposes the story order and in/out points. The user approves or edits | playbook |
| A5 Narration | **Create:** Claude writes Telugu narration from the context and the chosen moments; the user records it or uses IndicF5. **Match:** the user's voice-over is transcribed (Whisper word timestamps) and clips are placed under the sentences they illustrate | `sync_av.py` (offset, replace, fit), `merge_narration.py` exist |
| A6 Edit | `storyboard.json` with `video` scenes and `start` in-points. The Phase 1 `images_to_video.py` already supports `video` + `start` scenes, transitions and `fit` | exists |
| Cinematic effects | Stabilise (`vidstabdetect`/`vidstabtransform`), grade (`lut3d` with free/self-made LUTs, `eq`), speed ramps (`setpts`), letterbox, location and date title cards (new HyperFrames `location-card`) | FFmpeg present; **new**: `production/effects.py` and a template |
| Original audio | Keep ambient or speech under the narration: `merge_narration.py --keep-original` | exists |
| Music, subtitles, master | Shared layer and Phase 1 | exists |

**Privacy:**

- Strip GPS and other metadata from published files (the final encode already re-muxes; this needs verifying in QC).
- Warn when strangers' faces or minors are prominent. The user decides.

## 6. MODE B: Facts and Storytelling Creator (all categories)

### 6.1 Inputs and flow

| Input type | Path |
|---|---|
| 1. Simple topic or idea | B2 research → B3 angles and hooks → **user picks** → B4 write |
| 2. Complete script | B2 **verifies its claims** → B4 *improve*: retention, clarity, Telugu style; content is kept unless a claim is unsupported → B5 |
| 3. Partial script | B2 researches the gaps → B4 *expand*: fills the outline in the user's voice and marks the added sentences → B5 |

**Categories** live in `studio/playbooks/categories/*.md`. Each one has:

- source priorities;
- a visual strategy;
- a tone;
- sensitivity notes.

The categories are: human body and biology, science and technology, space,
mythology (Mahabharata / Ramayana / Puranas), devotional and temples, history and
ancient civilisations, mysteries, nature and animals, geography and world facts,
and general (any other topic).

### 6.2 Research and content intelligence (B2–B3, in C1)

- **Sources:**
  - Claude researches in the session with its web search and fetch tools.
  - **Claude's own memory is never cited as a source.**
  - Source priority per category, for example:
    - peer-reviewed papers, NASA/ESA, WHO/NIH;
    - encyclopaedias and university pages;
    - museum and archaeological survey pages;
    - critical editions and translations of scriptures;
    - temple trust (devasthanam) official sites.
- **Claims register (`claims.json`).** For each claim it records:
  - `id` and the text;
  - `type`: fact / statistic / scriptural / traditional-belief / regional-variation / modern-interpretation / folklore / hypothesis / opinion;
  - `status`: **verified** (two or more independent reliable sources, or one authoritative primary source) / **single-source** / **disputed** / **unsupported**;
  - the sources (URL, title, accessed date);
  - for scriptural claims, the text, edition and location where known (for example: Vyasa Mahabharata, Critical Edition, parva/adhyaya; Valmiki Ramayana, kanda/sarga);
  - for regional claims, the tradition, for example Andhra Mahabharatamu (Kavitrayam), Molla Ramayanam, or local sthala purana.
- **Rules:**
  - Unsupported claims are kept out of narration.
  - Disputed claims are narrated as disputed.
  - The C2 tool `claims.py` cross-checks that every factual sentence in `script.te.md` links to a claim that is verified or properly qualified. Otherwise QC fails.
- **Less-known details:** the research step must list at least five "surprising but verified" details that the angles can use.
- **Three angles**, each with:
  - a premise;
  - the emotional driver (curiosity, awe, devotion, mystery);
  - a structure outline;
  - a visual feasibility rating at zero cost;
  - its risks.
- **Hooks:** at least five per recommended angle. Each hook is checked against the claims register, so there are no hooks that promise something the video doesn't deliver.
- **Recommendation:** the best angle, with reasons (audience fit, verified-material depth, visual feasibility, duration fit).

**Mythology and devotional rules** (playbook plus script lint):

- Every such statement is labelled as one of: *scriptural account*, *traditional belief*, *regional variation*, *modern interpretation*.
- Telugu narration uses attribution phrases, for example:
  - "వ్యాస మహాభారతం ప్రకారం…"
  - "సంప్రదాయ విశ్వాసం ప్రకారం…"
  - "కొన్ని ప్రాంతీయ కథనాల్లో…"
  - "ఒక ఆధునిక వ్యాఖ్యానం ప్రకారం…"
- Interpretations (for example "scientific" readings of epics, or exact dating) are never presented as established fact.
- Respectful depiction rules for deities and temples are part of the visual playbook.

### 6.3 Storytelling and retention engine (B4–B5)

- **Structure:**
  1. Hook (0–5 s for Shorts, 0–15 s for long-form).
  2. Context.
  3. Escalating sections, each opening a curiosity loop that is later closed.
  4. A re-hook about every 45–60 s in long-form.
  5. A payoff.
  6. A conclusion.
  7. One engagement question.
- **Telugu narration style guide:**
  - spoken, not bookish Telugu;
  - sentence length suited to voice-over;
  - consistent spelling of names (glossary file reused by the Whisper `--prompt`).
- **Examples and explanations:** each concept gets one concrete example or analogy, checked by the retention playbook.
- **Avoid list, checked by `script_lint.py`:**
  - repeated sentences or ideas (n-gram and near-duplicate check);
  - banned clickbait phrases (Telugu and English list);
  - superlatives without a claim;
  - fake urgency.
- **Length budget:**
  - Telugu narration rate *(estimate ≈ 110–130 words/min; calibrated on the user's voice)*.
  - 5–6 min long-form ≈ 600–750 words, about 45–70 scenes.
  - A 2-min Short ≈ 220–260 words.
  - Custom durations scale the same way.
- **Storyboard (B5):** every sentence is assigned a scene and a visual spec (§7).

### 6.4 Topic Discovery (B0)

- C1 playbook output `topics.json`: **10 ideas**, each with:
  - category;
  - why it could engage viewers;
  - recommended format and duration;
  - three hooks;
  - two or three angles;
  - research difficulty;
  - **visual feasibility at ₹0**;
  - sensitivity risk.
- Inputs it uses:
  - the channel's past projects (`projects/`), to avoid repeats;
  - the festival and season calendar;
  - the user's interests;
  - optionally, YouTube Data API `search.list` as a free competition signal (quota cost, *verify*).
- **Limitation:** there is no free official trend or keyword-volume API. "Why it engages" is reasoned, not measured, and is labelled that way.
- The user picks an idea, and `studio.py new --from-topic N` creates the brief.

## 7. Shared production layer

### 7.1 Visual direction: "realistic cinematic 3D where appropriate"

| Content | Zero-cost visual approach (in this order) |
|---|---|
| Mythology, devotional, history, story scenes | Library reuse → **SDXL / FLUX.1-schnell stills** with character LoRA (C3) → **2.5D parallax** (Depth Anything V2 Small, C2) + Ken Burns → optional short **Wan 2.1 1.3B** hero clips (C3) |
| Human body, science, space | **HyperFrames diagram and fact cards** (labelled, animated; exact and on-topic) + public-domain imagery (e.g. most NASA media *(verify per item)*) + generated stills where useful |
| Nature, animals, geography | Licensed or public-domain stock (Wikimedia Commons with per-file licence, Pexels/Pixabay licences *(verify; note Content ID risk)*) and user footage |
| Temples | User's own footage or photos, official or licensed images, or generated "artistic impression" labelled as such |
| Mode A | The user's footage first; generated material only for titles and maps |

**Rules for visuals:**

- **No unrelated filler.** A scene whose visual can't be resolved stays
  `missing`. QC fails, and the user decides (generate, change the line, or accept
  a neutral card).
- **AI-generated depictions of real places or people are labelled.** YouTube's
  altered or synthetic disclosure is set where its policy requires.

**Per-scene visual spec.** These fields from §4 become:

- generation prompts (C3);
- Ken Burns/parallax `motion` values;
- `transition` names (Phase 1 xfade list);
- grade presets;
- `music` mood and `sfx` cues.

**Assets reused across videos:**

- the asset library (characters, environments, props, sky and crowd plates, tagged);
- fixed intro and outro;
- the series card template;
- recurring narration lines;
- a prompt, seed and model cache (never regenerate an identical asset).

### 7.2 Narration

| Option | Quality | Cost | Where |
|---|---|---|---|
| **User records it** (phone or USB mic, with the provided recording guide) | Best | Free | — |
| **IndicF5**, cloning the user's own voice from a reference clip | Good *(verify on real Telugu)* | Free; MIT | C3 preferred; CPU slow |
| espeak-ng | Robotic | Free | Tests only (existing) |

- Recording is **per scene or paragraph**. Phase 1 `produce.py` already supports per-scene `narration` files and auto-stretches scenes to fit.
- New `narration_prep.py` handles denoising (`afftdn`), trims silence and normalises loudness.

### 7.3 Subtitles with highlighted words

- **The exact script text is the source of truth**, so there are no recognition errors.
- **Timing:**
  1. Per-scene WAVs give scene boundaries exactly.
  2. Within a scene, sentences or words are aligned with Whisper word timestamps (`make_subtitles.transcribe` reused) matched to the known text.
  3. Fallback: a proportional split by character count.
- **Highlights:** `storyboard.emphasis` words get ASS override tags (colour and bold, optionally a karaoke-style pop) in a new `subtitles_plus.py`. Shaping stays `ass` + `shaping=complex` through the existing `lib.studio.subs_filter`.
- **Integration without touching Phase 1:**
  - run `produce.py` with `subtitles.burn=false`;
  - then burn the highlighted `.ass` with the existing `render_final.py --subs`.
  - Cost: one extra encode.
  - (Optional §10 addition: `subtitles.mode: "ass"` avoids the second encode.)
- Shorts style uses the existing `style: shorts` (sits above the platform UI).

### 7.4 Compile and render

- `compile_project.py` turns the storyboard plus resolved assets into `project.json`, in the format documented in `docs/PROJECT_FORMAT.md`.
- `scripts/produce.py` runs **as is**.

### 7.5 Smart editing and QC gate (`qc.py`; pass / warn / fail)

| Check | How |
|---|---|
| Narration vs scene duration | Per-scene audio length vs storyboard duration; overflow and underflow |
| Visual coverage gaps | Every narration sentence has a resolved, relevant visual; no `missing`; the longest static shot is under a limit |
| Pacing | Shot-length distribution vs a per-format target (Shorts faster); re-hook spacing in long-form; dead air (`silencedetect`) |
| Black or frozen frames | `video_report.py` (exists) + `freezedetect` |
| Audio balance | Integrated loudness −14 LUFS / −1 dBTP (exists); VO-to-music margin during speech; clipping |
| Subtitle sync | Cue start vs aligned word time (drift threshold); reading speed (chars/s) for Telugu; line length; overlaps; safe area |
| Content | Unsupported claims used, mythology labels present, repetition, banned phrases (from `claims.py` and `script_lint.py`) |
| Delivery | Duration within target (Shorts ≤ 2 min); format, resolution, codecs (existing report) |

Output: a `qc_report.md` merged into the existing `_report.md`.

### 7.6 Formats and durations

- **YouTube long-form:**
  - default **5–6 min**, 16:9, 1920×1080;
  - custom from about 1 min up to 20+ min (the limit is production effort, not tooling).
- **YouTube Shorts:**
  - **user-selectable up to 2 min**, 9:16, 1080×1920;
  - YouTube currently accepts Shorts up to 3 min *(verify)*;
  - Shorts over 60 s that contain Content-ID-claimed music may be blocked *(verify)*, so use cleared music only.
  - The existing `shorts` preset already renders 1080×1920; only the docs and templates that say "≤ 60 s" need updating (documentation change, §10).
- **Instagram Reels:** the same 9:16 render. API length limits are to be checked *(verify)*.
- **Shorts from long-form:**
  - `shorts.py` picks segments along chapter and sentence boundaries and reframes them (existing `render_final.py --fit blur|cover`);
  - it adds a hook card (HyperFrames) and re-times the subtitles.

## 8. Shared publishing layer

| Output | How |
|---|---|
| YouTube title (Telugu and English variants), description, chapters, keywords, tags, hashtags | C1 playbook → `publish_pack.json`. Chapters come from the existing `video_report.py` |
| Thumbnail concept and image | C1 concept (subject, ≤ 4 words of text, contrast) → existing `make_thumbnail.py` (correct Telugu shaping) with a library or generated background |
| Instagram caption and hashtags | C1 → `publish_pack.json` |
| **Internal SEO score** (0–100) | `seo_score.py` heuristic: title length and keyword placement, description opening lines, chapters present, tag count and character limits, hashtag count, thumbnail text length, matching subtitles uploaded. **Labelled "internal heuristic, not a YouTube metric"** |
| Quality report | QC report + technical report (existing) |
| **Approval** | `approve.py` writes `approval.json` (user, time, SHA-256 of the video, thumbnail, metadata). Upload tools refuse to run without a matching approval |
| Upload | **Default: manual upload** with a generated checklist. **Optional, official APIs only:** YouTube Data API v3 (free quota), and the Instagram Graph API content publishing (free; Professional account) |

**Official API limitations:**

- **YouTube:**
  - Uploads from an unverified API project are **forced private** until Google's compliance audit (*verify current policy*).
  - The default quota is 10,000 units/day (*verify* the `videos.insert` cost).
  - OAuth desktop client; the token is stored outside the repo.
  - The thumbnail API needs a verified channel.
- **Instagram:**
  - Needs a Business or Creator account and a Meta app in development mode with the user's own account.
  - The token expires after about 60 days.
  - There is a publishing rate limit (*verify*).
  - Uploads use the resumable upload method, which needs no public hosting.
- **Network:** this cloud container can't reach youtube.com today. API upload would run from the user's PC, or after an approved network change.

## 9. Reuse of the existing Phase 1 engine (no duplication)

| Need | Existing (reuse as is) | Gap (new) |
|---|---|---|
| Ken Burns, transitions, video scenes with in-points | `images_to_video.py` (image/video/color scenes, `start`, `fit`) | 2.5D parallax pre-render (outputs a clip used as a `video` scene) |
| Narration placement and auto-stretch | `produce.py` per-scene narration, `merge_narration.py` | Recording cleanup |
| A/V sync | `sync_av.py` | — |
| Whisper transcription with word timestamps | `make_subtitles.py` | Script-to-audio alignment, highlight ASS |
| Telugu-safe burn-in | `lib.studio.subs_filter`, `render_final.py --subs` | — |
| Music ducking and SFX | `add_music.py` | Music and SFX cue mapping from the storyboard |
| Joining and cards | `concat_clips.py`, `hf_render.mjs` + 3 templates | New templates: location, fact, diagram, chapter |
| Master and formats | `render_final.py`, `lib.studio.PRESETS` | — |
| Report, chapters, loudness, black/silence | `video_report.py` | QC checks of §7.5 |
| Thumbnail | `make_thumbnail.py` | Concept → parameters |
| Project scaffolding | `new_project.py`, `templates/projects/*` | Mode A/B briefs (new files, not edits) |
| Authorised downloads | `download_media.py` (rights + licence record) | Licence capture for stock images |

## 10. Possible small Phase 1 additions (separate approval, optional)

1. `produce.py`: accept `subtitles.mode: "ass"` (use a given ASS file) to avoid a second encode.
2. Docs and templates: Shorts length guidance "≤ 60 s" → "≤ 2 min (platform max ~3 min)".

Both are backward compatible. The architecture works without either.

## 11. Free tools, where they run, and their limits

| Component | Tool | Licence | CPU / GPU | Limits and notes |
|---|---|---|---|---|
| Research, script, storyboard, SEO text | Claude Pro (interactive) | subscription | — | Pro usage limits; not an API; Telugu needs human review |
| Footage analysis, editing, mastering | FFmpeg 6.1 (installed) | LGPL/GPL | CPU | — |
| Subtitles and alignment | openai-whisper (installed) | MIT | CPU ≈ 1–2× real time (small) | Telugu accuracy on real voices untested |
| Cards and diagrams | HyperFrames (installed) | Apache-2.0 | CPU ≈ 4 s per second of video | — |
| Thumbnails | Pillow + raqm (installed) | HPND | CPU | — |
| Stills | SDXL 1.0 / FLUX.1-schnell | OpenRAIL++-M *(verify)* / Apache-2.0 | GPU (SDXL on CPU *(estimate)* 5–10 min per image) | ❌ FLUX.1-dev is non-commercial |
| Character consistency | SDXL LoRA (own training) + bibles | own | GPU to train | ❌ InstantID/PuLID (insightface models non-commercial); IP-Adapter *(verify)* |
| Parallax depth | Depth Anything V2 **Small** | Apache-2.0 (Base/Large are non-commercial) | CPU OK | Needs torch (CPU) |
| AI video (hero shots) | Wan 2.1 T2V-1.3B / Wan 2.2 TI2V-5B | code Apache-2.0, weights *(verify)* | GPU: about 8 GB (1.3B); 5B: 24 GB official, about 8 GB fp8 | Slow on a T4 *(estimate 10–15 min per 5 s clip)*; LTX-2.x has a revenue-capped licence |
| Telugu TTS | IndicF5 (own voice) | MIT | GPU preferred | ❌ MMS-TTS-tel (CC-BY-NC); ❌ edge-tts (unofficial); IndicParler-TTS licence unclear |
| Music | YouTube Audio Library, CC0/licensed | per track | — | ❌ MusicGen (CC-BY-NC); Content ID risk on some "free" tracks |
| Free GPU | Kaggle | — | T4 ×2 | ≈ 30 h/week (varies), 12 h sessions, phone verification; P100 reportedly retired Sep 2026 |
|  | Colab free | — | varies | Unpublished limits, no guaranteed GPU |
|  | HF ZeroGPU | — | — | About 3.5–5 min/day: unusable |
| Publishing | YouTube Data API, Instagram Graph API | free | — | See §8 |

Compute estimate for 4 long-form (5–6 min) videos and 20 Shorts a month *(estimates)*:

- **Footage:** about 25 min of long-form, about 250 scenes, so about 150 unique stills after reuse.
- **GPU:** about 3–6 h/month on Kaggle (well within quota).
- **CPU:** about 1–2 h per video.

**The real bottleneck is the user's review and recording time.**

## 12. What still requires implementation (phased; each phase needs approval)

| Phase | Deliverable | Installs |
|---|---|---|
| **Z0 Benchmark and licences** | Confirm licences (SDXL, Wan weights, IndicParler, stock sites); a Kaggle benchmark notebook (SDXL, Wan 1.3B, IndicF5 timings); Telugu Whisper test on a real recording | none here |
| **Z1 Contracts** | `studio/schemas/*`, `studio.py` CLI skeleton, playbooks (research, mythology, retention, topics, SEO, Telugu style), `compile_project.py`, tests with mock data | none (stdlib + jsonschema *(if not present)*) |
| **Z2 Mode B core** | brief / claims / script_lint / storyboard tooling; sentence-level subtitles and highlights; QC gate; one 5-min pilot using HyperFrames cards and library images | none |
| **Z3 Mode A core** | ingest, analyse, contact sheets, EDL → storyboard, effects (vidstab, LUT); one pilot on user footage | none (FFmpeg only); OpenCV optional |
| **Z4 Visual generation** | GPU job manifests and notebooks, parallax renderer, character bible and LoRA flow, asset library index | torch-cpu + Depth Anything V2 Small (needs `huggingface.co` network access, approval) |
| **Z5 Shorts and publishing** | `shorts.py`, publish pack, SEO score, approval gate; optional YouTube and Instagram API (credentials and OAuth set up by the user) | google-api-python-client *(optional)* |
| **Z6 Voice** | Recording guide, cleanup chain; IndicF5 notebook | Kaggle only |

## 13. Unresolved technical risks

1. **Telugu Whisper alignment** on real narration is unverified. The exact-script
   approach limits the damage, but word-level highlights depend on it. Fallback:
   sentence-level timing.
2. **Realistic 3D quality at ₹0:**
   - stills plus parallax plus a few clips is achievable;
   - continuous character animation and lip sync is not;
   - character consistency across many images needs a LoRA and careful curation.
3. **Free GPU quotas are dynamic** (Kaggle may change hours or GPUs). Mitigation:
   the user's own GPU, or Colab as a backup, and caching.
4. **Claude Pro usage limits:** research-heavy long-form may need several
   sessions. All C1 outputs are files, so work resumes cleanly.
5. **Research reach from this container:** the network is allow-listed. Web
   search works, but fetching some source sites (and Wikipedia) is unverified.
   Some research may need the user's browser or an approved host.
6. **Licences:** SDXL and Wan weight licences, stock-site terms and music Content
   ID must be confirmed per asset. A licence record is kept per file.
7. **Publishing APIs:**
   - YouTube API uploads are private until the audit;
   - YouTube is unreachable from this container;
   - Meta app and token upkeep;
   - manual upload stays the reliable default.
8. **Ephemeral cloud container:** models, the asset library and renders are not
   kept between sessions. This needs a storage decision: the user's PC, Kaggle
   Datasets, Google Drive (15 GB free), or Git LFS (GitHub free quota is small).
9. **Mythology sensitivity:** tradition labelling reduces risk, but the user's
   final review stays mandatory.
10. **Human time:** review, recording and approvals for 4 videos and 20 Shorts a
    month. Estimate about 3–6 h per long video after the pipeline matures.

## 14. Decisions needed from the user

1. Your computer: OS, NVIDIA GPU and VRAM (the biggest lever).
2. Kaggle account (free, phone-verified): yes or no.
3. Narration: your own recording, IndicF5 with your voice, or a mix.
4. Storage for the asset library and models (§13.8).
5. Accept the visual approach in §7.1, including stills plus parallax instead of full animation.
6. Publishing: manual upload (default), or set up the official APIs later.
7. Order of work: Mode B first (recommended: no footage needed to start), or Mode A first.

## Sources

- **Free GPUs:**
  - [Kaggle 30 h/week guide](https://aicreditmart.com/ai-credits-providers/kaggle-free-gpu-tpu-30-hours-week-access-guide-2026/)
  - [Free cloud GPUs 2026](https://gpuperhour.com/blog/free-cloud-gpus-and-credits)
  - [Colab vs Kaggle](https://aiagentskit.com/blog/google-colab-vs-kaggle-notebooks-free-gpu/)
  - [Colab FAQ](https://research.google.com/colaboratory/faq.html)
  - [ZeroGPU docs](https://huggingface.co/docs/hub/spaces-zerogpu)
  - [ZeroGPU quota thread](https://discuss.huggingface.co/t/what-is-the-free-zerogpu-quota-for-1-space/178610)
- **Video models:**
  - [Wan2.2-TI2V-5B](https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B)
  - [Wan GPU guide](https://dev.to/jovan_chan_9500711396d4e6/wan-21-22-and-27-for-local-ai-video-generation-which-gpu-can-actually-run-it-2026-guide-12ka)
  - [Run Wan locally](https://computingforgeeks.com/run-wan-video-generation-locally/)
  - [LTX-Video](https://huggingface.co/Lightricks/LTX-Video)
  - [LTX free generation](https://ltx.io/blog/free-ai-video-generation)
  - [LTX-2 overview](https://invideo.io/blog/ltx-ai-video-generator/)
- **Image licences:**
  - [FLUX.1-dev licence](https://huggingface.co/black-forest-labs/FLUX.1-dev/blob/main/LICENSE.md)
  - [FLUX licence guide](https://www.promptzone.com/zuzanna_choi/flux-ai-license-key-insights-2g8d.md)
- **Telugu TTS:**
  - [MMS-TTS-tel (CC-BY-NC)](https://huggingface.co/facebook/mms-tts-tel/tree/627444c24c5d599a3698b1aa4a259a2417168d9a)
  - [IndicF5](https://huggingface.co/ai4bharat/IndicF5)
  - [IndicF5 on AIKosh](https://aikosh.indiaai.gov.in/home/models/details/aibharat_indicf5.html)
  - [IndicParler-TTS requirements](https://www.spheron.network/tools/gpu-recommender/ai4bharat/indic-parler-tts/)
- **YouTube Data API:**
  - [videos.insert](https://developers.google.com/youtube/v3/docs/videos/insert)
  - [quota costs](https://developers.google.com/youtube/v3/determine_quota_cost)
  - [quota and compliance audits](https://developers.google.com/youtube/v3/guides/quota_and_compliance_audits)
- **Instagram:**
  - [content publishing](https://developers.facebook.com/docs/instagram-platform/content-publishing/)
  - [publishing limit](https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-user/content_publishing_limit)
  - [resumable uploads](https://developers.facebook.com/documentation/instagram-platform/content-publishing/resumable-uploads)
