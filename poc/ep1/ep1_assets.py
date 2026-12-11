#!/usr/bin/env python3
"""Ep1 full episode: stills for scenes 1-5 and 8-11 (local SSD-1B, offline, one job, RAM-checked).
Same style, negative prompts and identity locks as test67_assets.py / characters.json / plan_data.MINOR.
Scenes 6-7 reuse the test67 stills. Output: <data>/projects/ep1-jambavan-krishna/full/{plates,chars}/*.png

  python3 poc/ep1/ep1_assets.py
"""
from __future__ import annotations

import time

import test67_assets as A
from test67_assets import NEG, NEG_PLATE, SPEC, STYLE, config, images, runtime

import plan_data as P

C = SPEC["characters"]
GREY = "full body, single person, plain light grey background, " + SPEC["sheet_style"]
SEPIA = "sepia toned ancient memory, golden haze, "
NEG_FIG = NEG + ", multiple people, two people"
JOBS = [
    # plates (no people)
    ("ramayana_camp", "plates", SEPIA + "vast ancient war camp on a sea shore at dawn, many tall battle banners, "
     "a long stone bridge across the sea in the distance, empty, " + STYLE, NEG_PLATE, 201),
    ("sun_shore", "plates", "sea shore at sunrise, a huge blazing sun disc low over the ocean, golden light rays, "
     "empty beach, " + STYLE, NEG_PLATE, 202),
    ("dwaraka_street", "plates", "grand street of an ancient Indian golden city, white palaces with domes, colourful "
     "banners, morning light, empty, " + STYLE, NEG_PLATE, 203),
    ("treasury", "plates", "ancient Indian royal treasury room, stacks of gold bars and heaps of gold coins, oil lamps, "
     "warm glow, empty, " + STYLE, NEG_PLATE, 204),
    ("court", "plates", "royal court of an ancient Indian palace, carved stone pillars, an empty golden throne far in "
     "the background, warm daylight, empty, " + STYLE, NEG_PLATE, 205),
    ("city_gate", "plates", "huge carved gate of an ancient Indian city opening onto a forest road, late morning, "
     "empty, " + STYLE, NEG_PLATE, 206),
    ("market", "plates", "market square of an ancient Indian city at evening, stalls, long red shadows, empty, " + STYLE,
     NEG_PLATE, 207),
    ("forest_edge", "plates", "forest edge with a path into tall trees, golden afternoon light, dappled, empty, " + STYLE,
     NEG_PLATE, 208),
    ("clearing", "plates", "forest clearing on a mountainside at night, moonlight, a broken hunting bow and a fallen "
     "leather saddle on the ground, big animal paw prints in the mud, empty, " + STYLE, NEG_PLATE, 209),
    ("sea_part", "plates", SEPIA + "the sea split in two, two towering curved walls of ocean water on the left and right, "
     "a dry sandy seabed path down the middle, low view, empty, " + STYLE, NEG_PLATE, 230),
    ("setu", "plates", SEPIA + "ancient causeway of huge rough boulders laid in the sea, stepping-stone path of rocks over "
     "the waves leading to a far island, empty, " + STYLE, NEG_PLATE + ", bridge cables, suspension bridge, steel, modern",
     231),
    ("lanka", "plates", "ancient golden island city of towers engulfed in raging orange fire and flames, thick smoke, "
     "burning at night, sepia and orange, empty, " + STYLE, NEG_PLATE, 232),
    ("hall", "plates", "grand royal assembly hall of an ancient Indian palace, rows of carved pillars, golden throne on "
     "a dais far back, sunlight beams, empty, " + STYLE, NEG_PLATE, 213),
    ("chavithi", "plates", "present-day Telugu home on Vinayaka Chavithi evening, small clay Ganesha idol decorated "
     "with flowers on a low wooden stand, brass oil lamps glowing, rangoli on the floor, empty, " + STYLE, NEG_PLATE, 214),
    # people (cut-outs)
    ("prasena", "chars", P.MINOR["prasena"]["identity"] + ", side view, full body with the whole horse, plain light "
     "grey background, " + SPEC["sheet_style"], NEG, 221),
    ("ugrasena", "chars", P.MINOR["ugrasena"]["identity"] + ", front view, " + GREY, NEG_FIG, 222),
    ("whisper", "chars", "two ancient Indian townsmen whispering, one cupping his hand to the other's ear, waist up, "
     "plain light grey background, " + SPEC["sheet_style"], NEG, 223),
    ("satrajit_point", "chars", C["satrajit"]["identity"] + ", shouting angrily and pointing his finger, " + GREY,
     NEG_FIG, 224),
    ("satrajit_kneel", "chars", C["satrajit"]["identity"] + ", kneeling with both hands raised up in awe, side view, "
     + GREY, NEG_FIG, 225),
    ("satrajit_bow", "chars", C["satrajit"]["identity"] + ", head bowed in shame, eyes down, waist up, plain light "
     "grey background, " + SPEC["sheet_style"], NEG_FIG, 226),
    ("jambavan_kneel", "chars", C["jambavan"]["identity"] + ", exhausted, kneeling on one knee, looking up in "
     "astonishment, " + GREY, NEG_FIG, 227),
    ("jambavan_offer", "chars", C["jambavan"]["identity"] + ", kneeling, offering a glowing orange jewel with both "
     "hands, humble, side view, " + GREY, NEG_FIG, 228),
    ("family", "chars", "present-day Telugu family of four sitting on the floor seen from behind, listening, "
     "parents and two children, plain light grey background, " + SPEC["sheet_style"], NEG, 229),
]


def main() -> None:
    out = config.project_dir(A.SLUG) / "full"
    with runtime.JobLock("ep1 full stills"):
        for jid, folder, prompt, neg, seed in JOBS:
            ok, av = runtime.wait_for_memory(7.0, wait_s=600)
            if not ok:
                raise SystemExit(f"[ep1] only {av:.1f} GB RAM free; stopping safely")
            t = time.time()
            meta = images.generate(prompt, out / folder / f"{jid}.png", model=SPEC["model"], negative=neg,
                                   seed=seed, width=768, height=1344, steps=24, cfg=6.5, style=False)
            print(f"[ep1] {folder}/{jid}: {'cache' if meta['cache_hit'] else f'{time.time() - t:.0f}s'}", flush=True)
    print("[ep1] FULL ASSETS DONE", flush=True)


if __name__ == "__main__":
    main()
