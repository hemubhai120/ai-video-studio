# Tool installation status

Verified 2026-12-09 in the Claude Code cloud container (Ubuntu 24.04, 4 vCPU,
16 GB RAM, no GPU) by actually running each tool — see `docs/samples/test_report.md`
(re-generate with `bash scripts/test_studio.sh`).

| Tool | Version | How installed | Status |
|---|---|---|---|
| FFmpeg / FFprobe | 6.1.1 (Ubuntu) — libx264, libass, harfbuzz, fribidi | pre-installed (apt `ffmpeg`) | ✅ tested: encode, zoompan, xfade, sidechaincompress, loudnorm, ass |
| Python / pip | 3.13.18 / 24.0 | pre-installed | ✅ |
| Node.js / npm | 22.23.5 / 10.9.9 | pre-installed (`/opt/node22`) | ✅ meets HyperFrames' ≥ 22.19 |
| Git | 2.43.0 | pre-installed | ✅ |
| openai-whisper | 20250625 (torch 2.15, CPU) | `pip install openai-whisper` | ✅ English transcription exact with base/small. Models tiny/base/small cached |
| yt-dlp | 2026.12.06 | `pip install yt-dlp` | ✅ download engine tested (local HTTP). ⚠️ YouTube blocked by this environment's network policy |
| HyperFrames | 0.10.28 (HeyGen, open source) | `npm install --save-dev hyperframes` (per its README) | ✅ doctor required checks pass; 3 templates lint clean and render |
| GSAP | 3.15.0 | `npm install --save-dev gsap` (vendored into renders) | ✅ |
| Browser | Chrome for Testing 158 + chrome-headless-shell | pre-installed (`/usr/bin/google-chrome`, `/opt/pw-browsers`) | ✅ HyperFrames renders via headless shell (deterministic beginFrame) |
| Noto fonts (Telugu, Devanagari, Latin) | 2020-12 | apt `fonts-noto-core`; copies in `assets/fonts` | ✅ correct conjunct shaping in Pillow, libass (complex), Chrome |
| espeak-ng | 1.51 | apt `espeak-ng` | ✅ test narration only |

## Needs configuration / limitations

1. **Whisper model downloads** come from `openaipublic.azureedge.net`. The default
   cloud network blocked it; a personal cloud environment **`ai-video-studio`** was
   created with that one host allowed. On a home machine nothing is needed.
2. **YouTube (and most video sites) are not reachable** from this cloud environment,
   so yt-dlp cannot download from them here. Run `download_media.py` on your own
   computer, or add the specific host to the environment's allowed hosts.
   YouTube may also ask datacenter IPs to sign in (bot check).
3. **Telugu Whisper accuracy** could not be measured: the only offline Telugu voice
   (espeak-ng) is too robotic for Whisper to recognise as Telugu. Test with a real
   Telugu voice-over; use `small` or `medium`, add a name `prompt`, and review the
   `.srt`. The `captions`/`srt` subtitle modes give exact text.
4. **CPU only** — Whisper `medium`/`large` will be slow; `small` is the practical choice.
5. HyperFrames optional extras not installed (not needed): whisper-cpp, Kokoro TTS,
   MusicGen, Docker renders. Its cloud features (`share`, `publish`) need a HeyGen
   login and are not used.
6. The PyTorch CPU wheel index (`download.pytorch.org`) is blocked here, so the
   default (larger, CUDA-capable) torch wheel from PyPI was installed. Works on CPU.
