# AI Video Studio

A reusable, local, free video production studio for **Telugu stories, Mahabharata
episodes, Hindu devotional videos, cinematic storytelling, YouTube videos (16:9)
and Shorts (9:16)** — built on FFmpeg, OpenAI Whisper, HyperFrames (HTML → video)
and headless Chrome. No paid APIs, no API keys.

![sample thumbnail](docs/samples/sample-10s_thumbnail.jpg)

Samples: [10-second pipeline sample (16:9)](docs/samples/sample-10s.mp4) ·
[Telugu Short (9:16)](docs/samples/example-telugu-short.mp4) ·
[test report](docs/samples/test_report.md)

## Quick start

```bash
./setup.sh                      # install / verify everything (idempotent)
bash scripts/test_studio.sh     # self-test every tool + render the 10 s sample

python3 scripts/new_project.py my-story --type telugu-story --title "తెనాలి రామకృష్ణ"
# add images/ audio/ music/ to projects/my-story/, edit project.json
python3 scripts/produce.py projects/my-story/project.json
# -> output/my-story/my-story.mp4, thumbnail, .srt, report with YouTube metadata
```

Project types: `telugu-story`, `mahabharata-episode`, `devotional`,
`youtube-short`, `cinematic-story`.

## What it does

| Capability | Script |
|---|---|
| Images/clips → video, Ken Burns motion, 40+ transitions | `scripts/images_to_video.py` |
| Merge narration (extend / trim / loop / stretch) | `scripts/merge_narration.py` |
| Whisper subtitles (SRT, VTT, styled ASS, word JSON), Telugu, burn-in | `scripts/make_subtitles.py` |
| A/V sync: detect offset, shift, fit, replace audio | `scripts/sync_av.py` |
| Background music with auto-ducking + timed SFX | `scripts/add_music.py` |
| Join clips with video+audio crossfades | `scripts/concat_clips.py` |
| Final 1080p master (H.264, -14 LUFS, subs, logo, 16:9↔9:16) | `scripts/render_final.py` |
| Metadata, scene report, YouTube title/description/chapters | `scripts/video_report.py` |
| Thumbnails with correct Telugu shaping | `scripts/make_thumbnail.py` |
| Animated title / shloka / end-screen cards (HyperFrames) | `scripts/hf_render.mjs` |
| Full pipeline from `project.json` | `scripts/produce.py` |
| Authorised downloads (yt-dlp, licence recorded) | `scripts/download_media.py` |
| Offline test media | `scripts/make_test_assets.py` |

Every script has `--help` with examples.

## Docs

- [CLAUDE.md](CLAUDE.md) — permanent production instructions and command reference
- [docs/PROJECT_FORMAT.md](docs/PROJECT_FORMAT.md) — every `project.json` field
- [docs/WORKFLOWS.md](docs/WORKFLOWS.md) — per-genre recipes
- [docs/TOOLS_STATUS.md](docs/TOOLS_STATUS.md) — what is installed, what needs configuration

## Layout

```
assets/        images/ audio/ videos/ music/ sfx/ fonts/ (shared media)
scenes/        reusable scene lists
projects/      one folder per video (project.json + media)
templates/     projects/ (genre presets), hyperframes/ (HTML video templates)
scripts/       the tools (Python + Node)
subtitles/     standalone subtitle output
output/        renders (gitignored)
docs/          documentation and samples
```

## Requirements

Ubuntu/Debian (or macOS with Homebrew equivalents): FFmpeg ≥ 6 with libass,
Python ≥ 3.10, Node.js ≥ 22.19, Chrome/Chromium, Noto Telugu fonts. `setup.sh`
installs what is missing on apt-based systems.

## Licences and rights

Code: yours. Fonts: Noto, SIL OFL 1.1 (`assets/fonts/LICENSE-OFL.txt`).
HyperFrames: Apache-2.0. GSAP: Standard "no charge" licence (gsap.com/standard-license).
Whisper: MIT. yt-dlp: Unlicense. Only use images, music and
footage you have the rights to.
