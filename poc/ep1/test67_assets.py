#!/usr/bin/env python3
"""Ep1 silent visual test, scenes 6-7: generate the stills (local SSD-1B, offline, one job, RAM-checked).

Pose methods compared (readiness report D1):
  (a) cut-out of the chosen master / turnaround sheet, animated by transforms (no new pose generated)
  (b) a new action pose generated text-to-image with the locked identity prompt
Output: <data>/projects/ep1-jambavan-krishna/test67/{plates,chars,panels}/*.png (+ .meta.json)

  python3 poc/ep1/test67_assets.py
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).parent))
os.environ.setdefault("HF_HUB_OFFLINE", "1")

from studio import config, runtime  # noqa: E402

config.use_model_cache()
from studio.production import images  # noqa: E402

import plan_data as P  # noqa: E402

SPEC = json.loads(Path(__file__).with_name("characters.json").read_text(encoding="utf-8"))
SLUG = "ep1-jambavan-krishna"
STYLE = SPEC["style"]
NEG = SPEC["negative"]
NEG_PLATE = NEG + ", person, people, man, woman, animal, bear"
K = "blue-skinned young prince in yellow dhoti and gold crown"
J = "giant grey bear warrior with silver muzzle and amber bead necklace"
GREY = "full body, plain light grey background"

JOBS = [
    # id, folder, prompt, negative, seed
    ("chamber", "plates", "inner chamber of a vast rocky cave, fur rugs and clay pots on the floor, warm orange glow, "
     "dust in the air, empty, " + STYLE, NEG_PLATE, 101),
    ("tunnel", "plates", "deep rocky cave tunnel, scattered boulders, dust, low orange rim light, darkness at the end, "
     "empty, " + STYLE, NEG_PLATE, 102),
    ("arena", "plates", "huge cavern with cracked walls and fallen rocks, opening in the ceiling letting in light, "
     "empty, " + STYLE, NEG_PLATE, 103),
    ("cavemouth", "plates", "enormous dark cave mouth in a rocky mountain, forest road leading away, dusk, cold burnt-out "
     "campfires, empty, " + STYLE, NEG_PLATE, 104),
    ("boy", "chars", P.MINOR["boy"]["identity"] + ", " + GREY + ", " + SPEC["sheet_style"], NEG, 111),
    ("nurse", "chars", P.MINOR["nurse"]["identity"] + ", waist up, plain light grey background, " + SPEC["sheet_style"],
     NEG, 112),
    ("jambavan_charge_b1", "chars", SPEC["characters"]["jambavan"]["identity"] + ", charging forward roaring, arms raised, "
     + GREY, NEG, 121),
    ("jambavan_charge_b2", "chars", SPEC["characters"]["jambavan"]["identity"] + ", charging forward roaring, arms raised, "
     + GREY, NEG, 122),
    ("p1_weapons", "panels", f"{K} blocking a mace swung by a {J}, sparks, inside a cave, action, " + STYLE, NEG, 131),
    ("p2_rocks", "panels", f"{J} hurling a huge boulder at a {K} inside a cave, action, " + STYLE, NEG, 132),
    ("p3_trees", "panels", f"{J} swinging an uprooted tree at a {K} inside a cave, action, " + STYLE, NEG, 133),
    ("p4_fists", "panels", f"{K} and a {J} punching, fists colliding, shockwave, inside a cave, action, " + STYLE, NEG, 134),
]


def main() -> None:
    out = config.project_dir(SLUG) / "test67"
    log = []
    with runtime.JobLock("ep1 test67 stills"):
        for jid, folder, prompt, neg, seed in JOBS:
            ok, av = runtime.wait_for_memory(7.0, wait_s=120)
            if not ok:
                raise SystemExit(f"[ep1] only {av:.1f} GB RAM free; stopping safely")
            t = time.time()
            meta = images.generate(prompt, out / folder / f"{jid}.png", model=SPEC["model"], negative=neg,
                                   seed=seed, width=768, height=1344, steps=24, cfg=6.5, style=False)
            print(f"[ep1] {folder}/{jid}: {'cache' if meta['cache_hit'] else f'{time.time() - t:.0f}s'}", flush=True)
            log.append({"id": jid, "folder": folder, "seed": seed, "cache_hit": meta["cache_hit"]})
        # (a)-style expression variant from the master: same framing, new expression
        import pose_layer
        from PIL import Image
        c = SPEC["characters"]["jambavan"]
        master = config.project_dir(SLUG) / "characters" / "jambavan" / "master_s22.png"
        p = out / "chars" / "jambavan_roar_a.png"
        if not p.exists():
            t = time.time()
            img = pose_layer.img2img(Image.open(master).convert("RGB"),
                                     f"{c['identity']}, furious roaring with open mouth and bared teeth, {SPEC['style']}",
                                     seed=141, strength=0.5, steps=24)
            img.save(p)
            print(f"[ep1] chars/jambavan_roar_a: {time.time() - t:.0f}s", flush=True)
    (out / "assets_log.json").write_text(json.dumps(log, indent=2), encoding="utf-8")
    print("[ep1] ASSETS DONE", flush=True)


if __name__ == "__main__":
    main()
