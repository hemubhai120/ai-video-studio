#!/usr/bin/env python3
"""Put the Ep1 project (storyboard + claims: text only, no media) into this computer's data root, so the
browser studio (`python -m studio ui`) lists it for the "One full voiceover" check.

  python poc/ep1/setup_voice_check.py
Never overwrites: if <data root>/projects/ep1-jambavan-krishna already exists, nothing is changed.
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from studio import config  # noqa: E402

SRC = Path(__file__).parent / "voice_project"
SLUG = "ep1-jambavan-krishna"


def main() -> None:
    dst = config.sub("projects") / SLUG
    if (dst / "storyboard.json").exists():
        print(f"[ep1] already there, not changed: {dst}")
        return
    dst.mkdir(parents=True, exist_ok=True)
    for f in ("storyboard.json", "claims.json"):
        shutil.copy2(SRC / f, dst / f)
    print(f"[ep1] project ready: {dst}\n      now run:  python -m studio ui   (then open http://127.0.0.1:8765)")


if __name__ == "__main__":
    main()
