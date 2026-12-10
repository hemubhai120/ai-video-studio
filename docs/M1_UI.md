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

## Windows (PowerShell, in the repository folder)

```powershell
git pull
.venv\Scripts\python -m pip install -r requirements.txt -r requirements-studio.txt
.venv\Scripts\python -m pytest -q tests\test_ui.py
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
