#!/usr/bin/env python3
"""Add background music (looped, faded, auto-ducked under speech) and timed
sound effects to a video.

Examples
--------
  python3 scripts/add_music.py output/narrated.mp4 --music assets/music/flute.mp3 -o output/with_music.mp4
  # quieter music, no ducking, a whoosh at 4.0 s and a bell at 9.5 s
  python3 scripts/add_music.py v.mp4 --music m.mp3 --music-volume 0.12 --no-duck \
      --sfx assets/sfx/whoosh.wav@4.0 --sfx assets/sfx/bell.wav@9.5:0.8 -o out.mp4

Ducking uses ffmpeg's sidechaincompress: music drops automatically while the
voice is speaking and comes back up in pauses.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.studio import AUDIO_ARGS, duration, ensure_parent, has_audio, log, run  # noqa: E402


def parse_sfx(spec: str) -> tuple[str, float, float]:
    """file@time[:volume]"""
    path, _, rest = spec.rpartition("@")
    t, _, vol = rest.partition(":")
    return path, float(t), float(vol or 1.0)


def add_music(video: str, out: str, music: str | None = None, music_volume: float = 0.18,
              duck: bool = True, fade_in: float = 1.5, fade_out: float = 2.5,
              music_start: float = 0.0, sfx: list[str] | None = None) -> str:
    vd = duration(video)
    ensure_parent(out)
    inputs, parts, mix = ["-i", video], [], []
    idx = 1
    voice = has_audio(video)
    if voice:
        parts.append("[0:a]aformat=sample_rates=48000:channel_layouts=stereo,asplit=2[voice][sc]")
        mix.append("[voice]")
    if music:
        inputs += ["-stream_loop", "-1", "-i", music]
        chain = (f"[{idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=start={music_start},"
                 f"asetpts=PTS-STARTPTS,atrim=0:{vd:.3f},volume={music_volume},"
                 f"afade=t=in:d={fade_in},afade=t=out:st={max(vd - fade_out, 0):.3f}:d={fade_out}")
        if duck and voice:
            parts.append(chain + "[mraw]")
            parts.append("[mraw][sc]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[music]")
        else:
            parts.append(chain + "[music]")
            if voice:
                parts.append("[sc]anullsink")
        mix.append("[music]")
        idx += 1
    elif voice:
        parts.append("[sc]anullsink")
    for i, spec in enumerate(sfx or []):
        path, t, vol = parse_sfx(spec)
        inputs += ["-i", path]
        ms = int(t * 1000)
        parts.append(f"[{idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,"
                     f"volume={vol},adelay={ms}|{ms}[sfx{i}]")
        mix.append(f"[sfx{i}]")
        idx += 1
    if not mix:
        raise SystemExit("nothing to mix: video has no audio and no --music/--sfx given")
    parts.append(f"{''.join(mix)}amix=inputs={len(mix)}:normalize=0:duration=longest,"
                 f"atrim=0:{vd:.3f},alimiter=limit=0.95[aout]")
    run(["ffmpeg", *inputs, "-filter_complex", ";".join(parts), "-map", "0:v", "-map", "[aout]",
         "-c:v", "copy", *AUDIO_ARGS, "-t", f"{vd:.3f}", out])
    log(f"wrote {out} ({duration(out):.2f}s)")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("-o", "--output", required=True)
    ap.add_argument("--music")
    ap.add_argument("--music-volume", type=float, default=0.18)
    ap.add_argument("--music-start", type=float, default=0.0, help="skip into the music track (s)")
    ap.add_argument("--no-duck", action="store_true", help="disable ducking under the voice")
    ap.add_argument("--fade-in", type=float, default=1.5)
    ap.add_argument("--fade-out", type=float, default=2.5)
    ap.add_argument("--sfx", action="append", default=[], help="file@seconds[:volume], repeatable")
    a = ap.parse_args()
    add_music(a.video, a.output, a.music, a.music_volume, not a.no_duck, a.fade_in, a.fade_out,
              a.music_start, a.sfx)


if __name__ == "__main__":
    main()
