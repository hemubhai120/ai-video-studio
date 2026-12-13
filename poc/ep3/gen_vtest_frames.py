#!/usr/bin/env python3
"""Ep3 AI-video PoC: starting frames for the three image-to-video tests (Ep3 only).

Same art style and method as the Ep3 scenes (gen_scenes.py: SSD-1B + IP-Adapter Plus/Plus-Face from the approved
Ep3 references in refs.json). Two seeds per clip, for the user's approval BEFORE any video generation.

  python3 poc/ep3/gen_vtest_frames.py [ID ...]   -> <data>/projects/ep3-savitri/vtest/frames/<id>.png
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import gen_scenes as G  # noqa: E402

YAMA, SAVF, SAT = G.SF.YAMA, G.SF.SAVF, G.SF.SAT
# Two-person shots: the identity reference is applied to the whole image, so its scales are lowered
# (the second person is described by text). Masters are the approved Ep3 references.
G.REFS = dict(G.REFS)
G.REFS["yama2"] = G.REFS["yama"][:3] + [0.25, 0.40]
G.REFS["sat2"] = G.REFS["sat"][:3] + [0.20, 0.40]

SHOTS = [  # id, line, -, -, who, prompt, seed, -, -   (same tuple layout as scenes_full.SHOTS)
    # 1 Savitri follows Yamudu along the forest path
    ("v1a", "L26", 0, 1, "yama2", f"wide shot, {YAMA} walking ahead on a misty forest path, behind him {SAVF} following, both full body", 3101, "", ""),
    ("v1b", "L26", 0, 1, "yama2", f"wide shot, {YAMA} walking ahead on a misty forest path, behind him {SAVF} following, both full body", 3102, "", ""),
    # 2 Yamudu takes Satyavan's life force
    ("v2a", "L25", 0, 1, "yama", f"{YAMA} standing over a young man lying on the forest floor, a small glowing orb of light rising from his chest, golden rope of light", 3201, "", ""),
    ("v2b", "L25", 0, 1, "yama", f"{YAMA} standing over a young man lying on the forest floor, a small glowing orb of light rising from his chest, golden rope of light", 3202, "", ""),
    # 3 Satyavan wakes up beside Savitri
    ("v3a", "L43", 0, 1, "sat2", f"{SAT} lying with his head on the lap of a young woman in ochre red saree, eyes half open, moonlit forest", 3301, "", ""),
    ("v3b", "L43", 0, 1, "sat2", f"{SAT} lying with his head on the lap of a young woman in ochre red saree, eyes half open, moonlit forest", 3302, "", ""),
]
G.SF.SHOTS = SHOTS
G.OUT = G.PD / "vtest" / "frames"

if __name__ == "__main__":
    G.main()
