# Prototype report — "ఆక్టోపస్ — 5 రహస్యాలు" (Mode B, Telugu facts Short)

**Status: TECHNICAL PREVIEW — NOT production-ready, NOT for publication.**
The narration is an espeak-ng placeholder used only for timing. The burned-in watermark
"TECHNICAL PREVIEW · placeholder voice · NOT FOR PUBLICATION" is on every frame, QC
returns FAIL for the voice, and `studio pack --approve` refuses to approve it.

## Output

| | |
|---|---|
| Master | `data/renders/octopus-facts-short/octopus-facts-short.mp4` — 1080×1920, H.264 30 fps, AAC 48 kHz stereo, **118.83 s**, 116 MB |
| Review copy | `output/octopus-facts-short_TECHNICAL-PREVIEW_540p.mp4` (12 MB) |
| Captions (upload) | `octopus-facts-short.te.srt / .vtt` (clean text, no watermark) |
| Recording sheet | `data/projects/octopus-facts-short/script_recording.md` + `.csv` |
| QC | `data/projects/octopus-facts-short/qc_report.md` |
| Publish pack (draft) | `data/renders/octopus-facts-short/publish/` |

## Checks (item 7 of the request)

| Check | Result |
|---|---|
| Claims & sources | 9 claims (C1–C9), each with ≥ 2 sources; every narrated factual scene links to claims; `studio check` passes. C5 ("nine brains") narrated as a popular simplification; C8 (colour via pupil shape) narrated as a hypothesis with attribution and shown on a "?" card. 3 claims excluded as weakly sourced. |
| Telugu script | 183 words, 16 scenes. Fixed wording: "గుండె ఆగిపోతుంది" → "గుండె కొట్టుకోవడం ఆపేస్తుంది". No banned clickbait words. **Needs a native-speaker read-through before recording.** |
| Visuals | 12 generated images + 4 cards (s04 "3 గుండెలు", s07 "Cu", s09 "50 కోట్లు", s13 "?"). Rejected and regenerated: s05 (beach, not underwater), s08 ×2 (round human-like pupil), s11 (unclear subject), s14 (weak composition). s13 image (wrong pupil) was replaced by a hypothesis card rather than showing an inaccurate eye. Remaining caveat: AI octopus anatomy is stylised (arm/sucker counts are not accurate). |
| Durations & pacing | 16 scenes, 3.0–10.88 s (avg 7.38 s); no shot over 14 s. |
| Subtitles | Exact script text (no recognition errors), ≤ 30 chars per cue, 59 cues, max 14.3 chars/s, no overlaps or flashes under 0.7 s. Telugu conjuncts render correctly (ass filter, complex shaping; checked on frames). Sync: scene boundaries exact; 26/43 inside-scene boundaries fall on detected pauses; median cue-start vs speech-onset 0.09 s. **Re-time after real narration.** |
| Audio | −14.1 LUFS, true peak −0.9 dBTP, voice 13.1 dB above music, original ambient pad + whoosh SFX. |
| Format | 1080×1920, 118.83 s (≤ 120 s), no black or frozen frames. |
| Licences | See `docs/Z0_BENCHMARKS.md`; all used components permit commercial use; espeak is blocked from publishing. |
| Reproducibility | Rebuilt from scratch with the commands below; images cached by sha256 key; cards cached by template hash. 15/15 tests pass. Phase 1 files unchanged vs `main`. |

## Resources

See `docs/Z0_BENCHMARKS.md`. Summary: images ≈ 166 s each (≈ 36 min for 13), build 5.2 min,
render 5.3 min, QC 0.5 min, peak RAM 5.6 GB (image generation), ≈ 4.6 GB disk for models.

## Reproduce

```bash
python3 -m studio check  data/projects/octopus-facts-short/storyboard.json
python3 -m studio images data/projects/octopus-facts-short/storyboard.json
python3 -m studio voice  sheet data/projects/octopus-facts-short/storyboard.json
# record audio/raw/<scene_id>.wav per the sheet, then:
python3 -m studio voice  prep  data/projects/octopus-facts-short/storyboard.json
python3 -m studio build  data/projects/octopus-facts-short/storyboard.json
python3 -m studio render data/projects/octopus-facts-short/storyboard.json
python3 -m studio qc     data/projects/octopus-facts-short/storyboard.json
python3 -m studio pack   data/projects/octopus-facts-short/storyboard.json
```

## Limitations

1. No real narration yet → technical preview only. Your recording is the blocker for production.
2. Image generation on CPU is slow (≈ 2.8 min/image) and anatomy is not scientifically exact.
3. Motion is 2.5D parallax on stills; no true animation/video clips yet (Wan2.1 untested — Kaggle).
4. Whisper on CPU is slower than real time and was not useful on the robotic voice; captions use exact text.
5. Telugu wording has not been reviewed by a native speaker other than you.
6. IndicF5 / Indic Parler-TTS: gated, licence and quality unverified — not used.
7. SEO score in the publish pack is an internal heuristic, not a YouTube metric.
8. Kaggle GPU benchmark notebook not yet run.
