# AI Video Studio — test report

Run: 2026-12-09 13:49:05 UTC on Linux 6.18.44-fc-v1422

| Tool | Result | Details |
|---|---|---|
| FFmpeg | PASS | ffmpeg version 6.1.1-3ubuntu5; x264/aac/zoompan/xfade/ass OK |
| FFprobe | PASS | read 1920x1080 stream, duration 1.000000s |
| Python 3 / pip | PASS | Python 3.13.18, pip 24.0 |
| Node.js | PASS | v22.23.5 (>= 22.19) |
| Git | PASS | git version 2.43.0 |
| Whisper (base, CPU) | PASS | "Welcome to the AI video studio." |
| yt-dlp | PASS | 2026.12.06; local download byte-identical |
| yt-dlp → YouTube | WARN | not reachable from here (403 Forbidden; network policy or bot check) |
| HyperFrames | PASS | v0.10.28, doctor: required checks passed |
| HyperFrames templates | PASS | end-screen shloka-card title-card lint clean |
| Browser rendering | PASS | HyperFrames title card → MP4 2.0 s via chrome-headless-shell |
| Telugu fonts + shaping | PASS | Noto Sans/Serif Telugu, libraqm, libass complex shaping |
| 10 s sample video | PASS | output/sample-10s/sample-10s.mp4 10.000000s [h264,1920,1080 aac ] |

**12 passed, 1 warnings, 0 failed.**
