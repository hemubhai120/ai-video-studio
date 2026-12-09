# Phase 2 — AI generation & publishing: architecture proposal

**Status: PROPOSAL, awaiting approval. Nothing here is installed or integrated.**
Researched 2026-12-09. Prices change often and several sources disagreed; every
figure marked *(verify)* must be re-checked on the provider's own pricing page
before we spend money. All costs are API list prices in USD unless noted.

## 1. Design principles

1. **The Phase 1 engine is not modified.** Phase 2 *generates inputs* for it
   (scene images, clips, narration audio, captions, a `project.json`) and
   *consumes its outputs* (final MP4, thumbnail, SRT, report) for publishing.
   The contract between the two is the existing `project.json` format
   (`docs/PROJECT_FORMAT.md`).
2. **Provider-agnostic.** Every capability is an interface with swappable
   adapters (e.g. Claude ↔ Gemini for text, Gemini ↔ FLUX for images), chosen in
   a config file, so switching providers never touches pipeline code.
3. **No surprise spending.** Every paid call goes through one budget guard: cost
   estimate first, per-project and monthly caps, `--dry-run` by default for new
   stages, and an append-only cost ledger. Identical requests are cached and never
   paid for twice.
4. **Human approval gates** at the expensive/irreversible points: script →
   images → (video) → publish. Uploads default to **private/unlisted**.
5. **Secrets never in the repo.** API keys are stored as environment network
   secrets (injected by the proxy) or a local gitignored `.env`; OAuth refresh
   tokens in `~/.config/ai-video-studio/` (outside the repo).
6. **Rights & safety.** Only consenting voices are cloned; generated media is
   labelled as AI-generated where platforms require it (YouTube "altered or
   synthetic content" disclosure, Meta "AI info" label).

## 2. Architecture

```
            ┌──────────────────────── Phase 2 (new) ────────────────────────┐
 idea ──►  │ 1 story/script ─► storyboard.json ─► 4 character bible          │
           │        │                │                  │                    │
           │        │                ├─► 2 images ◄─────┘ (reference imgs)   │
           │        │                ├─► 3 video clips (image→video, hero)   │
           │        └────────────────┴─► 5 Telugu voice (per scene)          │
           │                         ▼                                       │
           │              project.json  (existing format)                    │
           └─────────────────────────┬───────────────────────────────────────┘
                                     ▼
           ┌──────── Phase 1 engine (unchanged): scripts/produce.py ─────────┐
           │ Ken Burns · transitions · narration · subtitles · music · master│
           └─────────────────────────┬───────────────────────────────────────┘
                                     ▼
           ┌─────────────── Phase 2 (new): distribution ─────────────────────┐
           │ 6 SEO metadata ─► YouTube upload (16:9 + Shorts)                │
           │                └► 7 Instagram Reels (9:16)                      │
           └─────────────────────────────────────────────────────────────────┘
```

### Proposed layout (all new files; nothing existing is renamed)

```
studio_ai/                      Python package (keeps scripts/ untouched)
  core/
    interfaces.py               TextGen, ImageGen, VideoGen, TTS, Publisher protocols
    registry.py                 provider lookup from config
    budget.py                   estimate → check caps → ledger (output/<slug>/costs.jsonl)
    cache.py                    content-hash cache of every paid response
    secrets.py                  reads env vars only; never logs values
  providers/
    text_claude.py  text_gemini.py
    image_gemini.py image_fal_flux.py
    video_veo.py    video_fal.py (Kling / Wan)
    tts_sarvam.py   tts_google.py  tts_indicf5.py (local, optional)
    youtube.py      instagram.py
    mock_*.py                   free offline fakes for tests and dry runs
  stages/
    story.py        idea → story → scene script (Telugu + English gloss)
    storyboard.py   script → storyboard.json (scene, narration text, image prompt, shot type)
    characters.py   character bible + reference sheets
    images.py       storyboard → scene images (+ contact sheet for approval)
    clips.py        selected scenes → short AI video clips
    voice.py        narration text → per-scene WAV
    assemble.py     everything → projects/<slug>/project.json (existing format)
    seo.py          title / description / tags / chapters / hashtags (te + en)
    publish.py      YouTube + Instagram, private-first
config/
  providers.example.yaml        which adapter per capability, models, caps (no secrets)
characters/<id>/                character.json + reference images (committed)
scripts/ai.py                   CLI: ai.py story|storyboard|images|clips|voice|assemble|seo|publish|run
```

New CLI flow for one episode (each step stops for review unless `--yes`):

```bash
python3 scripts/ai.py story   --slug ep01 --idea "Karna's birth" --type mahabharata-episode
python3 scripts/ai.py images  --slug ep01            # contact sheet → approve
python3 scripts/ai.py voice   --slug ep01
python3 scripts/ai.py assemble --slug ep01           # writes projects/ep01/project.json
python3 scripts/produce.py projects/ep01/project.json  # Phase 1, unchanged
python3 scripts/ai.py seo     --slug ep01
python3 scripts/ai.py publish --slug ep01 --youtube --privacy private
```

## 3. Capabilities, providers, costs

### 3.1 AI story and script generation

| Option | Price | Notes |
|---|---|---|
| **Claude Opus 5.5** (`claude-opus-5-5`) — recommended default | $4 / $20 per 1M input/output tokens | Strong long-form storytelling, structured JSON output (scene list) via structured outputs; adaptive thinking; prompt caching for the fixed style guide |
| Claude Sonnet 5.5 (`claude-sonnet-5-5`) | $2 / $10 | Cheaper option if you choose it |
| Claude Haiku 5.5 (`claude-haiku-5-5`) | $0.10 / $0.50 | For SEO tags, captions, small rewrites, if you choose it |
| Gemini (free tier) | free, rate-limited *(verify)* | Free tier data may be used to improve Google products — not recommended for unpublished scripts |

- Per 10-minute episode (≈10k tokens in, ≈10k out incl. Telugu script, English
  gloss, storyboard, image prompts): **≈ $0.25** on Opus 5.5; a Short ≈ $0.05.
- Limitation: Telugu prose quality should be reviewed by a native speaker before
  voicing; Mahabharata content should follow a chosen source version (e.g.
  Vyasa / Kavitrayam Telugu Mahabharatam) — the style guide will pin it.
- Needs: Anthropic API key (Console), host `api.anthropic.com`.

### 3.2 AI image generation

| Option | Price per image | Notes |
|---|---|---|
| **Gemini 2.5 Flash Image ("Nano Banana")** | ≈ $0.039 (batch ≈ $0.02) | Multi-image reference input → good character consistency and edits. Newer Nano Banana 2.x tiers cost $0.034–0.15 by resolution *(verify)* |
| Imagen 4 (Fast / Standard / Ultra) | ≈ $0.02 / $0.04 / $0.06 *(verify)* | Cheapest text-to-image; weaker at reference consistency |
| **FLUX.1 Kontext Pro (via fal.ai)** | ≈ $0.04 | Best-in-class reference-based editing; same API host also serves video |
| Local SDXL / FLUX | free | Needs a GPU — **not available in this cloud container** (CPU only) |

- Per episode (12 scenes × ~2.5 attempts ≈ 30 images): **≈ $1.20**; Short ≈ $0.35.
- Limitations: religious iconography must be prompted carefully (deity
  depictions); providers' safety filters may refuse battle gore; generated text
  inside images is unreliable — keep titles in our HyperFrames/thumbnail layer.

### 3.3 AI video generation (image → video)

| Option | Price per second | Notes |
|---|---|---|
| **Veo 3.1 Fast / Lite** (Gemini API) | ≈ $0.10 / $0.05 *(verify)* | High quality, 4–8 s clips, image-to-video, optional native audio |
| **Kling 2.5 Turbo Pro** (fal.ai) | ≈ $0.07 | Strong motion and character fidelity from a start frame |
| **Wan 2.5** (fal.ai; open weights) | ≈ $0.05 (480p) – $0.15 (1080p) | Cheapest; open model could later run locally on a GPU |

- Plan to use AI video **selectively** ("hero shots") and keep Ken Burns for the
  rest. 60 s of AI video per episode with 1.5× retries ≈ **$4.50–9**; a Short with
  15 s ≈ **$1–2.25**.
- Limitations: 5–10 s clip length, character drift between clips, slow
  generation (minutes), refusals on violence; 1080p costs 2–3× 480p/720p.
  Always generate from the approved still (keeps characters consistent).

### 3.4 Consistent character references

No single "consistency API" — it is a workflow:

1. **Character bible** (`characters/<id>/character.json`): canonical description
   (e.g. Krishna: blue-dark skin, peacock feather, yellow pītāmbara, flute),
   negative traits, palette, age per arc, voice id.
2. **Reference sheet**: generate 4–6 approved images (front, profile, full body,
   expression) once per character, then pass them as **reference images** to every
   scene request (Gemini Flash Image multi-image input or FLUX Kontext).
3. **Optional LoRA** for recurring heroes (FLUX LoRA training on fal ≈ $2–5 per
   character *(verify)*) — only if reference conditioning drifts too much.
4. **Video from approved stills** (image-to-video) so clips inherit the look.
5. Automatic check: a vision model compares each new image with the reference
   sheet and flags drift on the contact sheet (cheap, Haiku/Sonnet-class call).

Cost: one-off ≈ $1 per character (sheet) + LoRA if needed; per-scene cost is the
normal image price.

### 3.5 Natural Telugu voice generation

| Option | Price | Notes |
|---|---|---|
| **Sarvam AI Bulbul v3** — recommended | ₹30 per 10,000 characters (≈ $0.035) — described as beta pricing; v2 ₹15 *(verify)* | Indian provider, Telugu `te-IN`, multiple speakers, built for Indic prosody |
| Google Cloud TTS Chirp 3: HD | $30 per 1M characters | Telugu availability for Chirp 3 HD **not confirmed** *(verify)*; older Telugu WaveNet/Standard voices exist |
| ElevenLabs | subscription / per-character | Telugu support and quality **not confirmed** *(verify)* |
| **AI4Bharat IndicF5** (open source, MIT) | free | Telugu, zero-shot voice cloning from a reference clip; practical only on a GPU (CPU possible but slow). Clone only your own / consenting voices |

- A 10-minute Telugu narration ≈ 8–10k characters → **≈ ₹25–30 (≈ $0.35)** on
  Sarvam; Short ≈ ₹4.
- Pipeline fit: one WAV per scene → existing per-scene `narration` auto-fit; the
  exact script text gives perfect subtitles (`subtitles.mode: "captions"` or SRT
  via forced alignment), avoiding Whisper's Telugu errors.
- Limitation: pronunciation of Sanskrit names may need a pronunciation lexicon /
  phonetic respelling; a listening review step is included.

### 3.6 YouTube SEO and publishing

- **API**: YouTube Data API v3 — **free**. Default quota 10,000 units/day;
  `videos.insert` is documented at 100 units (older calculator pages say 1,600
  *(verify on the project's Quotas page)*) → enough for several uploads/day.
- **Critical limitation**: uploads from an *unverified* API project (created after
  28 Jul 2020) are **forced private** until the project passes Google's API
  compliance audit. Plan: upload private → you publish in YouTube Studio, and
  apply for the audit in parallel.
- Auth: Google Cloud project + OAuth "desktop app" client; one-time consent on your
  computer; refresh token stored outside the repo.
- Also: `thumbnails.set` (channel must be phone-verified), `captions.insert`
  (upload our `.srt`), playlists, scheduled publish time, "altered/synthetic
  content" disclosure flag.
- **SEO** (`stages/seo.py`): LLM generates Telugu + English title variants (≤ 100
  chars), description with chapters (already produced by `video_report.py`),
  tags, hashtags, from the script — cost < $0.02/video. No official keyword-volume
  API exists (Google Trends has no public API); we can add YouTube search-suggest
  scraping later only if ToS-compliant.

### 3.7 Instagram Reels publishing

- **API**: Instagram Graph API (Content Publishing) — **free**.
- Requirements: Instagram **Professional** account (Business/Creator), a Meta
  developer app, permission `instagram_business_content_publish` (Instagram Login)
  or `instagram_content_publish` (Facebook Login); own account works with app
  roles in development mode, App Review only needed for other users.
- Limits: 100 API-published posts per rolling 24 h (older docs: 50) *(verify via
  `content_publishing_limit`)*; long-lived tokens expire after ~60 days → refresh job.
- Media: `media_type=REELS` with a publicly reachable `video_url`, **or** Meta's
  resumable upload protocol (preferred: no public hosting needed).
- Fit: Phase 1 already renders 1080×1920 H.264/AAC; `publish.py` reuses the
  Shorts render, caption from `seo.py`, cover from `make_thumbnail.py`.

## 4. Cost scenarios (per month)

Assumes 8 long episodes (~10 min) + 20 Shorts per month.

| Item | Budget mode (no AI video) | Standard (hero AI video) |
|---|---|---|
| Scripts (Opus 5.5) | 8×$0.25 + 20×$0.05 = **$3** | $3 |
| Images | 8×$1.20 + 20×$0.35 = **$17** | $17 |
| Telugu voice (Sarvam) | 8×$0.35 + 20×$0.05 = **$4** | $4 |
| AI video | — | 8×$6 + 20×$1.50 = **$78** |
| SEO metadata | < $1 | < $1 |
| YouTube / Instagram APIs | free | free |
| **Total** | **≈ $25 / month** | **≈ $105 / month** |

Plus one-off: character sheets ≈ $1 each, optional LoRA ≈ $2–5 each. Ranges are
±50 % until verified with real runs; the budget guard records actual spend.

## 5. Environment & credentials needed (per provider, only when approved)

| Provider | Credential | Host(s) to allow in the `ai-video-studio` environment |
|---|---|---|
| Anthropic | API key | `api.anthropic.com` |
| Google AI (Gemini, Imagen, Veo) | API key (AI Studio) | `generativelanguage.googleapis.com` |
| fal.ai (FLUX, Kling, Wan) | API key | `fal.run`, `queue.fal.run`, `rest.alpha.fal.ai` *(verify)* , media CDN host |
| Sarvam AI | API subscription key | `api.sarvam.ai` |
| YouTube | OAuth client + refresh token | `oauth2.googleapis.com`, `www.googleapis.com`, `youtube.googleapis.com` |
| Instagram | long-lived access token | `graph.facebook.com`, `rupload.facebook.com` *(verify)* |

Keys are entered by you in the secure credential form (proxy-injected), never pasted
in chat or committed.

## 6. Implementation plan (one PR per step, each needs your go-ahead)

| Step | Scope | Paid calls? |
|---|---|---|
| **2.0 Foundation** | `studio_ai/core` (interfaces, registry, budget guard + ledger, cache, secrets), mock providers, `scripts/ai.py` skeleton, tests, docs | No — mocks only |
| **2.1 Story & script** | Claude adapter, Telugu style guide, storyboard schema, `assemble` → `project.json`; end-to-end with mock images/voice through the existing `produce.py` | Yes, ≈ $0.25/episode |
| **2.2 Characters & images** | character bible, reference sheets, Gemini Flash Image adapter (FLUX Kontext second), contact-sheet approval | Yes, ≈ $1.20/episode |
| **2.3 Telugu voice** | Sarvam adapter, per-scene WAVs, pronunciation lexicon, exact-text subtitles | Yes, ≈ ₹30/episode |
| **2.4 SEO + YouTube** | metadata generation, OAuth setup guide, private upload, captions, thumbnail, AI-disclosure flag | API free |
| **2.5 Instagram Reels** | Meta app setup guide, resumable upload, caption/hashtags, token refresh | API free |
| **2.6 AI video** | image-to-video adapter (Veo or Kling), hero-shot selection, clip QA | Yes, ≈ $5–9/episode |

Every step adds checks to `scripts/test_studio.sh` that use mocks (free) and an
opt-in `--live` smoke test that spends at most a few cents.

## 7. Decisions needed from you

1. **Approve the architecture** (separate `studio_ai/` package, `project.json` as
   the contract, Phase 1 untouched).
2. **Monthly budget cap** (e.g. $25 budget mode or $100 standard) and per-video cap.
3. **Providers to start with** (recommended: Claude Opus 5.5 for scripts, Gemini
   Flash Image for images, Sarvam Bulbul for Telugu voice; video provider decided
   at step 2.6).
4. **Accounts you will create**: Anthropic Console, Google AI Studio, Sarvam,
   Google Cloud project (YouTube OAuth), Meta developer app + Instagram
   Professional account.
5. **Order of steps** (proposed 2.0 → 2.1 → 2.2 → 2.3 → 2.4 → 2.5 → 2.6).

## Sources

- Claude pricing: Anthropic model table (cached 2026-11-03) in the Claude API skill; https://platform.claude.com/docs/en/about-claude/pricing
- Gemini / Imagen / Veo: https://ai.google.dev/gemini-api/docs/pricing · https://cloud.google.com/vertex-ai/generative-ai/pricing · https://www.finout.io/blog/gemini-pricing-in-2026
- Gemini 2.5 Flash Image: https://developers.googleblog.com/en/introducing-gemini-2-5-flash-image/ · https://www.activepieces.com/blog/nano-banana-api-pricing-cost-per-image-in-2026.md
- fal.ai (FLUX Kontext, Kling, Wan): https://fal.ai/pricing · https://modelslab.com/fal-ai-pricing · https://aireiter.com/blog/fal-ai-review-2026
- Sarvam Bulbul: https://sarvam.ai/api-pricing · https://docs.sarvam.ai/api-reference-docs/getting-started/pricing · https://www.sarvam.ai/apis/text-to-speech.md · https://invideo.io/blog/sarvam-bulbul-indian-tts/
- Google Cloud TTS: https://cloud.google.com/text-to-speech/pricing
- AI4Bharat IndicF5 / IndicParler-TTS: https://huggingface.co/ai4bharat/IndicF5 · https://aikosh.indiaai.gov.in/home/models/details/aibharat_indicf5.html · https://www.spheron.network/tools/gpu-recommender/ai4bharat/indic-parler-tts/
- YouTube Data API: https://developers.google.com/youtube/v3/docs/videos/insert · https://developers.google.com/youtube/v3/determine_quota_cost · https://developers.google.com/youtube/v3/guides/quota_and_compliance_audits
- Instagram Content Publishing: https://developers.facebook.com/docs/instagram-platform/content-publishing/ · https://developers.facebook.com/docs/instagram-platform/instagram-graph-api/reference/ig-user/content_publishing_limit · https://developers.facebook.com/documentation/instagram-platform/content-publishing/resumable-uploads
