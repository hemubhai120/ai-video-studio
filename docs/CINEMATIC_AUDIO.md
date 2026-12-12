# Cinematic audio — narration cue sheet, sound design, audio QC

Phase 1 + 2 of the cinematic workflow. **The recorded narration is the master timeline
and the primary track**: everything else (music, ambience, sound effects) is placed
relative to it, and the narration file is never edited, stretched, sped up or pitch-shifted.
It is only decoded and resampled to 48 kHz for the mix, and audio QC proves this.

```
cuesheet.json ──► studio cues check ──► studio sound (stems, mix, master, timeline) ──► studio audioqc
     ▲                                        ▲
narration WAV (read-only)            assets/library.json (licensed sounds + placeholders)
```

## 1. Cue sheet (`studio/schemas/cuesheet.schema.json`, `studio/production/cuesheet.py`)

One row per phrase/sentence of the recording:

| field | meaning |
|---|---|
| `id`, `t0`, `t1`, `text` | measured span in the recording and the words as recorded (`timing: measured`) |
| `highlight` | words to emphasise on screen |
| `scene`, `shot`, `visual`, `camera`, `transition` | what is on screen (the SFX must match this action) |
| `music` | `{style: violin\|flute\|veena\|orchestral\|ambient\|none, mood, asset?, db?, crossfade_s?}` — omitted = continue the previous cue |
| `ambience` | list of `{asset, db?}` — omitted = continue, `[]` = none |
| `sfx` | list of `{asset, action, word \| at_s, offset_s?, db?, policy?}` — `action` is required: every sound names the visual action it belongs to |

`defaults` sets levels (all **dB relative to the narrator's speech level**): `music_db`
(-16, level in pauses), `duck_db` (8, extra reduction while speaking), `ambience_db` (-24),
`sfx_db` (-6), `sfx_under_speech_db` (-18), `sfx_margin_db` (18), `sfx_policy` (`pause`),
`sfx_max_shift_s` (0.8), `min_pause_s` (0.2), `crossfade_s` (2.5).

Word times inside a cue are **estimated** from the letter weight of the Telugu text
(akshara-based: a letter with its vowel = 1, a dead consonant in a conjunct = 0.4, vowel
signs = 0.3, punctuation adds pause weight). They are labelled `estimated-letter-weight`
everywhere. The sound design then aligns the effect with the measured pauses in the voice.

```bash
python -m studio cues <cuesheet.json> check     # schema, overlaps, words, asset references
python -m studio cues <cuesheet.json> md        # human-readable table next to the JSON
python -m studio cues <cuesheet.json> words     # estimated word times
```

## 2. Sound design (`studio/production/sounddesign.py`)

```bash
python -m studio sound <cuesheet.json> [--out DIR] [--t0 S --t1 S] [--qc]
```

* **Music: one continuous bed.** Consecutive cues with the same music form one segment;
  at a change the two beds overlap with an **equal-power crossfade centred in the pause**
  between the two sentences. Each track keeps its own timeline, so a mood that returns
  continues rather than restarting. Loops are joined with a crossfaded seam.
* **Ducking** from the voice envelope (10 ms frames, adaptive threshold, 60 ms look-ahead,
  80 ms attack, 500 ms release): music at `music_db` in pauses, `music_db - duck_db` under
  speech. Ambience ducks by `ambience_duck_db`.
* **Ambience** per cue, crossfaded where it changes.
* **SFX** at the cue-sheet time (word or `at_s`, plus `offset_s`):
  * `policy: pause` — move into the nearest measured pause (≥ `min_pause_s`) within
    `sfx_max_shift_s` so the effect's loud part starts in the gap; otherwise stay on the action;
  * `policy: exact` — stay on the visual action (bow release, cut);
  * anything that overlaps speech is capped at `sfx_under_speech_db`, then lowered further
    until the voice is at least `sfx_margin_db` above it in every 300 ms window (together with
    any effect already playing there). Every decision is written to the timeline with its reason.
* **Master**: gain to -14 LUFS, limiter for true peak ≤ -1 dBTP (FFmpeg `ebur128`, `alimiter`).

Outputs in `DIR`: `stems/{voice,music,ambience,sfx}.wav`, `mix.wav` (float, pre-master),
`master.wav` (24-bit), `timeline.json` + `timeline.md` (music segments, crossfades, ambience,
every SFX: intended vs placed time, shift, overlap with speech, level, asset, licence),
credits for attribution-required assets.

## 3. Audio QC (`studio/production/audioqc.py`)

```bash
python -m studio audioqc <sound dir>      # audio_qc.json + audio_qc.md, exit 1 on FAIL
```

| check | pass rule |
|---|---|
| narration | source SHA-256 unchanged; voice stem identical to the decoded source |
| clarity | voice over background on voiced frames, 400 ms windows: median ≥ 15 dB (fail < 10), worst window ≥ 6 dB; same in the 1–4 kHz band (warn) |
| sfx-speech | every SFX overlapping voiced speech: voice ≥ 16 dB above it (warn), fail < 10 dB |
| clipping | no clipped samples in the master |
| loudness | -14 LUFS ±1, true peak ≤ -1 dBTP |
| music | no drop-out inside the continuous bed |
| licences | every asset has an allowed licence; placeholders → WARN |

## 4. Limits (honest)

* Word anchors are estimates inside a measured sentence span (typically within a few
  hundred ms); pause snapping makes this safe for hits, but a frame-exact visual sync point
  should use `at_s` (or a measured word time once the narration aligner is merged here).
* The placeholder sounds are simple local synthesis (`studio/production/synth.py`) so the
  whole chain can be built and tested. They are flagged everywhere and must be replaced with
  licensed recordings (see `docs/ASSET_LIBRARY.md`) before a final mix.
* The studio cannot listen: QC measures levels and overlaps, not taste. Listen to the
  master before approving.
