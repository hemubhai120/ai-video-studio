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
   A progress bar shows how many lines are done and the estimated video length
   (shown in red above 120 s).
3. **Produce** — enabled when all lines are recorded. Runs `studio job resume --from build`
   in a separate process under the one-job lock and RAM monitor (check → images → build →
   render → qc → pack; images are reused, nothing is generated). Each scene lasts as long as
   your line (+0.65 s), so picture and voice stay in sync. Live step status and log;
   on failure the step and the log tail are shown — fix and press Produce again (finished
   steps are skipped).
4. **Preview** — the final MP4 and the thumbnail, plus the QC result.
5. **Publishing texts** — YouTube title, description, tags, hashtags, Instagram caption and
   hashtags (from `publish.json`, editable). Saving rebuilds the pack and cancels an approval.
6. **Approve, download, deliver** — approval needs your name and the "I watched the whole
   video" tick; it is refused for a technical preview (placeholder or incomplete voice) and for
   a QC failure. Download the MP4 or the publishing pack (.zip: video, thumbnail, captions,
   youtube.txt, instagram.txt, checklist.md, publish_pack.json), or copy them to a folder with
   SHA-256 verification. **Nothing is ever uploaded to YouTube/Instagram by this tool.**

Deleting the job stays on the command line, after you have the video:
`python -m studio confirm`, `python -m studio clean --job` (dry run), `... --yes`.

## Watermark rule

The video is watermark-free only if `audio/voice.meta.json` says `publishable: true`, which
the UI writes only when **every** scene's audio is the cleaned version of a recording
uploaded or recorded in this job. The tool cannot tell whose voice a file contains —
upload only your own recordings.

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
