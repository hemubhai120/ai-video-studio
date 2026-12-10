"""Loudness check and a voice-preserving final master (YouTube/Instagram: -14 LUFS, true peak <= -1 dBTP).

Plain gain to the loudness target; only if the loudest peaks would then pass the ceiling, a 4x-oversampled
peak limiter (no make-up gain, no compression of the rest, no EQ, no pitch/tempo change) trims those peaks.
The result is measured after AAC encoding and corrected until both targets hold.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path


def measure(path: Path) -> dict:
    """Integrated loudness (LUFS), true peak (dBTP) and loudness range of the first audio stream."""
    r = subprocess.run(["ffmpeg", "-nostats", "-i", str(path), "-map", "0:a:0", "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True)
    s = r.stderr[r.stderr.rfind("Summary:"):]
    num = lambda pat: float(re.search(pat, s, re.S).group(1))
    return {"lufs": num(r"I:\s+(-?[\d.]+) LUFS"), "lra": num(r"LRA:\s+(-?[\d.]+) LU"), "true_peak": num(r"True peak:\s+Peak:\s+(-?[\d.]+|-inf) dBFS")}


def master(video: Path, mix: Path, out: Path, lufs: float = -14.0, max_tp: float = -1.0,
           bitrate: str = "192k") -> dict:
    """Video stream of `video` (copied) + audio of `mix`, gained to `lufs` with true peak <= max_tp."""
    m = measure(mix)
    gain, margin = lufs - m["lufs"], 0.3
    res = {}
    for _ in range(5):
        ceiling = max_tp - margin                    # output peak ceiling (dBTP), margin for AAC overshoot
        reduction = m["true_peak"] + gain - ceiling  # how far the loudest peak would pass the ceiling
        chain = [f"volume={gain:.2f}dB"]
        if reduction > 0:                            # 4x oversampled limiter on the peaks only (no makeup gain)
            chain.append(f"aresample=192000,alimiter=limit={10 ** (ceiling / 20):.4f}:attack=2:release=40:level=false")
        af = ",".join(chain + ["aresample=48000"])
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-i", str(mix), "-map", "0:v:0", "-map", "1:a:0",
                        "-c:v", "copy", "-af", af, "-c:a", "aac", "-b:a", bitrate, "-ar", "48000", "-ac", "2",
                        "-movflags", "+faststart", "-shortest", str(out)], check=True)
        res = measure(out)
        if res["true_peak"] > max_tp - 0.1:          # ebur128 prints 0.1 dB steps: keep a visible margin
            margin += res["true_peak"] - max_tp + 0.2
        elif res["lufs"] < lufs - 0.3:
            gain += lufs - res["lufs"]
        else:
            break
    return {**res, "gain_db": round(gain, 2), "peak_reduction_db": round(max(0.0, reduction), 2), "source": m}
