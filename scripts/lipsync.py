#!/usr/bin/env python3
"""Mouth shapes from narration with Rhubarb Lip Sync (MIT; dependencies Boost/BSD/CMU-BSD).

Rhubarb is a free command-line tool (Windows, macOS, Linux). It is NOT bundled in this repository:
put the official release folder into <data root>/tools/ (e.g. tools/Rhubarb-Lip-Sync-1.13.0-Windows/
with rhubarb.exe) or point HKSTORIES_RHUBARB at the executable. The "phonetic" recogniser is used:
it is language-independent, so it works on Telugu narration (no dialog text needed).

Output: [[time_s, shape], ...] with Rhubarb's shapes A–H and X (rest), shifted by --offset
(the time the narration starts in the clip).

  python3 scripts/lipsync.py voice.wav --offset 0.3 -o mouth.json
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SHAPES = set("ABCDEFGHX")


def find_rhubarb() -> Path | None:
    env = os.environ.get("HKSTORIES_RHUBARB")
    if env and Path(env).is_file():
        return Path(env)
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from studio import config
        tools = config.data_root() / "tools"
    except Exception:  # noqa: BLE001 - Phase 1 use without the studio package
        tools = Path(__file__).resolve().parents[1] / "data" / "tools"
    exe = "rhubarb.exe" if os.name == "nt" else "rhubarb"
    for p in sorted(tools.glob(f"*hubarb*/{exe}")) if tools.exists() else []:
        return p
    w = shutil.which("rhubarb")
    return Path(w) if w else None


def parse(data: dict, offset: float = 0.0) -> list[list]:
    """Rhubarb JSON -> [[t, shape]] (sorted, shifted, only known shapes)."""
    out = []
    for c in data.get("mouthCues", []):
        if c.get("value") in SHAPES:
            out.append([round(float(c["start"]) + offset, 3), c["value"]])
    out.sort(key=lambda x: x[0])
    return out


def mouth_cues(wav: Path, offset: float = 0.0, exe: Path | None = None) -> list[list]:
    exe = exe or find_rhubarb()
    if not exe:
        raise SystemExit("Rhubarb Lip Sync not found: extract the official release into <data root>/tools/ "
                         "or set HKSTORIES_RHUBARB (see scripts/lipsync.py)")
    with tempfile.TemporaryDirectory() as td:
        # decode to plain 16-bit PCM first: some WAV headers (wrong byte rate) confuse seeking tools
        pcm = Path(td) / "in.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(pcm)],
                       check=True)
        out = Path(td) / "lip.json"
        subprocess.run([str(exe), "-r", "phonetic", "-f", "json", "-q", str(pcm), "-o", str(out)], check=True)
        data = json.loads(out.read_text(encoding="utf-8"))
    if float(data.get("metadata", {}).get("duration", 0) or 0) <= 0:
        raise SystemExit(f"Rhubarb read no audio from {wav}")
    return parse(data, offset)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("wav", type=Path)
    ap.add_argument("--offset", type=float, default=0.0, help="narration start time in the clip (s)")
    ap.add_argument("-o", "--out", type=Path)
    a = ap.parse_args()
    cues = mouth_cues(a.wav, a.offset)
    txt = json.dumps(cues)
    if a.out:
        a.out.write_text(txt, encoding="utf-8")
        print(f"[lipsync] {len(cues)} mouth cues -> {a.out}")
    else:
        print(txt)


if __name__ == "__main__":
    main()
