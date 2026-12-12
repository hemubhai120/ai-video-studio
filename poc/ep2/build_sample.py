#!/usr/bin/env python3
"""Ep2 SAMPLE (lake scene, 63.3-111.9 s of the user's recording): 2.5D parallax shots from the scene images,
dissolves (white flash on "ఆగు!"), vignette, Telugu captions (complex shaping), generated ambience
+ SFX kept well under the voice, -14 LUFS / -1 dBTP. The narration is only cut (atrim), never stretched/pitched.

  python3 poc/ep2/build_sample.py [-o output/HKstories-ep2-yaksha-SAMPLE-lake.mp4]
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(Path(__file__).parent))
from studio import config  # noqa: E402
from studio.production import loudness, music, parallax  # noqa: E402
from lib import studio as LS  # noqa: E402
import shots as SH  # noqa: E402

SR, W, H, FPS, XF = 48000, 1920, 1080, 30, 0.45
PD = config.project_dir("ep2-yaksha-prashna")
SRC = PD / "recordings/full-1/source.wav"
SFX = {"thud": [(86.0, .9), (101.6, .9)], "arrows": [(93.4, .45), (94.3, .4)], "flash": [(72.0, .7)]}


def tc(x: float) -> str:
    return f"{int(x // 3600)}:{int(x % 3600 // 60):02d}:{x % 60:05.2f}"


def captions(t0: float, out: Path) -> None:
    hdr = f"""[Script Info]\nScriptType: v4.00+\nPlayResX: {W}\nPlayResY: {H}\nWrapStyle: 0\n\n[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Noto Sans Telugu,50,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,3,2,2,160,160,70,1
Style: Brand,Noto Sans,34,&H0066D1FF,&H0066D1FF,&H00000000,&H8C000000,-1,0,0,0,100,100,0,0,3,8,0,9,40,40,40,1
Style: Tag,Noto Sans,24,&H80FFFFFF,&H80FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,1,0,7,40,40,40,1

[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"""
    end = SH.SAMPLE[-1][2] - t0
    ev = [f"Dialogue: 0,{tc(0)},{tc(end)},Brand,,0,0,0,,HKstories",
          f"Dialogue: 0,{tc(0)},{tc(end)},Tag,,0,0,0,,SAMPLE - preview, not for upload"]
    ev += [f"Dialogue: 1,{tc(a - t0)},{tc(b - t0 + .15)},Cap,,0,0,0,,{txt}" for a, b, txt in SH.SUBS]
    out.write_text(hdr + "\n".join(ev) + "\n", encoding="utf-8")


def synth(kind: str) -> np.ndarray:
    n = int(SR * 1.6); t = np.arange(n) / SR; rng = np.random.default_rng(len(kind))
    lp = lambda x, k: np.convolve(x, np.ones(k) / k, "same")  # noqa: E731
    if kind == "thud":
        y = np.sin(2 * np.pi * (70 - 25 * t) * t) * np.exp(-t * 9) + lp(rng.standard_normal(n), 40) * np.exp(-t * 14) * .6
    elif kind == "arrows":
        y = lp(rng.standard_normal(n), 8) * np.exp(-((t - .25) / .12) ** 2) * .9
    else:  # flash: low boom + shimmer
        y = np.sin(2 * np.pi * 48 * t) * np.exp(-t * 2.5) + np.sin(2 * np.pi * 1760 * t) * np.exp(-t * 4) * .15
    return y / (np.abs(y).max() + 1e-9)


def audio(t0: float, t1: float, out: Path) -> None:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(SRC), "-af", f"atrim={t0}:{t1},asetpts=N/SR/TB",
                          "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    v = np.frombuffer(raw, np.float32).astype(np.float64)
    n = len(v)
    bed = music.ambient(n / SR + 1, "mystery", seed=21, wash=False)[:n].mean(axis=1)
    bed *= 10 ** (-24 / 20) / (np.sqrt(np.mean(bed ** 2)) + 1e-9) * np.sqrt(np.mean(v ** 2))   # ~24 dB under the voice
    env = np.convolve(np.abs(v), np.ones(int(SR * .3)) / (SR * .3), "same")
    duck = 1 - .5 * np.clip(env / (env.max() * .25), 0, 1)                                      # dip further while speaking
    fx = np.zeros(n)
    for k, hits in SFX.items():
        y = synth(k)
        for at, g in hits:
            i = int((at - t0) * SR)
            seg = y[:max(0, min(len(y), n - i))]
            fx[i:i + len(seg)] += seg * g * 0.18 * np.abs(v).max()
    mix = v + bed * duck + fx * duck
    fade = np.ones(n); k = int(SR * .6); fade[:k] = np.linspace(0, 1, k); fade[-k:] = np.linspace(1, 0, k)
    music.write(out, np.stack([mix * fade] * 2, 1).astype(np.float32), "ep2 sample mix")


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("-o", default=str(ROOT / "output/HKstories-ep2-yaksha-SAMPLE-lake.mp4"))
    a = ap.parse_args()
    out = Path(a.o); wd = out.parent / (out.stem + "_work"); wd.mkdir(parents=True, exist_ok=True)
    t0, t1 = SH.SAMPLE[0][1], SH.SAMPLE[-1][2]
    clips = []
    for sid, s, e, _p, _seed, move, _fx in SH.SAMPLE:
        c = wd / f"{sid}.mp4"
        if not c.exists():
            parallax.render(PD / "plates" / f"{sid}.png", c, duration=e - s + XF, w=W, h=H, move=move, strength=.06)
        clips.append((c, e - s))
    # dissolve chain; white flash into the "ఆగు!" shot
    fc, prev, off = [], "0:v", 0.0
    for i in range(1, len(clips)):
        off += clips[i - 1][1]
        tr = "fadewhite" if SH.SAMPLE[i][6] == "flash" else "fade"
        fc.append(f"[{prev}][{i}:v]xfade=transition={tr}:duration={XF}:offset={off - XF / 2:.3f}[x{i}]")
        prev = f"x{i}"
    ass = wd / "captions.ass"; captions(t0, ass)
    fc.append(f"[{prev}]vignette=PI/5,{LS.subs_filter(ass)},format=yuv420p[v]")
    vid = wd / "video.mp4"
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for c, _ in clips:
        cmd += ["-i", str(c)]
    cmd += ["-filter_complex", ";".join(fc), "-map", "[v]", "-t", f"{t1 - t0:.3f}", "-r", str(FPS),
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", str(vid)]
    subprocess.run(cmd, check=True)
    mix = wd / "mix.wav"; audio(t0, t1, mix)
    res = loudness.master(vid, mix, out)
    print(out, res)


if __name__ == "__main__":
    main()
