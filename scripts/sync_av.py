#!/usr/bin/env python3
"""Audio/video synchronisation tools.

Modes
-----
  detect   Measure the offset between a video's own audio and a separate
           recording (e.g. clean voice-over recorded on a phone) using
           cross-correlation. Prints the offset in seconds.
  shift    Shift a video's audio by --offset seconds (+ = audio later).
  fit      Make audio and video the same length: --to audio stretches the
           video timing to the audio; --to video time-stretches the audio
           (pitch preserved, 0.5x-2x) to the video.
  replace  Detect the offset automatically, then replace the video's audio
           with the aligned external recording.

Examples
--------
  python3 scripts/sync_av.py detect --video take1.mp4 --audio voice.wav
  python3 scripts/sync_av.py shift --video out.mp4 --offset -0.12 -o out_synced.mp4
  python3 scripts/sync_av.py fit --video scene.mp4 --audio line.wav --to audio -o scene_fit.mp4
  python3 scripts/sync_av.py replace --video take1.mp4 --audio voice.wav -o take1_clean.mp4
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.studio import AUDIO_ARGS, INTERMEDIATE_VIDEO_ARGS, duration, ensure_parent, log, run  # noqa: E402

SR = 8000  # analysis sample rate (plenty for speech alignment)


def pcm(path: str, seconds: float):
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-t", str(seconds), "-vn", "-ac", "1",
                          "-ar", str(SR), "-f", "s16le", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
    # onset envelope: more robust than raw waveform across different mics
    x = np.abs(np.diff(x, prepend=0))
    k = SR // 100
    x = np.convolve(x, np.ones(k) / k, mode="same")
    return (x - x.mean()) / (x.std() + 1e-9)


def detect_offset(reference: str, other: str, max_seconds: float = 120.0) -> float:
    """Seconds by which `other` must be delayed to line up with `reference`."""
    import numpy as np
    a, b = pcm(reference, max_seconds), pcm(other, max_seconds)
    n = 1 << int(np.ceil(np.log2(len(a) + len(b))))
    corr = np.fft.irfft(np.fft.rfft(a, n) * np.conj(np.fft.rfft(b, n)), n)
    lag = int(np.argmax(corr))
    if lag > n // 2:
        lag -= n
    return lag / SR


def shift(video: str, offset: float, out: str) -> None:
    ensure_parent(out)
    if offset >= 0:
        ms = int(offset * 1000)
        af = f"adelay={ms}|{ms}"
    else:
        af = f"atrim=start={-offset:.3f},asetpts=PTS-STARTPTS"
    run(["ffmpeg", "-i", video, "-af", af, "-c:v", "copy", *AUDIO_ARGS, "-shortest", out])


def fit(video: str, audio: str, to: str, out: str) -> None:
    ensure_parent(out)
    vd, ad = duration(video), duration(audio)
    if to == "audio":
        graph = f"[0:v]setpts=PTS*{ad / vd:.6f}[v]"
        run(["ffmpeg", "-i", video, "-i", audio, "-filter_complex", graph, "-map", "[v]", "-map", "1:a",
             *INTERMEDIATE_VIDEO_ARGS, *AUDIO_ARGS, "-t", f"{ad:.3f}", out])
    else:
        r = ad / vd
        if not 0.5 <= r <= 2.0:
            raise SystemExit(f"tempo factor {r:.2f} outside 0.5-2.0; use --to audio instead")
        run(["ffmpeg", "-i", video, "-i", audio, "-filter_complex", f"[1:a]atempo={r:.6f}[a]",
             "-map", "0:v", "-map", "[a]", "-c:v", "copy", *AUDIO_ARGS, "-t", f"{vd:.3f}", out])
    log(f"wrote {out} ({duration(out):.2f}s)")


def replace(video: str, audio: str, out: str) -> None:
    off = detect_offset(video, audio)
    log(f"detected offset {off:+.3f}s")
    ensure_parent(out)
    if off >= 0:
        ms = int(off * 1000)
        af = f"[1:a]adelay={ms}|{ms}[a]"
    else:
        af = f"[1:a]atrim=start={-off:.3f},asetpts=PTS-STARTPTS[a]"
    run(["ffmpeg", "-i", video, "-i", audio, "-filter_complex", af, "-map", "0:v", "-map", "[a]",
         "-c:v", "copy", *AUDIO_ARGS, "-shortest", out])
    log(f"wrote {out}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["detect", "shift", "fit", "replace"])
    ap.add_argument("--video", required=True)
    ap.add_argument("--audio")
    ap.add_argument("--offset", type=float, default=0.0)
    ap.add_argument("--to", choices=["audio", "video"], default="audio")
    ap.add_argument("-o", "--output")
    a = ap.parse_args()
    if a.mode == "detect":
        print(f"{detect_offset(a.video, a.audio):+.3f}")
    elif a.mode == "shift":
        shift(a.video, a.offset, a.output)
    elif a.mode == "fit":
        fit(a.video, a.audio, a.to, a.output)
    else:
        replace(a.video, a.audio, a.output)


if __name__ == "__main__":
    main()
