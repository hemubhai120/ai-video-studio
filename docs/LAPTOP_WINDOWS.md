# Running HKstories on the HP 15s-du3563TU (Windows, 8 GB)

Hardware profile: `config/profiles/hp-15s-du3563tu.json`.

| Part | Value |
|---|---|
| CPU | Intel Core i3-1125G4, 4 cores / 8 threads |
| RAM | 8 GB DDR4 |
| GPU | Intel UHD integrated (no NVIDIA) |
| Disk | SSD |

> **Status: provisional.** Everything below was written and tested in a Linux cloud
> container (4 vCPU, 15 GB RAM, no GPU). **Nothing has run on Windows or on this laptop yet.**
> The profile's numbers are conservative guesses from cloud measurements. Run the benchmark
> on the laptop (section 3: `python -m studio validate`) and send the report back before using
> these settings for production.

## 0. Get the PR branch without touching your current work

Use a **separate folder** (a fresh clone) and a **separate test data root**.
- Your existing clone, its `.env`, credentials, `studio.local.json`, projects and media stay exactly as they are.
- Nothing needs to be stashed or switched.

```powershell
cd $env:USERPROFILE\Documents          # or wherever you keep code
git clone --branch claude/charming-franklin-ohvzu6 https://github.com/hemubhai120/ai-video-studio.git ai-video-studio-pr2
cd ai-video-studio-pr2
git log -1 --oneline                   # must show the latest PR #2 commit
```

- If Git asks you to sign in, use the browser sign-in window (Git Credential Manager). Never paste a token into a file in the repository.
- If you prefer to reuse your existing clone, first run `git status`. If it shows changes, commit them on your own branch, or run `git stash push -u -m "before PR2"`, before running `git fetch origin` and `git switch claude/charming-franklin-ohvzu6`. The separate clone above avoids all of that.

To pick up later fixes pushed to PR #2:

```powershell
git pull --ff-only
```

## 1. Install (first time)

PowerShell, in the PR folder. First run a report-only check, which changes nothing:

```powershell
powershell -ExecutionPolicy Bypass -File setup_windows.ps1 -Check
powershell -ExecutionPolicy Bypass -File setup_windows.ps1 -DataRoot "D:\HKstories-data-test"
```

Use a test data root (above) for validation, so no existing HKstories data is touched.

The script installs the following with winget:
- Python 3.12, Node.js LTS, Git, FFmpeg (Gyan build), and eSpeak NG (test voice only).

It then sets up:
- a `.venv` with CPU-only PyTorch;
- the Python and npm packages;
- the Chrome that HyperFrames renders with;
- test media;
- the Natural Earth map data (about 27 MB, public domain).

Finally it writes `studio.local.json` (never committed):

```json
{ "data_root": "D:\\HKstories-data", "profile": "hp-15s-du3563tu" }
```

Projects, media, models and renders live in the data root, outside git (`docs/STORAGE.md`).
Re-check the installation at any time:

```powershell
powershell -ExecutionPolicy Bypass -File setup_windows.ps1 -Check
```

**Things the first run must confirm.** They cannot be tested from the cloud:
1. **FFmpeg build features.** It must include `libass`, `libharfbuzz`, `libfreetype` and `libx264`, otherwise Telugu subtitle burn-in breaks. `-Check` reports each one.
2. **Pillow raqm.** Telugu text in thumbnails needs Pillow's raqm. On Windows, Pillow's raqm needs `fribidi.dll` next to Python or on `PATH`. If `-Check` reports raqm missing, thumbnails will shape Telugu incorrectly. Video subtitles are not affected, because they use FFmpeg. The fix will be documented after the first run.
3. **Chrome for HyperFrames.** `hyperframes browser ensure` downloads it. HyperFrames tries the Intel GPU for WebGL automatically and falls back to software rendering.

## 2. What the laptop profile changes

| Setting | Laptop | Default (cloud/PC) | Why |
|---|---|---|---|
| Jobs at a time | 1 (lock file in the data root) | 1 | Two renders would compete for 8 GB |
| FFmpeg encoder threads | 4 | FFmpeg default (all threads) | Leaves headroom for Windows and Chrome; x264 memory grows with threads |
| FFmpeg filter threads | 2 | default | Ken Burns `zoompan` works on 2160×3840 oversampled frames |
| HyperFrames Chrome workers | 1 | auto | Each Chrome worker is about 256 MB or more |
| Whisper model | at most `small` | any | `medium` and above need far more RAM and are slow on CPU. Prefer exact-script captions (no Whisper) |
| Local AI image generation | **off** | on | SSD-1B peaked at 7.6 GB in the cloud. Use a free GPU notebook when available, then copy the images into the project |
| Start a step only if available RAM ≥ | 2.5 GB | – | Otherwise the run stops with "close other apps, then `resume`" |
| Warn below | 1.2 GB available | – | |
| Stop the step below | 0.6 GB for 10 s | – | Prevents Windows from freezing while swapping. The step is marked `aborted_low_memory` and `resume` restarts it |

Tools that read the profile:
- Phase 1 scripts, through `scripts/lib/studio.py` (`run()` adds the thread flags; Whisper cap);
- `scripts/hf_render.mjs` (workers);
- the studio CLI.

With no profile selected, Phase 1 behaves exactly as before.

## 3. Validate and benchmark the laptop (do this first)

One command runs everything and writes one report:

```powershell
.venv\Scripts\python -m studio validate
```

It takes about 10–20 minutes and runs one step at a time:
1. environment checks;
2. unit tests;
3. `studio bench`;
4. the Phase 1 self-test (`scripts/test_studio.sh` through Git Bash);
5. the 10 s sample rendered with the laptop profile into the data root.

It records time, peak RAM, the lowest available RAM, failures and warnings.

Send back these three files from `<data root>\validation\`:
- `validation_<time>.md`
- `validation_<time>.json`
- `run_<time>\sample_frame_1.5s.png`

Your home-folder path and user name are replaced with `~` and `<user>` in the report. Nothing is uploaded automatically.

To benchmark on its own:

```powershell
.venv\Scripts\python -m studio bench
```

The benchmark runs three representative jobs, one after another. It uses the repository's test media, no AI models and no downloads:
- the full 10 s Phase 1 sample;
- a 60 s Ken Burns Short from 12 stills;
- a 5 s HyperFrames card.

It writes `bench_<profile>_<time>.md/.json` in `<data root>\bench\`, recording time, peak RAM and the lowest available RAM. Send that file back. The production settings (threads, workers, memory thresholds) will be set from it.

Close other apps first, especially the browser, and keep the laptop on mains power. Windows power-saving mode can halve CPU speed.

### Cloud numbers are not laptop numbers

| Job | Cloud container (Linux, 4 vCPU, 15 GB) | Laptop |
|---|---|---|
| 10 s Phase 1 sample | 67.1 s, peak 1.91 GB (default profile) | **not measured yet** |
| 60 s Ken Burns Short (12 stills) | 49.8 s, peak 1.59 GB | **not measured yet** |
| 5 s HyperFrames card | 15.2 s, peak 2.08 GB | **not measured yet** |

Reasons the laptop will differ:
1. **Windows overhead.** Windows and its background services use about 2.5–3.5 GB of the 8 GB. That leaves roughly 4.5–5.5 GB, against 15 GB in the cloud.
2. **CPU.** The i3-1125G4 has 4 real cores with hyper-threading and boosts to 3.7 GHz only while cool. A laptop under sustained load throttles; the cloud vCPUs do not. Long renders will slow down after the first minutes.
3. **Process start-up.** Process creation and Python start-up are slower on Windows, and antivirus scanning of new files slows every intermediate file. Consider excluding the data root from real-time scanning.
4. **Different tools.** The Windows FFmpeg (Gyan) build differs from the Linux one, and so does Chrome. HyperFrames may use the Intel GPU for WebGL, which could make 3D scenes *faster* than the cloud's software rendering.
5. **Memory pressure behaves differently.** Windows starts paging earlier, so memory pressure shows up as slowness before any error.

## 4. Everyday use

```powershell
.venv\Scripts\python -m studio all     D:\HKstories-data\projects\<slug>\storyboard.json   # full Mode 2 run
.venv\Scripts\python -m studio status  ...\storyboard.json        # step states, times, peak RAM
.venv\Scripts\python -m studio resume  ...\storyboard.json        # continue after a crash / low memory / reboot
.venv\Scripts\python -m studio resume  ...\storyboard.json --from render   # redo from a step
.venv\Scripts\python -m studio produce projects\sample-10s\project.json    # any Phase 1 project, monitored
.venv\Scripts\python -m studio clean   ...\storyboard.json        # dry run: shows what would be deleted
.venv\Scripts\python -m studio clean   ...\storyboard.json --yes  # delete the render's work\ folder
.venv\Scripts\python -m studio clean   --tmp --yes                # stale studio_* temp folders (> 24 h)
```

**Recovery.**
- Each step's state is saved to `<project>\jobs.json` after every step, with an atomic write.
- Each step's log is saved in `<project>\logs\` (Mode 2), or `<data root>\logs\produce_<project>.log` for `studio produce`.
- `resume` skips finished steps. If `storyboard.json` or `claims.json` changed, it runs every step again; each step still skips outputs it already has, so this is cheap.

**Cleanup.**
- It only deletes render `work\` folders inside the data root or `output\`, and the pipeline's own `studio_*` temp folders.
- It is a dry run unless you pass `--yes`.
- It never follows links, and it refuses to run while a job holds the lock.

**AI images (2D cinematic style).**
- The laptop never generates them: `studio images` lists the missing files and stops.
- Generate them on a free GPU notebook when one is available, copy them into the listed paths, then run `resume`.
- The map and 3D documentary styles do not need AI images at all.
