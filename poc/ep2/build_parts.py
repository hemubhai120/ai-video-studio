#!/usr/bin/env python3
"""Ep2 in 3 vertical parts (Instagram Reels / Shorts, 1080x1920), cut at the story's cliffhangers.

Each part: the same shots and mix as the full video (output/HKstories-ep2-yaksha-full_work clips, cuesheet_full_sound
master), 16:9 picture centred over a blurred copy of itself, a small heading "యక్ష ప్రశ్నలు · పార్ట్ N" at the top,
Telugu captions under the picture, and an end card (Telugu text, flute bed) pointing to the full video on YouTube.
Parts are cut only at measured sentence boundaries; the narration itself is never edited.

  python3 poc/ep2/build_full.py            (clips + mix must exist)
  python3 poc/ep2/build_parts.py [--parts 1,2,3]
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent)); sys.path.insert(0, str(ROOT / "scripts"))
import build_full as BF  # noqa: E402
import scenes_full as SF  # noqa: E402
from lib import studio as LS  # noqa: E402

W, H, FW, FH, FY = 1080, 1920, 1080, 608, 640           # frame, foreground picture size and top
OUT = ROOT / "output"
WD = OUT / "HKstories-ep2-yaksha-full_work"
FLUTE = Path(BF.os.environ.get("CINEMATIC_WT", ROOT.parent / "cinematic-wt")) / "assets/music/ph_flute_peaceful.wav"
YT = ["పూర్తి వీడియో మా YouTube ఛానెల్", "HKstories లో ఉంది —"]
OUTRO = ROOT / "data/projects/ep2-yaksha-prashna/recordings/outro-1/source.wav"   # the user's outro voice-over
PARTS = {  # n: (start, end of narration, outro range in OUTRO: cut inside its measured pauses)
    1: (0.0, 111.72, (0.0, 16.95)),
    2: (111.72, 201.23, (17.25, 34.70)),
    3: (186.05, 277.37, (34.95, 42.83)),
}
PRE, POST = 0.45, 0.9                                        # gap before the outro voice, hold after it


def clean_video() -> Path:
    """The full shot chain (dissolves) without captions/title/labels, video only."""
    out = WD / "clean_16x9.mp4"
    if out.exists():
        return out
    clips = [(WD / f"{s[0]}.mp4", s[2] - s[1]) for s in SF.SHOTS]
    fc, prev, off = [], "0:v", 0.0
    for i in range(1, len(clips)):
        off += clips[i - 1][1]
        tr = "fadewhite" if SF.SHOTS[i][0] in BF.FLASH else "fade"
        fc.append(f"[{prev}][{i}:v]xfade=transition={tr}:duration={BF.XF}:offset={off - BF.XF / 2:.3f}[x{i}]")
        prev = f"x{i}"
    fc.append(f"[{prev}]vignette=PI/5,format=yuv420p[v]")
    g = WD / "clean_graph.txt"; g.write_text(";".join(fc))
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for c, _ in clips:
        cmd += ["-i", str(c)]
    cmd += ["-filter_complex_script", str(g), "-map", "[v]", "-t", f"{SF.SHOTS[-1][2]:.3f}", "-r", "30",
            "-c:v", "libx264", "-preset", "medium", "-crf", "14", "-pix_fmt", "yuv420p", str(out)]
    subprocess.run(cmd, check=True)
    return out


def tail_len(n: int) -> float:
    o0, o1 = PARTS[n][2]
    return PRE + (o1 - o0) + POST


def ass(n: int, a: float, b: float, path: Path) -> None:
    hdr = f"""[Script Info]\nScriptType: v4.00+\nPlayResX: {W}\nPlayResY: {H}\nWrapStyle: 0\n\n[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Head,Noto Serif Telugu,72,&H0066D1FF,&H0066D1FF,&H00101010,&H96000000,-1,0,0,0,100,100,0,0,1,4,3,8,40,40,330,1
Style: Part,Noto Sans Telugu,46,&H00FFFFFF,&H00FFFFFF,&H0000A5E6,&H0000A5E6,-1,0,0,0,100,100,0,0,3,14,0,8,40,40,450,1
Style: Cap,Noto Sans Telugu,54,&H00FFFFFF,&H00FFFFFF,&H00000000,&H78000000,-1,0,0,0,100,100,0,0,1,3,2,8,60,60,{FY + FH + 70},1
Style: End,Noto Sans Telugu,58,&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,3,2,5,60,60,0,1
Style: EndHi,Noto Sans Telugu,62,&H0066D1FF,&H0066D1FF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,3,2,5,60,60,0,1

[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"""
    tc = BF.tc
    end = b - a + tail_len(n)
    ev = [f"Dialogue: 2,{tc(0)},{tc(end)},Head,,0,0,0,,{{\\fad(500,0)}}యక్ష ప్రశ్నలు",
          f"Dialogue: 2,{tc(0)},{tc(end)},Part,,0,0,0,,{{\\fad(500,0)}}  పార్ట్ {n}  "]
    subs = [(s, e, t) for s, e, t in SF.SUBS if s >= a - 0.01 and s < b - 0.05 and not (s == 0.0)]
    for i, (s, e, t) in enumerate(subs):
        e2 = min(e + .15, subs[i + 1][0] - .02) if i + 1 < len(subs) else min(e + .15, b - a + a)
        ev.append(f"Dialogue: 1,{tc(s - a)},{tc(e2 - a)},Cap,,0,0,0,,{t}")
    path.write_text(hdr + "\n".join(ev) + "\n", encoding="utf-8")


def audio(n: int, a: float, b: float, path: Path) -> None:
    m, sr = sf.read(str(BF.MIX), dtype="float32", always_2d=True)
    seg = m[int(a * sr):int(b * sr)].copy()
    k = int(.06 * sr)
    if a > 0:
        seg[:k] *= np.linspace(0, 1, k)[:, None]
    k2 = int(.25 * sr)
    seg[-k2:] *= np.linspace(1, .55, k2)[:, None]           # the voice has ended here (sentence boundary)
    fl, fsr = sf.read(str(FLUTE), dtype="float32", always_2d=True)
    assert fsr == sr
    o0, o1 = PARTS[n][2]
    tail = tail_len(n)
    v = voice_part(o0, o1, sr)
    nar = seg[-int(10 * sr):].mean(axis=1)
    act = lambda x: np.sqrt(np.mean(x[np.abs(x) > 0.02] ** 2)) if (np.abs(x) > 0.02).any() else 1e-6  # noqa: E731
    v *= act(nar) / act(v)                                   # same speaking level as the story narration (gain only)
    n = int((tail + .1) * sr)
    fl = fl[:n] if len(fl) >= n else np.tile(fl, (n // len(fl) + 1, 1))[:n]
    fl *= act(v) * 10 ** (-24 / 20) / (np.sqrt((fl ** 2).mean()) + 1e-6)   # soft bed, ~24 dB under the voice
    fl *= np.concatenate([np.linspace(.55, 1, int(.5 * sr)), np.ones(n - int(.5 * sr) - int(1.5 * sr)),
                          np.linspace(1, 0, int(1.5 * sr))])[:, None]
    i0 = int(PRE * sr)
    fl[i0:i0 + len(v)] += v[:, None]
    out = np.concatenate([seg, fl])
    peak = np.abs(out).max()
    if peak > 0.89:
        out *= 0.89 / peak
    sf.write(str(path), out, sr, subtype="PCM_24")


def voice_part(o0: float, o1: float, sr: int) -> np.ndarray:
    """The outro section, resampled to the mix rate only (no edit, stretch or pitch change); 20 ms edge fades."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(OUTRO), "-af", f"atrim={o0}:{o1}", "-ac", "1",
                          "-ar", str(sr), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    v = np.frombuffer(raw, np.float32).copy()
    k = int(.02 * sr)
    v[:k] *= np.linspace(0, 1, k); v[-k:] *= np.linspace(1, 0, k)
    return v


def part(n: int, clean: Path) -> Path:
    a, b, _o = PARTS[n]
    TAIL = tail_len(n)
    out = OUT / f"HKstories-ep2-yaksha-part{n}.mp4"
    sa = WD / f"part{n}.ass"; ass(n, a, b, sa)
    wav = WD / f"part{n}.wav"; audio(n, a, b, wav)
    dur = b - a + TAIL
    fc = (f"[0:v]trim=start={a:.3f}:end={min(b + TAIL, SF.SHOTS[-1][2]):.3f},setpts=PTS-STARTPTS,"
          f"tpad=stop_mode=clone:stop_duration={TAIL},split[p][q];"
          f"[p]scale=-2:{H},crop={W}:{H},gblur=sigma=38,eq=brightness=-0.12:saturation=0.85[bg];"
          f"[q]scale={FW}:{FH}[fg];[bg][fg]overlay=0:{FY},"
          f"{LS.subs_filter(sa)},fade=t=in:st=0:d=0.4,fade=t=out:st={dur - .8:.2f}:d=0.8,format=yuv420p[v]")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(clean), "-i", str(wav), "-filter_complex", fc,
                    "-map", "[v]", "-map", "1:a", "-t", f"{dur:.3f}", "-r", "30", "-c:v", "libx264", "-preset", "medium",
                    "-crf", "18", "-profile:v", "high", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                    "-ar", "48000", "-movflags", "+faststart", str(out)], check=True)
    level(out)
    print(out, f"{dur:.1f}s")
    return out


def level(out: Path, target: float = -14.0) -> None:
    """Calm parts measure below -14 LUFS: gain + true-peak limiter on the audio only (video copied)."""
    import re
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(out), "-vn", "-af", "loudnorm=print_format=summary",
                        "-f", "null", "-"], capture_output=True, text=True).stderr
    g = target - float(re.search(r"Input Integrated:\s+(-?[\d.]+)", r).group(1))
    if abs(g) < 0.5:
        return
    tmp = out.with_name("tmp_" + out.name)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-c:v", "copy", "-af",
                    f"volume={g:.2f}dB,alimiter=limit=0.80:attack=2:release=60:level=disabled", "-c:a", "aac",
                    "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(tmp)], check=True)
    tmp.replace(out)


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--parts", default="1,2,3")
    a = ap.parse_args()
    clean = clean_video()
    for n in map(int, a.parts.split(",")):
        part(n, clean)


if __name__ == "__main__":
    main()
