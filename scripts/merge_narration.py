#!/usr/bin/env python3
"""Merge a narration / voice-over track with a video.

Length-mismatch strategies (--fit):
  extend-video  (default) freeze the last frame until the narration ends
  trim          cut everything to the shorter of the two
  video         keep video length; pad narration with silence / cut it
  loop-video    loop the video until the narration ends
  stretch-video speed the video up/down so it lasts exactly as long as the narration

Examples
--------
  python3 scripts/merge_narration.py output/visual.mp4 assets/audio/voice.wav -o output/narrated.mp4
  python3 scripts/merge_narration.py v.mp4 voice.mp3 --delay 1.5 --fit video -o out.mp4
  # keep the clip's own sound quietly under the voice
  python3 scripts/merge_narration.py v.mp4 voice.wav --keep-original 0.2 -o out.mp4
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.studio import (AUDIO_ARGS, FPS, INTERMEDIATE_VIDEO_ARGS, duration, ensure_parent,  # noqa: E402
                        has_audio, log, run)


def merge(video: str, narration: str, out: str, fit: str = "extend-video", delay: float = 0.0,
          tail: float = 0.5, volume: float = 1.0, keep_original: float = 0.0) -> str:
    vd, ad = duration(video), duration(narration) + delay
    ensure_parent(out)
    target = {"extend-video": max(vd, ad + tail), "trim": min(vd, ad), "video": vd,
              "loop-video": ad + tail, "stretch-video": ad + tail}[fit]
    vin = ["-i", video]
    vf = f"fps={FPS},format=yuv420p"
    if fit == "extend-video" and target > vd:
        vf += f",tpad=stop_mode=clone:stop_duration={target - vd + 0.1:.3f}"
    elif fit == "loop-video":
        vin = ["-stream_loop", "-1", "-i", video]
    elif fit == "stretch-video":
        vf = f"setpts=PTS*{target / vd:.6f}," + vf
    ms = int(delay * 1000)
    a_narr = f"[1:a]adelay={ms}|{ms},volume={volume},apad[narr]"
    if keep_original > 0 and has_audio(video):
        graph = f"{a_narr};[0:a]volume={keep_original}[orig];[narr][orig]amix=inputs=2:normalize=0:duration=first[aout]"
    else:
        graph = a_narr.replace("[narr]", "[aout]")
    graph = f"[0:v]{vf}[vout];" + graph
    run(["ffmpeg", *vin, "-i", narration, "-filter_complex", graph, "-map", "[vout]", "-map", "[aout]",
         "-t", f"{target:.3f}", *INTERMEDIATE_VIDEO_ARGS, *AUDIO_ARGS, out])
    log(f"wrote {out} ({duration(out):.2f}s; video {vd:.2f}s, narration {ad:.2f}s, fit={fit})")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("narration")
    ap.add_argument("-o", "--output", required=True)
    ap.add_argument("--fit", default="extend-video",
                    choices=["extend-video", "trim", "video", "loop-video", "stretch-video"])
    ap.add_argument("--delay", type=float, default=0.0, help="start narration N seconds in")
    ap.add_argument("--tail", type=float, default=0.5, help="seconds of picture after narration ends")
    ap.add_argument("--volume", type=float, default=1.0, help="narration gain (1.0 = unchanged)")
    ap.add_argument("--keep-original", type=float, default=0.0, metavar="VOL",
                    help="mix the video's own audio at this volume (0 = drop it)")
    a = ap.parse_args()
    merge(a.video, a.narration, a.output, a.fit, a.delay, a.tail, a.volume, a.keep_original)


if __name__ == "__main__":
    main()
