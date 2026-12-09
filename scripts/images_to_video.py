#!/usr/bin/env python3
"""Combine images (and/or video clips) into one video with Ken Burns motion
and transitions between scenes.

Examples
--------
  # 4 s per image, 16:9, crossfades
  python3 scripts/images_to_video.py assets/images/*.jpg -o output/slideshow.mp4

  # YouTube Shorts, 3 s per image, slide transitions, alternating motion
  python3 scripts/images_to_video.py img1.png img2.png --format shorts \
      --duration 3 --transition slideleft --motion auto -o output/short.mp4

  # From a scenes file (see templates/projects/*.json, key "scenes")
  python3 scripts/images_to_video.py --scenes projects/demo/project.json -o output/demo_visual.mp4

Scene fields: image | video, duration (s), motion (zoom-in, zoom-out, pan-left,
pan-right, pan-up, pan-down, none, auto), transition (xfade name, e.g. fade,
dissolve, fadeblack, fadewhite, wipeleft, slideleft, circleopen, radial,
smoothleft, pixelize, none), transition_duration (s), fit (cover|contain|blur).
"""
from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.studio import (FPS, INTERMEDIATE_VIDEO_ARGS, FINAL_VIDEO_ARGS, duration,  # noqa: E402
                        ensure_parent, fit_filter, load_json, log, preset, require, run)

MOTIONS = ["zoom-in", "zoom-out", "pan-right", "pan-left", "pan-up", "pan-down"]
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}


def motion_filter(motion: str, w: int, h: int, frames: int, zoom: float) -> str:
    """zoompan expression for a Ken Burns move. The source is pre-scaled to 2x
    the output size so sub-pixel motion stays smooth (no jitter)."""
    n = max(frames - 1, 1)
    p = f"(on/{n})"                       # progress 0 -> 1
    cx, cy = "(iw-iw/zoom)/2", "(ih-ih/zoom)/2"
    if motion == "zoom-in":
        z, x, y = f"1+{zoom - 1}*{p}", cx, cy
    elif motion == "zoom-out":
        z, x, y = f"{zoom}-{zoom - 1}*{p}", cx, cy
    elif motion == "pan-right":
        z, x, y = f"{zoom}", f"(iw-iw/zoom)*{p}", cy
    elif motion == "pan-left":
        z, x, y = f"{zoom}", f"(iw-iw/zoom)*(1-{p})", cy
    elif motion == "pan-down":
        z, x, y = f"{zoom}", cx, f"(ih-ih/zoom)*{p}"
    elif motion == "pan-up":
        z, x, y = f"{zoom}", cx, f"(ih-ih/zoom)*(1-{p})"
    else:  # none
        z, x, y = "1", "0", "0"
    return (f"zoompan=z='{z}':x='{x}':y='{y}':d={frames}:s={w}x{h}:fps={FPS}")


def render_scene_clip(scene: dict, idx: int, length: float, w: int, h: int,
                      tmp: Path, default_fit: str, zoom: float) -> Path:
    out = tmp / f"scene_{idx:03d}.mp4"
    frames = max(int(round(length * FPS)), 1)
    fit = scene.get("fit", default_fit)
    if scene.get("image"):
        motion = scene.get("motion", "auto")
        if motion == "auto":
            motion = MOTIONS[idx % len(MOTIONS)]
        # Pre-scale to 2x so zoompan has resolution headroom.
        vf = (f"{fit_filter(w * 2, h * 2, fit)},"
              f"{motion_filter(motion, w, h, frames, zoom)},format=yuv420p")
        run(["ffmpeg", "-i", scene["image"], "-filter_complex", vf,
             "-frames:v", frames, "-r", FPS, *INTERMEDIATE_VIDEO_ARGS, "-an", out])
    elif scene.get("video"):
        start = float(scene.get("start", 0))
        src_len = duration(scene["video"]) - start
        vf = f"{fit_filter(w, h, fit)},fps={FPS},format=yuv420p"
        if src_len < length:  # freeze last frame to fill the scene
            vf += f",tpad=stop_mode=clone:stop_duration={length - src_len + 0.1:.3f}"
        run(["ffmpeg", "-ss", start, "-i", scene["video"], "-filter_complex", vf,
             "-frames:v", frames, *INTERMEDIATE_VIDEO_ARGS, "-an", out])
    elif scene.get("color"):
        run(["ffmpeg", "-f", "lavfi", "-i",
             f"color=c={scene['color']}:s={w}x{h}:r={FPS}:d={length:.3f}",
             "-frames:v", frames, *INTERMEDIATE_VIDEO_ARGS, out])
    else:
        raise SystemExit(f"Scene {idx} needs 'image', 'video' or 'color': {scene}")
    return out


def build(scenes: list[dict], output: Path, fmt: str, default_transition: str,
          default_tdur: float, default_fit: str, zoom: float, final: bool) -> Path:
    require("ffmpeg")
    w, h = preset(fmt)
    n = len(scenes)
    if n == 0:
        raise SystemExit("No scenes/images given.")
    # Transition i joins scene i and i+1. Each scene except the last is rendered
    # with extra length = transition duration, so total length == sum(durations).
    trans, tdurs = [], []
    for i, s in enumerate(scenes[:-1]):
        t = s.get("transition", default_transition)
        td = float(s.get("transition_duration", default_tdur)) if t != "none" else 0.0
        td = min(td, float(s["duration"]) * 0.5, float(scenes[i + 1]["duration"]) * 0.5)
        trans.append(t)
        tdurs.append(td)

    with tempfile.TemporaryDirectory(prefix="studio_") as td_:
        tmp = Path(td_)
        clips = []
        for i, s in enumerate(scenes):
            length = float(s["duration"]) + (tdurs[i] if i < n - 1 else 0.0)
            log(f"scene {i + 1}/{n}: {s.get('image') or s.get('video') or s.get('color')} ({length:.2f}s)")
            clips.append(render_scene_clip(s, i, length, w, h, tmp, default_fit, zoom))

        ensure_parent(output)
        enc = FINAL_VIDEO_ARGS if final else INTERMEDIATE_VIDEO_ARGS
        if n == 1:
            run(["ffmpeg", "-i", clips[0], *enc, "-an", output])
            return output

        inputs, graph, prev, offset = [], [], "[0:v]", 0.0
        for c in clips:
            inputs += ["-i", c]
        for i in range(n - 1):
            offset += float(scenes[i]["duration"])
            label = f"[v{i + 1}]"
            if trans[i] == "none" or tdurs[i] <= 0:
                # hard cut: trim the padded clip and concat
                graph.append(f"{prev}trim=0:{offset:.3f},setpts=PTS-STARTPTS[a{i}];"
                             f"[{i + 1}:v]setpts=PTS-STARTPTS[b{i}];[a{i}][b{i}]concat=n=2:v=1:a=0{label}")
            else:
                graph.append(f"{prev}[{i + 1}:v]xfade=transition={trans[i]}:"
                             f"duration={tdurs[i]:.3f}:offset={offset - 0:.3f}{label}")
            prev = label
        graph.append(f"{prev}format=yuv420p[vout]")
        run(["ffmpeg", *inputs, "-filter_complex", ";".join(graph), "-map", "[vout]",
             "-r", FPS, *enc, "-an", output])
    log(f"wrote {output} ({duration(output):.2f}s, {w}x{h})")
    return output


def scenes_from_args(args) -> list[dict]:
    if args.scenes:
        data = load_json(args.scenes)
        base = Path(args.scenes).parent
        scenes = data["scenes"] if isinstance(data, dict) else data
        out = []
        for s in scenes:
            s = dict(s)
            for k in ("image", "video"):
                if s.get(k) and not Path(s[k]).is_absolute():
                    cand = base / s[k]
                    s[k] = str(cand if cand.exists() else Path(s[k]))
            s.setdefault("duration", args.duration)
            out.append(s)
        return out
    scenes = []
    for p in args.inputs:
        key = "image" if Path(p).suffix.lower() in IMAGE_EXT else "video"
        scenes.append({key: p, "duration": args.duration, "motion": args.motion})
    return scenes


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("inputs", nargs="*", help="image or video files, in order")
    ap.add_argument("--scenes", help="JSON file with a 'scenes' list")
    ap.add_argument("-o", "--output", required=True)
    ap.add_argument("--format", default="youtube", help="youtube | shorts | square")
    ap.add_argument("--duration", type=float, default=4.0, help="seconds per image (default 4)")
    ap.add_argument("--motion", default="auto", help="Ken Burns motion (default auto = alternate)")
    ap.add_argument("--transition", default="fade", help="xfade transition (default fade)")
    ap.add_argument("--transition-duration", type=float, default=0.8)
    ap.add_argument("--fit", default="cover", choices=["cover", "contain", "blur"])
    ap.add_argument("--zoom", type=float, default=1.15, help="max Ken Burns zoom (default 1.15)")
    ap.add_argument("--final", action="store_true", help="use final-quality encoder settings")
    args = ap.parse_args()
    build(scenes_from_args(args), Path(args.output), args.format, args.transition,
          args.transition_duration, args.fit, args.zoom, args.final)


if __name__ == "__main__":
    main()
