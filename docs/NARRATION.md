# Narration workflow: original Telugu narrator recordings

The narrator's recording is the master. The studio never changes the voice: no pitch, speed, EQ, noise
reduction or level change inside the speech. Code: `studio/production/narrator.py` (tests:
`tests/test_narrator.py`). Episode recording guide: `poc/ep1/recording_guide.py` writes
`plans/11_narration_recording_guide.md` + `11_narration_script.txt` (script verbatim, mood/direction per line).

## 1. Record

One clean file per narration line, named by line id: `L01.wav`, `L02.wav`, ... WAV (or FLAC), 44.1/48 kHz,
mono, no effects, ~1 s of silence before and after. Same room, microphone, distance and session for an
episode (see the recording guide).

## 2. Check and import

```bash
python3 -m studio.production.narrator inspect rec/L12.wav             # level, clipping, noise, pitch, cut-off risk
python3 -m studio.production.narrator import rec/ <dst>/ --lines L12,L13,L14,L15,L16 [--narrator hk-main]
```

* Refuses (writes nothing) if a line is missing, unreadable, shorter than 0.5 s or clipped.
* Warns about: compressed format, low sample rate, stereo, noise (SNR < 25 dB), very quiet takes, speech
  touching the file start/end (cut syllable), and lines that differ from the others (pitch ±15 %,
  brightness ±25 %, level ±6 dB: a different day, microphone, distance or voice).
* Processing, recorded per line in `<dst>/narration.json`: decode, resample to 48 kHz, mono, trim the
  silence before/after the speech keeping 0.15 s of room tone. SHA-256 of the original and of the result.
  The test suite proves the imported speech is sample-identical to the original.
* `approved` is `false` after every import.

## Exactly what happens to the voice

| Stage | What is done | What is NOT done |
|---|---|---|
| Import (`narrator.import_lines`) | decode; resample to 48 kHz if needed (sample-rate conversion only); stereo averaged to mono; cut the silence before the first and after the last speech, keeping 0.15 s of room tone; save 16-bit WAV | no pitch shift, no time-stretch, no speed change, no EQ, no noise reduction, no compression, no level change, no removal of pauses inside the line, no word edits |
| Timeline | each line placed whole at its start time; lines follow each other with a 0.7 s gap (0.4 s lead-in) | nothing inside a recording is moved |
| Mix | the narration gets ONE constant gain (whole track); music and SFX are mixed underneath and ducked while the voice speaks | the voice itself is not ducked or processed |
| Master (`loudness.master`) | one constant gain on the whole mix to −14 LUFS; a peak limiter acts only if a peak would pass −1 dBTP (reported as `peak_reduction_db`) | no other processing |

Proof: `tests/test_narrator.py` checks that the imported speech is sample-identical to the original,
that inner pauses are kept, and that a different recording gives different timing and subtitles.

## 3. Timing, subtitles, sync (automatic)

`narrator.place_lines()` lays the recordings end to end (lead 0.4 s, gap 0.7 s between lines; nothing
inside a recording moves) and aligns each phrase of the script to the speech
(`narration_sync.speech_segments` + `align`). `narrator.word_time()` gives the time of any script word:
shot cuts, character actions, SFX and labels are keyed to words, so they follow the real recording.
`narrator.srt()` writes subtitles with the exact script text, one cue per phrase. Music is ducked under
the voice; the mix is mastered to −14 LUFS / ≤ −1 dBTP.

Scenes 6–7 preview with the real recording:

```bash
python3 poc/ep1/test67_rig_build.py --voice rec/ [--narrator hk-main] [--draft]
# -> output/HKstories-ep1-test-scenes6-7-rig-voice.mp4 (+ .srt, + .json with the voice checks)
```

The preview is watermarked `NARRATION NOT YET APPROVED · NOT FOR UPLOAD`.

## 4. Approve (only the person who listened)

```bash
python3 -m studio.production.narrator profile-new hk-main --name "HKstories narrator" \
    --own-voice-statement "These recordings are my own voice and I allow their use on HKstories."
python3 -m studio.production.narrator approve <dst>/ --narrator hk-main --i-listened
```

`approve` refuses without `--i-listened`, without a narrator profile, or if a file changed after import.
Claude never runs `approve` or writes the statement.

## 5. Reuse the same narrator across episodes

The profile lives in the data root: `<data>/library/narrators/<id>/profile.json` (name, the narrator's
own statement, approved episodes, reference statistics from the first approved episode). Importing a new
episode with `--narrator <id>` compares it with the reference and warns if pitch (±12 %) or tone (±20 %)
differ: a sign of another voice, microphone or room. The studio cannot recognise voices; the check only
helps keep the channel's narrator consistent.

## Not done here

* No final episode render until narration and animation are approved.
* No generated voice is used (see `docs/RESEARCH_TELUGU_NARRATOR.md`).
