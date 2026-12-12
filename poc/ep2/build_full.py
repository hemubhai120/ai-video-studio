#!/usr/bin/env python3
"""Ep2 full video (16:9 master): scene illustrations -> 2.5D depth parallax clips -> dissolves on the measured
sentence boundaries -> title / captions / end card -> sound mix from the cinematic engine (cuesheet_full_sound/master.wav,
the narration itself is never edited, stretched or pitched) -> MP4 + SRT + sync report.

  python3 poc/ep2/gen_scenes.py && python3 poc/ep2/cues_full.py
  (cd ../cinematic-wt && python3 -m studio sound <data>/projects/ep2-yaksha-prashna/cinematic/cuesheet_full.json --qc)
  python3 poc/ep2/build_full.py [-o output/HKstories-ep2-yaksha-full.mp4] [--only s01,s02]  (--only: clips only)
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("HKSTORIES_DATA", str(ROOT / "data"))
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(Path(__file__).parent))
from studio import config  # noqa: E402
from studio.production import parallax  # noqa: E402
from lib import studio as LS  # noqa: E402
import scenes_full as SF  # noqa: E402

W, H, FPS, XF = 1920, 1080, 30, 0.5
PD = config.project_dir("ep2-yaksha-prashna")
SC = PD / "scenes"
MIX = PD / "cinematic/cuesheet_full_sound/master.wav"
FLASH = {"s17", "s46"}


def tc(x: float) -> str:
    return f"{int(x // 3600)}:{int(x % 3600 // 60):02d}:{x % 60:05.2f}"


def srt_tc(x: float) -> str:
    ms = int(round(x * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def captions(out: Path, end: float) -> None:
    hdr = f"""[Script Info]\nScriptType: v4.00+\nPlayResX: {W}\nPlayResY: {H}\nWrapStyle: 0\n\n[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Noto Sans Telugu,50,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,3,2,2,170,170,64,1
Style: Title,Noto Serif Telugu,150,&H0066D1FF,&H0066D1FF,&H00101010,&H96000000,-1,0,0,0,100,100,0,0,1,5,4,5,80,80,60,1
Style: Sub,Noto Serif Telugu,54,&H00FFFFFF,&H00FFFFFF,&H00101010,&H96000000,0,0,0,0,100,100,0,0,1,3,2,5,80,80,60,1
Style: Brand,Noto Sans,34,&H0066D1FF,&H0066D1FF,&H00000000,&H8C000000,-1,0,0,0,100,100,0,0,3,8,0,9,40,40,40,1
Style: Tag,Noto Sans,24,&H40FFFFFF,&H40FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,1,1,1,40,40,30,1

[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"""
    ev = [f"Dialogue: 0,{tc(6.0)},{tc(end)},Brand,,0,0,0,,HKstories",
          f"Dialogue: 2,{tc(0.3)},{tc(5.7)},Title,,0,0,0,,{{\\fad(600,500)\\pos({W // 2},{H // 2 - 60})}}యక్ష ప్రశ్నలు",
          f"Dialogue: 2,{tc(1.0)},{tc(5.7)},Sub,,0,0,0,,{{\\fad(600,500)\\pos({W // 2},{H // 2 + 85})}}మహాభారతం · అరణ్య పర్వం",
          f"Dialogue: 0,{tc(0.3)},{tc(5.7)},Tag,,0,0,0,,{{\\fad(400,400)}}Illustrations: AI-generated artwork (not real footage)",
          f"Dialogue: 2,{tc(273.0)},{tc(end)},Title,,0,0,0,,{{\\fad(500,800)\\pos({W // 2},{H // 2 - 40})}}HKstories"]
    subs = SF.SUBS[1:]                                         # line 1 = the title card
    ends = [min(b + .15, subs[i + 1][0] - .02) if i + 1 < len(subs) else b + .15 for i, (a, b, t) in enumerate(subs)]
    ev += [f"Dialogue: 1,{tc(a)},{tc(e)},Cap,,0,0,0,,{t}" for (a, b, t), e in zip(subs, ends)]   # never two lines at once
    out.write_text(hdr + "\n".join(ev) + "\n", encoding="utf-8")


def write_srt(out: Path) -> None:
    S = SF.SUBS
    ends = [min(b + .15, S[i + 1][0] - .02) if i + 1 < len(S) else b + .15 for i, (a, b, t) in enumerate(S)]
    out.write_text("\n".join(f"{i}\n{srt_tc(a)} --> {srt_tc(e)}\n{t}\n" for i, ((a, b, t), e) in enumerate(zip(S, ends), 1)),
                   encoding="utf-8")


def clip(shot, wd: Path) -> Path:
    sid, s, e, *_r = shot
    move = shot[6]
    c = wd / f"{sid}.mp4"
    if not c.exists():
        parallax.render(SC / f"{sid}.png", c, duration=e - s + XF, w=W, h=H, move=move, strength=.05)
    return c


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", default=str(ROOT / "output/HKstories-ep2-yaksha-full.mp4"))
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    out = Path(a.o); wd = out.parent / (out.stem + "_work"); wd.mkdir(parents=True, exist_ok=True)
    only = set(filter(None, a.only.split(",")))
    clips = [(clip(s, wd), s[2] - s[1]) for s in SF.SHOTS if not only or s[0] in only]
    if only:
        return
    end = SF.SHOTS[-1][2]
    fc, prev, off = [], "0:v", 0.0
    for i in range(1, len(clips)):
        off += clips[i - 1][1]
        tr = "fadewhite" if SF.SHOTS[i][0] in FLASH else "fade"
        fc.append(f"[{prev}][{i}:v]xfade=transition={tr}:duration={XF}:offset={off - XF / 2:.3f}[x{i}]")
        prev = f"x{i}"
    ass = wd / "captions.ass"; captions(ass, end)
    fc.append(f"[{prev}]vignette=PI/5,{LS.subs_filter(ass)},fade=t=in:st=0:d=0.8,fade=t=out:st={end - 1.6:.2f}:d=1.6,format=yuv420p[v]")
    script = wd / "graph.txt"; script.write_text(";".join(fc))
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for c, _ in clips:
        cmd += ["-i", str(c)]
    cmd += ["-i", str(MIX), "-filter_complex_script", str(script), "-map", "[v]", "-map", f"{len(clips)}:a",
            "-af", f"apad,atrim=0:{end:.3f},afade=t=out:st={end - 1.6:.2f}:d=1.6", "-t", f"{end:.3f}", "-r", str(FPS),
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-profile:v", "high", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True)
    write_srt(out.with_suffix(".te.srt"))
    (wd / "shots.json").write_text(json.dumps([{"id": s[0], "t0": s[1], "t1": s[2], "who": s[3], "move": s[6]}
                                               for s in SF.SHOTS], indent=1))
    print(out)


if __name__ == "__main__":
    main()
