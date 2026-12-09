#!/usr/bin/env python3
"""Master the final 1080p MP4 for YouTube / Shorts.

  * scales/crops (or pads/blur-fills) to 1920x1080 or 1080x1920, 30 fps
  * H.264 High, CRF 18, yuv420p, +faststart; AAC 192k 48 kHz stereo
  * loudness-normalises to -14 LUFS (YouTube's playback target), -1 dBTP
  * optionally burns subtitles (.ass/.srt), adds a logo/watermark, and
    fades in from / out to black

Examples
--------
  python3 scripts/render_final.py output/with_music.mp4 -o output/final.mp4
  python3 scripts/render_final.py v.mp4 --format shorts --fit blur --subs subtitles/v.te.ass -o out.mp4
  python3 scripts/render_final.py v.mp4 --logo assets/images/logo.png --logo-pos tr -o out.mp4
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.studio import (AUDIO_ARGS, FINAL_VIDEO_ARGS, FPS, duration, ensure_parent, fit_filter,  # noqa: E402
                        has_audio, log, preset, probe, run, subs_filter)

POS = {"tl": "40:40", "tr": "W-w-40:40", "bl": "40:H-h-40", "br": "W-w-40:H-h-40"}


def render(src: str, out: str, fmt: str = "youtube", fit: str = "cover", subs: str | None = None,
           logo: str | None = None, logo_pos: str = "br", logo_width: float = 0.12,
           fade: float = 0.5, lufs: float = -14.0, crf: int | None = None) -> str:
    w, h = preset(fmt)
    d = duration(src)
    ensure_parent(out)
    vchain = f"[0:v]{fit_filter(w, h, fit)},fps={FPS}"
    if subs:
        vchain += f",{subs_filter(subs)}"
    if fade > 0:
        vchain += f",fade=t=in:d={fade},fade=t=out:st={max(d - fade, 0):.3f}:d={fade}"
    inputs = ["-i", src]
    if logo:
        inputs += ["-i", logo]
        vchain += (f"[base];[1:v]scale={int(w * logo_width)}:-1,format=rgba,colorchannelmixer=aa=0.85[lg];"
                   f"[base][lg]overlay={POS[logo_pos]}")
    graph = [vchain + ",format=yuv420p[v]"]
    maps = ["-map", "[v]"]
    if has_audio(src):
        a = f"[0:a]loudnorm=I={lufs}:TP=-1.0:LRA=11,aresample=48000"
        if fade > 0:
            a += f",afade=t=in:d={fade / 2},afade=t=out:st={max(d - fade, 0):.3f}:d={fade}"
        graph.append(a + "[a]")
        maps += ["-map", "[a]"]
    venc = list(FINAL_VIDEO_ARGS)
    if crf is not None:
        venc[venc.index("-crf") + 1] = str(crf)
    run(["ffmpeg", *inputs, "-filter_complex", ";".join(graph), *maps, *venc,
         *(AUDIO_ARGS if has_audio(src) else []), "-t", f"{d:.3f}", out])
    v = next(s for s in probe(out)["streams"] if s["codec_type"] == "video")
    log(f"final: {out} {v['width']}x{v['height']} {duration(out):.2f}s {v['codec_name']}")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input")
    ap.add_argument("-o", "--output", required=True)
    ap.add_argument("--format", default="youtube", help="youtube (1920x1080) | shorts (1080x1920) | square")
    ap.add_argument("--fit", default="cover", choices=["cover", "contain", "blur"])
    ap.add_argument("--subs", help=".ass or .srt to burn in")
    ap.add_argument("--logo")
    ap.add_argument("--logo-pos", default="br", choices=list(POS))
    ap.add_argument("--fade", type=float, default=0.5, help="fade in/out seconds (0 = off)")
    ap.add_argument("--lufs", type=float, default=-14.0)
    ap.add_argument("--crf", type=int)
    a = ap.parse_args()
    render(a.input, a.output, a.format, a.fit, a.subs, a.logo, a.logo_pos, fade=a.fade, lufs=a.lufs, crf=a.crf)


if __name__ == "__main__":
    main()
