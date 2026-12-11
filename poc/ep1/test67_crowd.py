#!/usr/bin/env python3
"""Ep1 scene 7b assets: Krishna's companions (Yadavas) who waited 12 days and went back to Dwaraka
(Bhagavata 10.56). Local SSD-1B, offline, one job, RAM-checked. Same style/negative as test67_assets.py.

  python3 poc/ep1/test67_crowd.py
Output: <data>/projects/ep1-jambavan-krishna/test67/{chars,plates}/*.png (+ .meta.json)
"""
from __future__ import annotations

import time

import test67_assets as A
from test67_assets import NEG, NEG_PLATE, SPEC, STYLE, config, images, runtime

MAN = ("ancient Indian Yadava {who}, {dress}, walking away from the viewer seen from behind, head bowed in sorrow, "
       "full body, single person, plain light grey background, " + SPEC["sheet_style"])
NEG_FIG = NEG + ", multiple people, two people, face to viewer, bear"
JOBS = [
    ("yadava_1", "chars", MAN.format(who="soldier", dress="white dhoti, red sash, turban, carrying a spear"), NEG_FIG, 151),
    ("yadava_2", "chars", MAN.format(who="nobleman", dress="yellow dhoti, gold armlets, shawl over shoulders"), NEG_FIG, 152),
    ("yadava_3", "chars", MAN.format(who="soldier", dress="saffron dhoti, leather belt, carrying a burnt-out torch"), NEG_FIG, 153),
    ("yadava_4", "chars", MAN.format(who="elder", dress="white dhoti and white shawl, walking staff"), NEG_FIG, 154),
    ("dwaraka_road", "plates", "rocky mountain road at dusk winding down toward a distant golden city of towers on the sea "
     "shore, dark cave mouth at the left edge, long shadows, empty, " + STYLE, NEG_PLATE, 161),
]


def main() -> None:
    out = config.project_dir(A.SLUG) / "test67"
    with runtime.JobLock("ep1 test67 crowd"):
        for jid, folder, prompt, neg, seed in JOBS:
            ok, av = runtime.wait_for_memory(7.0, wait_s=120)
            if not ok:
                raise SystemExit(f"[ep1] only {av:.1f} GB RAM free; stopping safely")
            t = time.time()
            meta = images.generate(prompt, out / folder / f"{jid}.png", model=SPEC["model"], negative=neg,
                                   seed=seed, width=768, height=1344, steps=24, cfg=6.5, style=False)
            print(f"[ep1] {folder}/{jid}: {'cache' if meta['cache_hit'] else f'{time.time() - t:.0f}s'}", flush=True)
    print("[ep1] CROWD DONE", flush=True)


if __name__ == "__main__":
    main()
