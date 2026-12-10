# M1 on Windows — Octopus Short with your own voice

## 1. Update the code (PowerShell, in the repository folder)

```powershell
git pull
.venv\Scripts\python -m pip install -r requirements.txt -r requirements-studio.txt
.venv\Scripts\python -m pytest -q tests
```

Expected: all tests pass (some are skipped on Windows or without optional tools). The new
packages for M1 are FastAPI, Uvicorn, python-multipart and httpx (free, open source).

## 2. Put the Octopus project into the data root

The package `octopus-facts-short_windows.zip` contains the project exactly as used for the
cloud render, **without** the robotic espeak narration and without temporary/generated files:

| Included | Not included (made again from your voice, or not needed) |
|---|---|
| `storyboard.json` (16 lines), `claims.json`, `publish.json`, `brief.json`, `angles.json` | `audio/` (espeak placeholder voice) |
| `images/` 12 illustrations + their `.meta.json` (model, seed, licence) + cached depth maps (`.depth.npy`, `.depth.sha256`) — no AI model is needed on the laptop | `clips/`, `cards/` (re-rendered to the length of your lines) |
| `music/ambient.wav`, `sfx/whoosh.wav` (generated, with `.meta.json`) | `subs/`, `timing.json`, `project.json`, QC reports, logs |
| `script_recording.md` (recording guide, all 16 lines), `script_recording.csv`, `practise_words.json` | `rejected/` (discarded image versions) |

Save the ZIP and its `.sha256` file to your Downloads folder, then:

```powershell
$Zip  = "$env:USERPROFILE\Downloads\octopus-facts-short_windows.zip"
$Want = (Get-Content "$Zip.sha256").Split(" ")[0].Trim().ToLower()
$Got  = (Get-FileHash $Zip -Algorithm SHA256).Hash.ToLower()
if ($Got -ne $Want) { throw "Checksum mismatch: the download is damaged. Download it again." } else { "Checksum OK" }

$Root = (.venv\Scripts\python -m studio where).Trim()
$Dest = Join-Path $Root "projects"
if (Test-Path (Join-Path $Dest "octopus-facts-short")) { throw "projects\octopus-facts-short already exists - not overwritten. Rename it first if you want this copy." }
New-Item -ItemType Directory -Force $Dest | Out-Null
Expand-Archive -Path $Zip -DestinationPath $Dest
Get-ChildItem (Join-Path $Dest "octopus-facts-short")
```

`studio where` prints your data root (from `studio.local.json`, e.g.
`%USERPROFILE%\HKstories-data-test`); the project must end up in
`<data root>\projects\octopus-facts-short\storyboard.json`.

## 3. Start the studio

```powershell
.venv\Scripts\python -m studio ui
```

The browser opens http://127.0.0.1:8765 (only this PC can reach it). In **1 · Start a video**,
the dropdown shows **ఆక్టోపస్ — 5 రహస్యాలు — octopus-facts-short (16 scenes, shorts)**.
Stop the studio with Ctrl+C in PowerShell; start it again with the same command.

## 4. Check the voice safeguards (before recording for real)

1. **Create job** (a copy; the project folder you extracted is not changed).
2. Switch **Test mode** on (orange banner), upload or record one line → it shows **TEST AUDIO**,
   there is no verify button.
3. Switch Test mode off, record one line with **● Record** → status **recorded — not verified**;
   the **✓ My voice — verified** button stays grey until you have played the cleaned take to the end.
4. The **Own-voice confirmation** box stays disabled until all 16 lines are verified.
5. Produce is allowed with test audio, but the result is a watermarked **TECHNICAL PREVIEW**,
   QC fails the voice check, **Approve** and **Copy & verify** stay disabled, and downloads are
   named `…_PREVIEW-NOT-FOR-UPLOAD`.

Then replace the test lines with your own recordings (re-recording a line replaces its take).

Command-line view of the same rules:
```powershell
.venv\Scripts\python -m studio job status
.venv\Scripts\python -m studio voice "<data root>\jobs\active\<job id>\project\storyboard.json" status
```

## 5. The real Short

Follow the **Recording guide** button (or `docs/recording_guides/octopus-facts-short.md`):
record all 16 lines (or upload **one full voiceover** of the whole script — your own voice or an
AI voice tool such as ElevenLabs — and let the studio check and cut it; see `docs/M1_UI.md`,
"One full voiceover"), verify each after listening, give the voice confirmation, close other
heavy apps (about 2.5 GB free RAM needed), press **Produce video**. Rebuilding the 12 moving
pictures and 4 cards to the length of your lines takes several minutes on the laptop; the RAM
monitor stops a step safely if memory runs low (press Produce again to continue).
Then watch the preview, check the texts, approve, and download the MP4 / publishing pack.
Nothing is uploaded or published by the studio.
