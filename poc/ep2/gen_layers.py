#!/usr/bin/env python3
"""Generate the Ep2 sample pose layers (+ cut-out RGBA via the Ep1 plain-background matte) and empty plates.
  python3 poc/ep2/gen_layers.py [--only id ...]   Output: <data>/projects/ep2-yaksha-prashna/layers/"""
from __future__ import annotations
import argparse, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, Path(__file__).parent, ROOT / "poc/ep1"):
    sys.path.insert(0, str(p))
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
from studio import config, runtime  # noqa: E402
from studio.production import images  # noqa: E402
import layers as L  # noqa: E402
import shots as SH  # noqa: E402

def cutout(src: Path) -> Path:
    import pose_layer
    a = pose_layer.matte(src, mode="plain", keep_gaps=True)
    rgb = np.asarray(Image.open(src).convert("RGB"))
    ys, xs = np.nonzero(a > 10)
    box = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
    out = src.with_name(src.stem + "_cut.png")
    Image.fromarray(np.dstack([rgb, a])).crop(box).save(out)
    return out

def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--only", nargs="*"); a = ap.parse_args()
    od = config.project_dir("ep2-yaksha-prashna") / "layers"
    jobs = [(i, p, s, wh, True) for i, p, s, wh in L.POSES] + [(i, p, s, (1344, 768), False) for i, p, s in L.PLATES]
    loaded = False
    with runtime.JobLock("ep2 sample layers"):
        for sid, prompt, seed, (w, h), is_pose in jobs:
            if a.only and sid not in a.only:
                continue
            ok, av = runtime.wait_for_memory(2.5 if loaded else 7.0, wait_s=300)
            if not ok:
                raise SystemExit(f"[ep2] only {av:.1f} GB RAM free; stopping safely")
            t = time.time()
            m = images.generate(prompt, od / f"{sid}.png", model="ssd-1b", negative=SH.NEG + ", background scenery, multiple people",
                                seed=seed, width=w, height=h, steps=24, cfg=6.5, style=False) if is_pose else \
                images.generate(prompt, od / f"{sid}.png", model="ssd-1b", negative=SH.NEG + ", people, person, man",
                                seed=seed, width=w, height=h, steps=24, cfg=6.5, style=False)
            loaded = loaded or not m["cache_hit"]
            if is_pose:
                cutout(od / f"{sid}.png")
            print(f"[ep2] {sid} ({time.time()-t:.0f}s)", flush=True)

if __name__ == "__main__":
    main()
