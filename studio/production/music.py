#!/usr/bin/env python3
"""Royalty-free background music and SFX synthesised locally (numpy only).

Everything produced here is original, generated on this machine, so there is no
licence or Content ID risk. Quality is "ambient bed", not composed music: for
richer tracks use the YouTube Audio Library / CC0 music and record the licence.

  python3 -m studio.production.music ambient -o music.wav --seconds 125 --mood ocean
  python3 -m studio.production.music whoosh -o whoosh.wav
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

SR = 48000
MOODS = {
    # root frequencies of the chord pads (Hz); progression cycles every `bar` seconds
    "ocean": {"chords": [[73.4, 110.0, 146.8, 174.6], [65.4, 98.0, 130.8, 164.8],
                         [58.3, 87.3, 116.5, 146.8], [73.4, 110.0, 146.8, 185.0]], "bar": 8.0, "noise": 0.05},
    "devotional": {"chords": [[65.4, 98.0, 130.8, 196.0]], "bar": 12.0, "noise": 0.01},
    "mystery": {"chords": [[61.7, 92.5, 123.5, 155.6], [58.3, 87.3, 116.5, 138.6]], "bar": 10.0, "noise": 0.03},
}


def ambient(seconds: float, mood: str = "ocean", seed: int = 7, wash: bool = True) -> np.ndarray:
    """Chord pads (+ noise wash and pings unless wash=False: pads only, no hiss, for under a narrator)."""
    m = MOODS[mood]
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    t = np.arange(n) / SR
    out = np.zeros((n, 2), dtype=np.float64)
    bar = m["bar"]
    for k, chord in enumerate(m["chords"] * int(np.ceil(seconds / bar / len(m["chords"]) + 1))):
        start = k * bar - 2.0
        if start > seconds:
            break
        seg = (t >= start) & (t < start + bar + 4.0)
        tt = t[seg] - start
        env = np.clip(tt / 3.0, 0, 1) * np.clip((bar + 4.0 - tt) / 3.0, 0, 1)
        for i, f in enumerate(chord):
            for det, pan in ((-0.6, 0.25), (0.6, 0.75)):
                ph = rng.uniform(0, 2 * np.pi)
                w = np.sin(2 * np.pi * (f + det) * tt + ph) + 0.25 * np.sin(2 * np.pi * 2 * (f + det) * tt + ph)
                lfo = 0.75 + 0.25 * np.sin(2 * np.pi * (0.07 + 0.02 * i) * tt + ph)
                amp = 0.11 / (1 + i * 0.35)
                out[seg, 0] += w * env * lfo * amp * (1 - pan)
                out[seg, 1] += w * env * lfo * amp * pan
    # ocean wash: low-passed noise with slow swell
    noise = rng.standard_normal((n, 2)) * (m["noise"] if wash else 0.0)
    swell = 0.6 + 0.4 * np.sin(2 * np.pi * t / 11.0)[:, None]
    from numpy.fft import irfft, rfft
    spec = rfft(noise, axis=0)
    freqs = np.fft.rfftfreq(n, 1 / SR)
    spec *= (1 / (1 + (freqs / 400.0) ** 2))[:, None]
    out += irfft(spec, n=n, axis=0) * swell * 3
    # occasional soft bubble pings
    for _ in range(int(seconds / 3) if wash else 0):
        at = rng.uniform(0, seconds - 0.5)
        i0 = int(at * SR)
        ln = int(0.18 * SR)
        tt = np.arange(ln) / SR
        f0 = rng.uniform(500, 1100)
        ping = np.sin(2 * np.pi * (f0 + 900 * tt) * tt) * np.exp(-tt * 30) * 0.03
        out[i0:i0 + ln, rng.integers(0, 2)] += ping[: len(out) - i0]
    fade = int(2.5 * SR)
    out[:fade] *= np.linspace(0, 1, fade)[:, None]
    out[-fade:] *= np.linspace(1, 0, fade)[:, None]
    return (out / max(np.abs(out).max(), 1e-9) * 0.7).astype(np.float32)


def whoosh(seconds: float = 0.9, seed: int = 3) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    t = np.arange(n) / SR
    x = rng.standard_normal(n)
    from numpy.fft import irfft, rfft
    # sweep: blend of low- and high-passed noise with a moving crossfade
    spec = rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    lo = irfft(spec / (1 + (f / 600) ** 2), n=n)
    hi = irfft(spec * ((f / 2500) ** 2 / (1 + (f / 2500) ** 2)), n=n)
    p = t / seconds
    y = lo * (1 - p) + hi * p * 0.6
    env = np.sin(np.pi * p) ** 2
    y = y * env
    y = y / np.abs(y).max() * 0.8
    return np.stack([y * (1 - 0.4 * p), y * (0.6 + 0.4 * p)], axis=1).astype(np.float32)


def write(path: Path, data: np.ndarray, kind: str, **info) -> None:
    import soundfile as sf
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, data, SR)
    path.with_suffix(".meta.json").write_text(json.dumps(
        {"kind": kind, "generator": "studio.production.music", "licence": "original, generated locally (no third-party rights)",
         **info}, indent=2), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", choices=["ambient", "whoosh"])
    ap.add_argument("-o", "--out", type=Path, required=True)
    ap.add_argument("--seconds", type=float, default=60)
    ap.add_argument("--mood", default="ocean", choices=sorted(MOODS))
    a = ap.parse_args()
    if a.kind == "ambient":
        write(a.out, ambient(a.seconds, a.mood), "music", mood=a.mood, seconds=a.seconds)
    else:
        write(a.out, whoosh(), "sfx")
    print(a.out)


if __name__ == "__main__":
    main()
