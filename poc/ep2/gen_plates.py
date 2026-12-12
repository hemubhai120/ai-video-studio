#!/usr/bin/env python3
"""Ep2 scene images (SSD-1B, local CPU, one job, RAM-checked). 1344x768 (16:9).
  python3 poc/ep2/gen_plates.py [--set sample]
Output: <data>/projects/ep2-yaksha-prashna/plates/<id>.png"""
from __future__ import annotations
import argparse, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(Path(__file__).parent))
from studio import config, runtime  # noqa: E402
from studio.production import images  # noqa: E402
import shots as SH  # noqa: E402

def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--set", default="sample"); ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    lst = getattr(SH, a.set.upper())
    out_dir = config.project_dir("ep2-yaksha-prashna") / "plates"
    loaded = False
    with runtime.JobLock(f"ep2 plates {a.set}"):
        for sid, _s, _e, prompt, seed, *_ in lst:
            if a.only and sid not in a.only:
                continue
            need = 2.5 if loaded else 7.0
            ok, av = runtime.wait_for_memory(need, wait_s=300)
            if not ok:
                raise SystemExit(f"[ep2] only {av:.1f} GB RAM free; stopping safely")
            t = time.time()
            m = images.generate(f"{prompt}, {SH.STYLE}", out_dir / f"{sid}.png", model="ssd-1b", negative=SH.NEG,
                                seed=seed, width=1344, height=768, steps=24, cfg=6.5, style=False)
            loaded = loaded or not m["cache_hit"]
            print(f"[ep2] {sid} ({'cache' if m['cache_hit'] else f'{time.time()-t:.0f}s'})", flush=True)

if __name__ == "__main__":
    main()
