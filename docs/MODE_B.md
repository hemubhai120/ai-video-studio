# Mode B prototype — Facts & Storytelling Video Creator

Status: **prototype (Z0 + first slice)**. Zero additional cost: local/open tools only.
Phase 1 scripts are reused unchanged; Mode A is untouched (its slot in the
architecture — `studio/mode_a/` — stays reserved).

## Workflow

```
Claude session (Claude Pro, interactive)          local tools (free)
────────────────────────────────────────          ─────────────────────────────────────────────
topic discovery  → _discovery/<date>-topics.json
brief.json (topic | full script | partial)
research → claims.json (typed + sourced)  ──────►  python3 -m studio check  (schemas, claims, lint)
angles.json (3 angles, hooks, pick)
storyboard.json (Telugu narration per scene,
  claims, emphasis, visual specs)          ──────►  python3 -m studio images   (SSD-1B, cached)
                                                    python3 -m studio voice … sheet → you record → prep
                                                    python3 -m studio build    (parallax, cards, subs, music)
                                                    python3 -m studio render   (scripts/produce.py)
publish.json (titles, tags, captions)      ──────►  python3 -m studio qc       (quality gate)
                                                    python3 -m studio pack [--approve NAME]
```

All project files live in the data root (`docs/STORAGE.md`), not in git.

## Your recorded voice (recommended path)

1. `python3 -m studio voice <project>/storyboard.json sheet` → `script_recording.md`
2. Record each line as `raw/s01.wav`, `raw/s02.m4a`, … (phone is fine; quiet room).
3. `python3 -m studio voice <project>/storyboard.json prep` → cleaned, levelled
   `audio/sNN.wav` (high-pass, denoise, trim, pauses shortened, −16 LUFS).
4. `python3 -m studio voice <project>/storyboard.json confirm --name "NAME"` → you confirm each
   line and then all lines are your own voice (the studio cannot recognise voices). Without this
   the video is a watermarked TECHNICAL PREVIEW. Then `build`, `render`, `qc`, `pack`.
   Easier: the browser studio `python -m studio ui` (docs/M1_UI.md).

## Components and where they come from

| Step | Tool | New / reused |
|---|---|---|
| Content checks | `studio/mode_b/checks.py` + JSON schemas | new |
| Images | `studio/production/images.py` — SSD-1B (Apache-2.0) on CPU, cache + licence sidecars | new |
| Camera motion | `studio/production/parallax.py` — Depth Anything V2 **Small** (Apache-2.0) + OpenCV | new |
| Fact cards | `templates/hyperframes/fact-card` via `scripts/hf_render.mjs` | new template, Phase 1 renderer |
| Narration | `studio/production/voice.py` — your recordings (FFmpeg clean-up); espeak placeholder | new |
| Subtitles | `studio/production/subtitles.py` — exact script, pause-snapped timing, gold emphasis; written with Phase 1 `make_subtitles` writers | new + reused |
| Music / SFX | `studio/production/music.py` — synthesised locally (no rights issues) | new |
| Assembly, mixing, ducking, −14 LUFS master, thumbnail, report | `scripts/produce.py` and its Phase 1 helpers | **reused unchanged** |
| QC | `studio/production/qc.py` | new |
| Publishing pack | `studio/publishing/pack.py` (manual upload; internal SEO score; approval hash) | new |

## Known limitations (prototype)

- Image generation on CPU ≈ 2.5–3 min per image (Kaggle T4 expected to be far faster).
- Narration: espeak-ng placeholder is robotic and **blocked from publishing by QC**;
  use your own recording. IndicF5 / Indic Parler-TTS need gated-model access and a
  licence decision (see `docs/Z0_BENCHMARKS.md`).
- Subtitle timing inside a scene is estimated (character share + pause snapping); scene
  boundaries are exact. Whisper alignment on real Telugu speech is still to be tested.
- AI images can contain anatomy errors — review every frame before publishing.
- Highlighted subtitles rely on Phase 1 `write_ass` passing ASS tags through (covered by a test).
