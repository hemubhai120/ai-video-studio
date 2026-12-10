# M1 — browser studio for one Telugu Short (your own voice)

`python -m studio ui` opens a local page at **http://127.0.0.1:8765** (this computer only;
nothing is reachable from other devices or the internet, nothing is uploaded or published).

## What it does

1. **Start a video** — pick a project (e.g. `octopus-facts-short`). A *copy* becomes the one
   active job (`<data root>/jobs/active/<id>/`). The original project is never written.
   Not copied: the old narration (`audio/`, the espeak placeholder), `raw/`, `subs/`,
   `timing.json`, QC reports and logs — these are made again from your voice.
   Reused: illustrations, cards, clips, music, sound effects, claims, publish texts.
2. **Record** — every scene shows its Telugu line (stressed words in bold), the suggested
   length and the picture. Press **● Record** (allow the microphone once) and **■ Stop**,
   or upload a file (WAV, M4A, MP3, OGG, WEBM, AAC, FLAC; max 60 MB). Each take is cleaned
   immediately and you can listen to the result:
   high-pass 80 Hz → FFT noise reduction → silence trimmed at both ends → pauses inside the
   line shortened to about 0.75 s (pauses under 0.45 s are kept) → slight presence lift
   (3.2 kHz) and gentle compression for clarity → −16 LUFS / −1.5 dBTP, mono 48 kHz.
   Warnings: clipping, too quiet, almost no speech, much longer than suggested.
   Then listen to the cleaned take to the end and press **✓ My voice — verified**; when all lines
   are verified, give the **own-voice confirmation** (see the safeguard below).
   A progress bar shows how many lines are recorded/verified and the estimated video length
   (shown in red above 120 s).
3. **Produce** — enabled when all lines have a take (without the confirmation the result is a
   watermarked preview). Runs `studio job resume --from build`
   in a separate process under the one-job lock and RAM monitor (check → images → build →
   render → qc → pack; images are reused, nothing is generated). Each scene lasts as long as
   your line (+0.65 s), so picture and voice stay in sync. Live step status and log;
   on failure the step and the log tail are shown — fix and press Produce again (finished
   steps are skipped).
4. **Preview** — the final MP4 and the thumbnail, plus the QC result.
5. **Publishing texts** — YouTube title, description, tags, hashtags, Instagram caption and
   hashtags (from `publish.json`, editable). Saving rebuilds the pack and cancels an approval.
6. **Approve, download, deliver** — approval needs your name and the "I watched the whole
   video" tick; it is refused without the own-voice confirmation, for a technical preview (test, placeholder or
   unverified voice) and for
   a QC failure. Download the MP4 or the publishing pack (.zip: video, thumbnail, captions,
   youtube.txt, instagram.txt, checklist.md, publish_pack.json), or copy them to a folder with
   SHA-256 verification. **Nothing is ever uploaded to YouTube/Instagram by this tool.**

Deleting the job stays on the command line, after you have the video:
`python -m studio confirm`, `python -m studio clean --job` (dry run), `... --yes`.

## Own voice vs test audio (safeguard)

**The studio cannot recognise, identify or authenticate a voice.** It keeps a record of where
every take came from and relies on *your* confirmation. Record: `<job>/project/audio/takes.json`
(`studio/production/provenance.py`), one entry per line, with SHA-256 of the raw and cleaned file.

| Status | Meaning | Publishable |
|---|---|---|
| missing | no take yet | no |
| recorded / uploaded | your take (● Record or Upload), not yet verified by you | no |
| ✓ verified by you | you listened to the cleaned take **to the end** and pressed *My voice — verified* | yes, after the confirmation below |
| TEST AUDIO | recorded/uploaded with **Test mode** on — can never be verified | **never** |
| PLACEHOLDER | espeak/synthetic voice (`studio voice … espeak`) | **never** |
| changed / unknown file | the cleaned file differs from the record, or has no record | no |

Rules (enforced in compile, QC, pack, approval and the UI — not only in the browser):

1. The video is produced **without** the TECHNICAL PREVIEW watermark only when every line is
   verified by you **and** you gave the own-voice confirmation ("I confirm that all 16 narration
   recordings in this video are my own voice…", with your name). The confirmation covers a
   SHA-256 digest of exactly those 16 files; re-recording or un-verifying any line cancels it.
2. Anything else — test audio, placeholders, unverified, changed — gives a watermarked preview,
   QC **fails** the voice check, the pack is marked **PREVIEW — NOT FOR UPLOAD** (with
   `publish/NOT_FOR_UPLOAD.txt` and a banner in `checklist.md`), and approval is refused.
3. Approval also checks that the video was built from the confirmed narration (digest in
   `timing.json`). A video built from test audio cannot be approved after the takes are
   replaced — produce it again.
4. Until a video is approved: downloads are named `…_PREVIEW-NOT-FOR-UPLOAD.mp4/.zip`, the MP4
   inside the zip carries the same suffix, and *Copy & verify* (deliver) is disabled. The
   command-line `deliver` refuses an unapproved Mode B video; `--preview` copies it as
   `<slug>_PREVIEW-NOT-FOR-UPLOAD.mp4` (with `NOT_FOR_UPLOAD.txt`).
5. On the command line: `python -m studio voice <storyboard> status`, and
   `python -m studio voice <storyboard> confirm --name "NAME"` (asks per line, then the statement).

Recording guide: **Recording guide** button in the UI (all lines, format, consistency, volume,
pronunciation, checklist) — for the Octopus Short also in `docs/recording_guides/octopus-facts-short.md`.

## One full voiceover (own voice or an AI voice tool)

Instead of line by line, choose **One full voiceover** in step 2:

1. **Copy whole script** (or *Download script (.txt)*): every scene is one paragraph, with a
   blank line between scenes. The character count is shown (AI voice tools usually bill by
   characters). Paste it into your AI voice tool (e.g. ElevenLabs — you use the tool yourself,
   nothing is sent from the studio and no API/key is used), or read it aloud with a pause of
   about one second between paragraphs.
2. Choose **Whose voice?** — *My own voice* or *AI voice from a tool* (type the tool's name).
3. Upload the single file and press **Upload and check**. On this computer, in a separate
   process under the one-job lock and the RAM checks, Whisper (`small` on the laptop profile)
   transcribes it with word times; the transcript is compared with the script letter by letter
   (`studio/production/fullvoice.py`), and every cut is placed in the pause between two scenes.
   Expect about 1–3 minutes for a 2-minute voiceover on the laptop and up to ~2 GB RAM.
4. A table shows per line: **covered** / **check** / **missing**, the % of the line recognised,
   the words not recognised, the time range and a player for the piece. Nothing changes in
   your lines yet.
5. **Submit** copies each piece to its scene and cleans it like any other take (status
   *from full voiceover — not verified*). Flagged lines need the tick "I listened to the flagged
   lines — the words are spoken". If a line is really missing, fix the voiceover and upload it
   again, or record just that line with *Line by line*.
6. Then, as always, listen to every line and verify it, give the final confirmation, produce.

**Coverage is an estimate.** Whisper's Telugu is imperfect: a correctly spoken word can be
"not recognised" (and numbers may be written as digits). A line flagged *check* is not
necessarily wrong — listen to it. Whisper is never given the script (that would make it "hear"
missing lines); only up to 4 hard words as a hint, and if coverage comes out low it transcribes
once more without them and keeps the better result.

**Review and manual cut correction (the rule).** Every *piece* is checked on its own: the words
recognised inside it are compared with its line ("expected" vs "heard", words not found, extra
words that belong to another line or are repeated). A line counts as **recognised** only from
that check — never from pauses or durations. Every cut is also measured: the level at the cut
and the silence on each side; a cut inside speech is flagged. Where recognition fails, you
correct the start times (◀ ▶ 0.1 s, or type; *Save cut times*; *▶ around cut* plays 2 s either
side) and tick **"I listened: exactly this line, nothing cut off"** per piece. Submit needs every
line recognised *or* confirmed by you; there is no blanket override. Your confirmation is
stored as "you (listened)", not as coverage. CLI: `full-review`, `full-cuts T2 … Tn`,
`full-listened ID …`, `full-accept`.

**Measured on a real ElevenLabs Telugu voiceover (99 s, 16 lines, cloud):** Whisper small on
the whole file — 4 % of the script recognised (output mostly Japanese/English/garbled); retry
without prompt — the same; Whisper medium (cloud only, not on the laptop) — still mostly wrong,
with some Telugu speech written in Devanagari; small in 22 pause-separated chunks — 6 of 16 lines
partly readable (in Devanagari, now folded onto Telugu letters), 8 lines nothing usable. So for
Telugu the word check is a **hint**, and the listening review is what decides. The recognised
fragments did reveal two wrong pause cuts (end of line 1 in piece 2, end of line 15 in piece 16),
corrected by hand; after correction all 15 cuts lie in digital silence (≈ −85 dB) with ≥ 0.17 s
of silence each side, and the cleaning step keeps the speech span (±0.02 s).

**Low memory.** The word check starts only when the profile's free-RAM minimum is free
(2.5 GB on the laptop — the same limit as producing the video; it waits up to 30 s). If not,
the studio says how much is free and offers, for the same file (no new upload):
*Check again (word check)* after closing other programs (browser tabs, apps), or
*Cut by pauses only* — needs almost no memory: each cut goes into the pause nearest to where
the line should start (its share of the script's letters, measured without pauses). It cannot
tell whether a line is missing: every line is "not checked" and Submit needs the tick "I
listened to every piece". Measured on test voices: the 16-line Octopus script (Telugu, 3–4
sentences per line, different speeds) was cut correctly 15/15 with 0.7 s and with 0.45 s
pauses between lines. CLI: `studio voice <sb> full-again [--pauses-only]`.

**AI voice.** A take uploaded as *AI voice* is never called "your own voice". Its verify button
reads *Listened — correct*, and the final confirmation becomes: the narration was generated by
you with the named tool, your plan/licence for that tool allows publishing it (also
commercially), the voice does not imitate a real person without permission, and you will
disclose it as an AI voice. The studio **cannot check** a tool's licence or your plan — check
the tool's current terms yourself. The publishing pack adds "The narration uses an AI-generated
voice (tool)" to the AI disclosure and to `checklist.md`, and the approval records the voice
source. Test mode works the same way (test pieces are never publishable). The microphone
(● Record) is always your own voice; mixing own and AI lines is possible and gets a combined
statement. Changing a line's source cancels the confirmation.

Command line:
```
python -m studio voice <storyboard.json> script
python -m studio voice <storyboard.json> full <file> --source own|ai [--tool ElevenLabs] [--test]
python -m studio voice <storyboard.json> full-accept [--force]
```

## Voice on the laptop, video in the cloud (voice package)

The laptop has too little free RAM for producing (2.5 GB needed). Split the work:

1. Laptop browser studio: upload the voiceover (or record), review and correct the cuts, confirm
   each piece by listening, **Submit**, verify every line, give the voice confirmation.
   (On the laptop use *Cut by pauses only* if the word check has not enough memory.)
2. **Download voice package (.zip)** (step 2, under the confirmation): the 16 cleaned lines
   byte-for-byte, `takes.json` (sources, your verifications and confirmation), the full voiceover
   and its cut times, and `manifest.json` with SHA-256 of every file.
3. Send the zip to Claude (attach it in the chat). In the cloud:
   `python -m studio voice <job storyboard> import-voice <zip>` checks every SHA-256, that the
   storyboard lines are identical, accepts only those file names, and replaces the narration of
   the **active job** only (never a source project). It verifies/confirms nothing itself: the
   normal rules decide, so unverified or test audio still gives only a watermarked preview.
4. Claude produces the video there (`studio job resume --from build`), checks sync, and sends the
   preview; you approve; the MP4 and publishing pack come back as files.

## Windows (PowerShell, in the repository folder)

```powershell
git pull
.venv\Scripts\python -m pip install -r requirements.txt -r requirements-studio.txt
.venv\Scripts\python -m pytest -q tests\test_ui.py tests\test_fullvoice.py
.venv\Scripts\python -m studio ui
```

The browser opens at http://127.0.0.1:8765. Use Chrome or Edge (recording uses the browser's
MediaRecorder). Stop the server with Ctrl+C in PowerShell. Close other heavy apps before
**Produce**: rendering a 2-minute Short on the laptop needs about 2.5 GB free RAM.

## Safety details

- Binds `127.0.0.1` only. Requests with another `Host` header are refused (DNS rebinding),
  changing requests need the `X-HKstories` header (other web pages cannot send it), and a
  foreign `Origin` is refused.
- One active job at a time (existing rule); the UI refuses to start a second.
- Uploads replace only that scene's take inside the job copy.
