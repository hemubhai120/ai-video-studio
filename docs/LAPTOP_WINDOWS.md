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

PowerShell, in the PR folder. First a report-only check (changes nothing), then the install.
Use a test data root **on a drive that exists** (the laptop has only `C:`); quote it if the path has a space:

```powershell
powershell -ExecutionPolicy Bypass -File setup_windows.ps1 -Check
powershell -ExecutionPolicy Bypass -File setup_windows.ps1 -DataRoot "$env:USERPROFILE\HKstories-data-test"
```

Without `-DataRoot` the default is `%USERPROFILE%\HKstories-data-test`.

**Fail-fast.** Every required step is checked after it runs, by a real test and not only by the exit
code. The first failure prints `[FAIL] <reason>` and the script stops with exit code 1; nothing after
it runs. `[ok]` is printed only after the check passed, and the last line is
`ALL REQUIRED SETUP STEPS PASSED.` only when every step passed. Re-running is safe: finished steps are
detected and skipped.

| Step | What it does | Verified by |
|---|---|---|
| 1. Data root | refuses a drive that does not exist (e.g. `D:` on this laptop), creates the folder | folder exists **and** a test file can be written and removed |
| 2. `studio.local.json` | created if missing. If it exists and its `data_root` is invalid (or you pass `-DataRoot`), a backup `studio.local.json.bak-<time>` is made first, then only `data_root` (and a missing `profile`) is changed; other settings are kept | – |
| 3. Git + Git Bash, FFmpeg, eSpeak NG (winget) | installs only what is missing | each tool runs; FFmpeg has `libass`, `libharfbuzz`, `libfreetype`, `libx264` |
| 4. Node.js ≥ 22.19 | HyperFrames refuses older Node (22.13.1 fails). Upgrades `OpenJS.NodeJS.LTS`; with nvm-windows it tells you the `nvm` commands | `node --version` after a PATH refresh, plus which `node.exe` is used |
| 5. `.venv` | reused if it works; CPU PyTorch, `requirements*.txt` | all key packages import; `studio where` accepts the data root |
| 6. `npm ci` | Node packages incl. HyperFrames | HyperFrames CLI present |
| 7. Chrome for HyperFrames | `hyperframes browser ensure` downloads chrome-headless-shell (~100 MB, from Google's Chrome for Testing storage) | a real **1-second render** (`<data root>\setup-check\chrome_test_card.mp4`) with a duration check |
| 8. Telugu shaping for thumbnails | installs FriBiDi (below) | a **real Telugu render** with raqm vs basic layout, image saved to `<data root>\setup-check\telugu_shaping_test.png` |
| 9. Whisper models | `base small` by default | model loads |
| 10. Test media | `make_test_assets.py` (only missing files) | the files exist |
| 11. Map data | Natural Earth (27 MB, public domain) | SHA-256 of every file |

**Never touched:** `.env`, keys, credentials, your projects and media. Nothing is deleted.

### Telugu text in thumbnails (Pillow + raqm + FriBiDi)

Pillow's Windows wheels contain libraqm and HarfBuzz but **not FriBiDi**, which Pillow loads at run time
(`fribidi.dll`, `fribidi-0.dll` or `libfribidi-0.dll` on the DLL search path). Without it Pillow
silently falls back to basic layout, and Telugu conjuncts break (ధర్మాన్ని → ధర్‌మాన్‌ని).
Video subtitles are not affected (FFmpeg/libass shapes them).

`python -m studio windeps install-fribidi` fixes this inside `.venv` only:
- downloads `fribidi-1.0.18` (win-64) from conda-forge (`config/windows_deps.json`), LGPL-2.1-or-later;
- verifies the package SHA-256 **and** the DLL SHA-256 before writing anything;
- writes `.venv\fribidi\fribidi-0.dll`, its licence `COPYING-fribidi.txt` and `SOURCE.json`;
- adds `.venv\Lib\site-packages\hkstories_dll_path.pth`, which puts that folder on `PATH` for
  this venv's Python only. No system or user settings change. Undo: delete `.venv\fribidi` and the `.pth` file.

`python -m studio windeps telugu-test --out <png>` proves it: it renders
`ప్రారంభం క్షేత్రం ధర్మాన్ని శ్రీ` with raqm and with basic layout and passes only if raqm is active
**and** the two renderings differ. Open the PNG: the top line must show joined conjuncts, the bottom
line shows the broken form for comparison. Telugu thumbnails count as supported on a machine only
after this test passed there.

### If a step fails

| `[FAIL]` at | Do this |
|---|---|
| Data root drive does not exist | use a folder on `C:` (`-DataRoot "$env:USERPROFILE\HKstories-data-test"`) |
| Node.js still old | install the LTS `.msi` from nodejs.org, close **all** PowerShell windows, open a new one, re-run. With nvm-windows: `nvm install 22.21.0`, `nvm use 22.21.0` |
| Chrome render | check the internet connection and that antivirus/firewall lets `node.exe` reach `storage.googleapis.com`; re-run. Fallback: `winget install --id Google.Chrome -e` (HyperFrames then uses installed Chrome in slower screenshot mode; setup prints a warning) |
| Telugu shaping | send the JSON line printed above the failure |
| FFmpeg lacks a library | `winget install --id Gyan.FFmpeg -e --force`, new PowerShell window, re-run |

Projects, media, models and renders live in the data root, outside git (`docs/STORAGE.md`).
Run `validate` (section 3) only after setup printed `ALL REQUIRED SETUP STEPS PASSED.`
`validate` itself also stops before any test or render if a blocking dependency
(Node version, Chrome, Telugu shaping, FFmpeg libraries, map data, Git Bash, eSpeak NG) is missing,
and exits with code 1.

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
.venv\Scripts\python -m studio all     $env:USERPROFILE\HKstories-data-test\projects\<slug>\storyboard.json   # full Mode 2 run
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
