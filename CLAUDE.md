# CLAUDE.md — AI Video Studio

Permanent instructions for producing videos in this repository. **Read this first
whenever the user asks for a video.** Reuse the existing scripts; do not write new
ones unless a capability is genuinely missing (then add it to `scripts/`, document
it here, and add a check to `scripts/test_studio.sh`).

## 0. Before any video request

1. `./setup.sh --check` — confirm tools are installed (a fresh cloud container may
   need `./setup.sh`, ~5 min; it is idempotent).
2. Look at `projects/` (existing videos), `templates/projects/` (genre presets) and
   `assets/` (shared media). Inspect files before overwriting; never overwrite a
   user's project.json, media or renders without asking.
3. Pick the workflow (section 3), create/edit a project, run `scripts/produce.py`.
4. **Verify the result**: `ffprobe`, the generated `_report.md`, and look at frames
   (`ffmpeg -ss T -i out.mp4 -frames:v 1 frame.png`, then view the PNG). Check
   Telugu text renders with correct conjuncts. Report honestly what was checked.

## 1. Rules

- **No paid APIs** without the user's explicit permission. Everything here runs
  locally and free: FFmpeg, Whisper (CPU), HyperFrames (headless Chrome), Pillow.
  HyperFrames' optional cloud/AI features (`share`, `publish`, Gemini, HeyGen) are
  not used.
- **Never expose or commit API keys/credentials.** `.env`, `*.key` are gitignored.
- **yt-dlp only for media the user is authorised to use** (own uploads, CC/public
  domain, licensed). `scripts/download_media.py` requires `--i-have-rights` and
  records source + licence in `<file>.source.json`. Do not download copyrighted
  films/music/TV to reuse.
- Don't claim something worked without running and checking it.
- Renders go to `output/` (gitignored). Commit project.json files and scripts,
  not renders or large media (suggest Git LFS for big media if the user wants it in git).

## 2. Tools (all verified by `bash scripts/test_studio.sh`)

| Tool | How it is used |
|---|---|
| FFmpeg 6.1 / FFprobe | all cutting, Ken Burns (`zoompan`), transitions (`xfade`, `acrossfade`), mixing, ducking (`sidechaincompress`), loudness (`loudnorm`, -14 LUFS), subtitle burn (`ass` filter, complex shaping) |
| Whisper (openai-whisper, CPU) | `scripts/make_subtitles.py`. Models cached in `~/.cache/whisper` (tiny, base, small). Use **small** (or medium) for Telugu/Hindi |
| yt-dlp | `scripts/download_media.py` (authorised media only) |
| HyperFrames 0.10 (`node_modules/.bin/hyperframes`) | HTML/CSS/GSAP → MP4 for title cards, shloka cards, end screens: `scripts/hf_render.mjs` |
| Headless Chrome | used by HyperFrames; `hf_render.mjs` prefers `chrome-headless-shell` (deterministic beginFrame capture) |
| Pillow + libraqm | thumbnails with correct Telugu shaping: `scripts/make_thumbnail.py` |
| espeak-ng | robotic offline TTS **for tests only** (Whisper can't read its Telugu voice) |
| Fonts | `assets/fonts/` Noto Sans/Serif Telugu, Devanagari, Latin (OFL) |

## 3. Workflows

### A. Full video from a project (preferred)
```bash
python3 scripts/new_project.py <slug> --type <type> --title "<title>"
#   types: telugu-story | mahabharata-episode | devotional | youtube-short | cinematic-story
# put media into projects/<slug>/{images,audio,music,videos}, edit project.json
python3 scripts/produce.py projects/<slug>/project.json          # full quality
python3 scripts/produce.py projects/<slug>/project.json --draft  # quick preview
```
Outputs in `output/<slug>/`: `<slug>.mp4` (final), `<slug>_thumbnail.jpg`,
`<slug>.<lang>.srt/.vtt/.ass`, `<slug>_report.md/.json` (tech + scene plan +
YouTube title/description/chapters/tags), `summary.json`, `work/` (intermediates).
Field reference: `docs/PROJECT_FORMAT.md`. Genre guidance: `docs/WORKFLOWS.md`.

Pipeline order inside produce.py: scenes → narration → HyperFrames intro/outro
→ subtitles (on the voice-only mix) → music + SFX → final master → thumbnail → report.

### B. Individual steps (each script has `--help` with examples)
```bash
# 1. images/clips -> video with Ken Burns + transitions
python3 scripts/images_to_video.py img1.png img2.png --duration 4 --transition fade --format youtube -o out.mp4
python3 scripts/images_to_video.py --scenes projects/x/project.json -o visual.mp4
# 2. narration
python3 scripts/merge_narration.py visual.mp4 voice.wav --fit extend-video -o narrated.mp4
# 3. subtitles (Whisper) — Telugu
python3 scripts/make_subtitles.py voice.wav --language te --model small --prompt "అర్జునుడు, కృష్ణుడు"
python3 scripts/make_subtitles.py narrated.mp4 --language te --burn subbed.mp4
# 4. A/V sync
python3 scripts/sync_av.py detect  --video take.mp4 --audio clean_voice.wav
python3 scripts/sync_av.py replace --video take.mp4 --audio clean_voice.wav -o synced.mp4
python3 scripts/sync_av.py fit --video scene.mp4 --audio line.wav --to audio -o fit.mp4
# 5. music + sfx (auto-ducked under voice)
python3 scripts/add_music.py narrated.mp4 --music m.mp3 --music-volume 0.15 --sfx bell.wav@3.5:0.8 -o mixed.mp4
# 6. join clips with transitions
python3 scripts/concat_clips.py intro.mp4 body.mp4 outro.mp4 --transition fadeblack -o joined.mp4
# 7. final 1080p master (+ burn subs, logo)
python3 scripts/render_final.py mixed.mp4 --format youtube --subs subs.te.ass -o final.mp4
python3 scripts/render_final.py mixed.mp4 --format shorts --fit blur -o short.mp4   # 16:9 -> 9:16
# 8. report + thumbnail
python3 scripts/video_report.py final.mp4 --project projects/x/project.json --subs subs.srt
python3 scripts/make_thumbnail.py --image img.png --title "కురుక్షేత్రం" --subtitle "Episode 12" -o thumb.jpg
# HyperFrames cards
node scripts/hf_render.mjs --list
node scripts/hf_render.mjs title-card --format shorts --duration 5 --set title="..." --set background=assets/images/x.png -o card.mp4
node scripts/hf_render.mjs shloka-card --snapshot 3,8      # PNG frames to inspect before rendering
# downloads (authorised only)
python3 scripts/download_media.py URL --i-have-rights --license "CC-BY 4.0"
```

### C. HyperFrames templates (`templates/hyperframes/<name>/index.html`)
- `title-card` — kicker, title (serif Telugu), accent rule, subtitle, background push-in.
- `shloka-card` — ॐ symbol, verse lines (separate with `|`) revealed one by one, meaning.
- `end-screen` — thanks, channel, subscribe pill, next-episode teaser.
- Mode B explanatory animations (2D, synced to narration via `t0`/`speech`/`cues`):
  `kinetic` (hook|tip|molecule|nobel|pepper|follow), `science-sensor` (heat|chilli|sweat),
  `science-milk` (water|milk), `char3d` (3D full-body character in a kitchen, Three.js, procedural: eat|drink(water|milk)|sweat, X-ray brain + nerve signal), `map-route` (origin|route), `map-india` (state|city; layers from
  `python3 -m studio.production.maps world|india OUT`). In a storyboard: `visual.source: "animation"`,
  `template`, `vars`, `cues: {name: keyword in the narration}` (compile computes the times);
  `"footage"` = licensed clip with `<clip>.source.json`; `"missing"` + `need` blocks the build
  (never substitute a still for an action scene).

Template rules: placeholders `__W__ __H__ __DURATION__ __RESOLUTION__` are filled
by `hf_render.mjs`; everything else is a HyperFrames variable
(`data-composition-variables` + `window.__hyperframes.getVariables()`). GSAP and
fonts are vendored into each build (`output/.hf/`) — the jsdelivr CDN is blocked
here and renders must be deterministic. Only animate transforms/opacity/filter
(lint rejects letterSpacing etc.). No `Math.random()`/`Date.now()`. After editing a
template run `node scripts/hf_render.mjs <name>` then
`node_modules/.bin/hyperframes lint output/.hf/<name>-youtube` and `--snapshot`.

## 4. Formats and quality targets

| | YouTube | Shorts |
|---|---|---|
| Size | 1920×1080 16:9 | 1080×1920 9:16 (≤ 60 s) |
| Video | H.264 High, CRF 18, 30 fps, yuv420p, faststart | same |
| Audio | AAC 192k 48 kHz stereo, -14 LUFS, -1 dBTP | same |
| Subtitles | upload `.srt` as CC (or burn) | burn (`style: shorts`, sits above the UI) |
| Thumbnail | 1280×720 JPG < 2 MB | 1080×1920 cover |

## 5. Telugu / Indic text — known pitfalls (already handled)

- Burn subtitles with the **`ass` filter + `shaping=complex`** (`lib.studio.subs_filter`).
  The `subtitles` filter uses simple shaping and breaks conjuncts (ధర్మాన్ని → ధర్‌మాన్‌ని).
- Noto Sans Telugu has no Latin glyphs: thumbnails use per-script font runs;
  HTML templates list a Latin font in the CSS fallback chain.
- Whisper Telugu: use `small`+ and pass names via `--prompt`/`subtitles.prompt`.
  When the exact script text is known, prefer `subtitles.mode: "captions"`
  (scene captions) or an `.srt` — exact text, no recognition errors.
- Review Whisper Telugu output before publishing; fix the `.srt` and re-run with
  `subtitles.mode: "srt"`.

## 6. Environment notes (Claude Code cloud)

- Network is allow-listed. Package registries work; the cloud environment
  `ai-video-studio` also allows `openaipublic.azureedge.net` (Whisper model
  downloads). YouTube, jsdelivr, Hugging Face are **not** reachable, so yt-dlp can
  only download from allowed hosts here (it works normally on a home machine).
- CPU only (no GPU): Whisper small ≈ 1–2× real-time; HyperFrames ≈ 4 s per second of 1080p.
- `scripts/test_studio.sh` (≈1.5 min) re-verifies every tool and renders the 10 s
  sample (`projects/sample-10s`). Run it after setup or tool changes.

## 7. Repository map

```
assets/{images,audio,videos,music,sfx,fonts}  shared media (fonts committed; test media generated)
scenes/        reusable scene lists / storyboards (JSON with a "scenes" key) usable with images_to_video.py --scenes
projects/<slug>/project.json + media          one folder per video
templates/projects/*.json                      genre presets for new_project.py
templates/hyperframes/<name>/index.html        HTML video templates
scripts/lib/studio.py                          shared presets, encoder settings, ffprobe helpers
scripts/*.py, scripts/hf_render.mjs            the tools above
subtitles/     standalone subtitle outputs (make_subtitles.py default)
output/        renders (gitignored)
docs/          PROJECT_FORMAT.md, WORKFLOWS.md, TOOLS_STATUS.md, samples/
```

## 8. Phase 2 — Mode B prototype (facts & storytelling), zero additional cost

Read `docs/PHASE2_ARCHITECTURE.md` (design), `docs/MODE_B.md` (how to run),
`docs/STORAGE.md` (data root) and `docs/Z0_BENCHMARKS.md` (measured limits).

- **Budget: ₹0.** No paid APIs/services/subscriptions/credits. Research, scripts,
  storyboards and metadata are written by Claude interactively in this session,
  following `studio/playbooks/*.md` — never via an API key.
- Large files (projects, media, models, renders) live in the **data root**
  (`HKSTORIES_DATA`, `studio.local.json`, default gitignored `data/`) — never commit them.
- Pipeline: `python3 -m studio check|images|voice|build|render|qc|pack <storyboard.json>`.
  `render` runs Phase 1 `scripts/produce.py` unchanged.
- Every narrated factual sentence must link to a claim in `claims.json`; mythology,
  beliefs, interpretations and hypotheses must carry attribution phrases (`studio check`).
- Only commercial-safe models (see `studio/production/images.py` MODELS, Depth Anything
  V2 **Small** only). Placeholder espeak voice must never be published (QC blocks it).
- Tests: `python3 -m pytest -q tests/test_studio_mode_b.py`.
- Hugging Face downloads here use `HF_HUB_DISABLE_XET=1` (set by `studio.config`) and,
  in the cloud, `HF_TOKEN=proxy-injected` (the real token is injected by the proxy).

## 9. Hardware profiles, job runtime, map data

- `config/profiles/*.json` — selected by env `HKSTORIES_PROFILE` or `"profile"` in
  `studio.local.json`. With none selected, Phase 1 behaves exactly as before. The
  profile is read in ONE place per language: `scripts/lib/studio.hardware_profile()`
  (FFmpeg thread flags in `run()`, Whisper cap) and `hardwareProfile()` in
  `scripts/hf_render.mjs` (Chrome workers). `hp-15s-du3563tu` = the user's Windows
  laptop (i3, 8 GB, no NVIDIA): provisional until `python -m studio validate` (env checks, tests, bench, self-test, sample render -> one report) is run there.
  See `docs/LAPTOP_WINDOWS.md`; installer `setup_windows.ps1` (fail-fast; not yet run successfully on Windows).
  Windows Pillow has no FriBiDi: `python -m studio windeps install-fribidi` (verified conda-forge DLL, venv only)
  and `windeps telugu-test` (real raqm-vs-basic render) before claiming Telugu thumbnails work there.
- `studio/runtime.py`: one job at a time (lock in the data root), memory monitor
  (stop a step below the profile's threshold), resumable steps in `<project>/jobs.json`
  (`studio all|resume|status`), `studio produce` for Phase 1 projects, `studio clean`
  (dry run unless `--yes`; only `work/` in the data root/output and stale `studio_*` temp dirs).
- Map data: `python -m studio geo fetch|verify` — Natural Earth v5.1.2 (public domain),
  checksums in `config/natural_earth.json`, files in `<data root>/library/geo/natural-earth`.
  Use the India point-of-view file (`ne_10m_admin_0_countries_ind`) for India and neighbours.
- Three.js (MIT) is an npm devDependency, for the 3D documentary style's HyperFrames templates.
- **One video at a time** (`docs/JOBS.md`, `studio/jobs.py`): `studio job new|run|resume|status`,
  `deliver --to <folder>` (SHA-256 verified copy), `confirm`, `clean --job|--work|--reports|--hf-history|--legacy`
  (dry run unless `--yes`), `keep`, `storage`. Jobs live in `<data root>/jobs/active/<id>/`; the final video is
  deleted only after a verified delivery + confirmation; legacy projects/renders are never deleted.
- `studio validate [--only env,unit,bench,selftest,sample]` / `validate status`: RAM check before each step,
  stops at the first problem, verdict PASSED only if all five steps are done. Tests run isolated from the
  machine (tests/conftest.py: HKSTORIES_PROFILE=none + temp data root).
- Tests: `python3 -m pytest -q tests` (also run by `scripts/test_studio.sh`).
- **M1 browser studio** (`docs/M1_UI.md`, `studio/ui/`): `python -m studio ui` → http://127.0.0.1:8765 only
  (FastAPI + Uvicorn; Host/Origin/X-HKstories guards). Copies a project into the one job (without its old
  `audio/`), per-scene record/upload → `voice.clean_scene`, Produce = `studio job resume --from build`,
  preview, publish texts, approval (refused for previews/QC fail), MP4/zip download, verified deliver.
  Never uploads or publishes. Narration provenance (`studio/production/provenance.py`, `audio/takes.json`):
  per line missing/recorded/uploaded/verified/TEST/placeholder; publishable ONLY when every line is verified by
  the speaker + own-voice confirmation (digest of the files). Test/placeholder audio is never publishable;
  compile (watermark), QC, pack (PREVIEW — NOT FOR UPLOAD) and approval all check it. The studio cannot identify voices.
  One full voiceover (`studio/production/fullvoice.py`, UI mode, `studio voice <sb> script|full|full-accept`):
  whole script to copy, one file (own voice or AI tool, e.g. ElevenLabs used by the user — no API), local Whisper
  (RAM-monitored subprocess) + letter alignment -> coverage per line, cuts at pauses, submit -> takes of kind "full".
  AI-voice takes get their own declaration + AI-voice disclosure in the pack; the studio cannot check tool licences.
  Voice package (`studio/production/voicepack.py`, UI "Download voice package", `studio voice <sb> export-voice|import-voice`):
  laptop does voice + review + confirmation, the cloud imports (SHA-256 + same storyboard lines, active job only) and produces.
  Voice-model and Kaggle findings: `docs/RESEARCH_VOICE_AND_GPU.md` (report only; nothing integrated).

## 10. Cinematic audio (Phase 1 + 2: cue sheet, sound library, sound design, audio QC)

`docs/CINEMATIC_AUDIO.md`, `docs/ASSET_LIBRARY.md`. The recorded narration is the master timeline and
is never edited (only decoded/resampled; QC proves the voice stem equals the source).
- Cue sheet `studio/schemas/cuesheet.schema.json` / `studio/production/cuesheet.py`: one row per sentence
  (measured t0/t1, recorded text, shot/camera/transition, music style+mood, ambience, SFX keyed to a word
  or time, each SFX names its visual `action`). `python -m studio cues <cs> check|md|words`.
- Library `studio/assets.py`: `assets/music`, `assets/sfx/{ambience,actions,transitions}`, a
  `<file>.source.json` per file + `assets/library.json` (committed; audio gitignored). Allowed licences:
  youtube-audio-library, pixabay-content-license, cc0, public-domain, cc-by-4.0/3.0, generated-local.
  CC-BY-SA/NC/ND and unknown are refused. `python -m studio assets import|placeholders|check|list|search|credits`.
  Placeholders (`studio/production/synth.py`) are local synthesis, flagged and warned by QC.
- `python -m studio sound <cs> [--t0 --t1] [--qc]`: continuous music with equal-power crossfades in
  pauses, ducking from the voice envelope, ambience, SFX snapped to measured pauses (or capped so the voice
  stays 18 dB above), stems + mix + master (-14 LUFS, -1 dBTP) + timeline.json/md.
- `python -m studio audioqc <dir>`: narration integrity, clarity, SFX over speech, clipping, loudness,
  music continuity, licences. Tests: `tests/test_cinematic_audio.py` (synthetic fixtures only).

## 11. Cinematic visuals (Phase 3: posed figures + compositor) — `docs/CINEMATIC_VISUALS.md`
- `studio/production/posed.py`: SSD-1B + ControlNet OpenPose (skeleton from keypoints) + IP-Adapter Plus / Plus-Face
  (identity from the APPROVED references; Apache-2.0 / MIT). Cloud only (refused < 14 GB RAM). Never redesign characters.
- `studio/production/compositor.py` / `python -m studio compose <layout.json>`: cut-outs on an empty plate with matte
  clean-up, contact + cast shadows, water check (a figure on water fails), reflections, colour match, crop/overlap checks.
