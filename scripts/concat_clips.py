#!/usr/bin/env python3
"""Join video clips (with their audio) using transitions and audio crossfades.

Clips of any size/fps are normalised to the chosen format first.

Examples
--------
  python3 scripts/concat_clips.py intro.mp4 ep1.mp4 outro.mp4 -o output/joined.mp4
  python3 scripts/concat_clips.py a.mp4 b.mp4 --transition fadeblack --transition-duration 1 -o out.mp4
  python3 scripts/concat_clips.py a.mp4 b.mp4 --transition none -o out.mp4      # hard cuts
  python3 scripts/concat_clips.py --list-transitions

Popular transitions: fade, fadeblack, fadewhite, dissolve, wipeleft, wiperight,
slideleft, slideup, smoothleft, circleopen, circleclose, radial, pixelize,
zoomin, hblur, distance, squeezeh.
"""
from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.studio import (AUDIO_ARGS, FPS, INTERMEDIATE_VIDEO_ARGS, duration, ensure_parent,  # noqa: E402
                        fit_filter, has_audio, log, preset, run)

TRANSITIONS = ("fade wipeleft wiperight wipeup wipedown slideleft slideright slideup slidedown "
               "circlecrop rectcrop distance fadeblack fadewhite radial smoothleft smoothright "
               "smoothup smoothdown circleopen circleclose vertopen vertclose horzopen horzclose "
               "dissolve pixelize diagtl diagtr diagbl diagbr hlslice hrslice vuslice vdslice "
               "hblur fadegrays wipetl wipetr wipebl wipebr squeezeh squeezev zoomin").split()


def normalise(src: str, dst: Path, w: int, h: int, fit: str) -> Path:
    vf = f"{fit_filter(w, h, fit)},fps={FPS},format=yuv420p"
    if has_audio(src):
        run(["ffmpeg", "-i", src, "-vf", vf, *INTERMEDIATE_VIDEO_ARGS, *AUDIO_ARGS, dst])
    else:  # add silent track so audio crossfades line up
        run(["ffmpeg", "-i", src, "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-vf", vf,
             "-map", "0:v", "-map", "1:a", "-shortest", *INTERMEDIATE_VIDEO_ARGS, *AUDIO_ARGS, dst])
    return dst


def concat(clips: list[str], out: str, fmt: str = "youtube", transition: str = "fade",
           tdur: float = 0.8, fit: str = "cover") -> str:
    w, h = preset(fmt)
    ensure_parent(out)
    with tempfile.TemporaryDirectory(prefix="studio_cc_") as td:
        norm = [normalise(c, Path(td) / f"c{i:03d}.mp4", w, h, fit) for i, c in enumerate(clips)]
        durs = [duration(c) for c in norm]
        inputs = sum((["-i", str(c)] for c in norm), [])
        if transition == "none" or len(norm) == 1:
            n = len(norm)
            graph = "".join(f"[{i}:v][{i}:a]" for i in range(n)) + f"concat=n={n}:v=1:a=1[v][a]"
        else:
            parts, pv, pa, acc = [], "[0:v]", "[0:a]", durs[0]
            for i in range(1, len(norm)):
                t = min(tdur, durs[i - 1] / 2, durs[i] / 2)
                parts.append(f"{pv}[{i}:v]xfade=transition={transition}:duration={t:.3f}:offset={acc - t:.3f}[v{i}]")
                parts.append(f"{pa}[{i}:a]acrossfade=d={t:.3f}[a{i}]")
                pv, pa = f"[v{i}]", f"[a{i}]"
                acc += durs[i] - t
            graph = ";".join(parts) + f";{pv}format=yuv420p[v];{pa}anull[a]"
        run(["ffmpeg", *inputs, "-filter_complex", graph, "-map", "[v]", "-map", "[a]",
             *INTERMEDIATE_VIDEO_ARGS, *AUDIO_ARGS, out])
    log(f"wrote {out} ({duration(out):.2f}s)")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("clips", nargs="*")
    ap.add_argument("-o", "--output")
    ap.add_argument("--format", default="youtube")
    ap.add_argument("--transition", default="fade")
    ap.add_argument("--transition-duration", type=float, default=0.8)
    ap.add_argument("--fit", default="cover", choices=["cover", "contain", "blur"])
    ap.add_argument("--list-transitions", action="store_true")
    a = ap.parse_args()
    if a.list_transitions:
        print("\n".join(TRANSITIONS + ["none"]))
        return
    if not a.clips or not a.output:
        ap.error("give clips and -o")
    concat(a.clips, a.output, a.format, a.transition, a.transition_duration, a.fit)


if __name__ == "__main__":
    main()
