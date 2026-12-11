#!/usr/bin/env python3
"""Cut-out textures for the Blender rigs (scenes 6-7 test).

The sheet's front view is cut out with the plain-background matte, keeping real gaps open
(keep_gaps=True). Enclosed background-coloured pockets larger than MIN_POCKET px (the space between an
arm and the torso) are removed too; smaller ones are kept (they are usually grey hair / a grey muzzle).
Krishna's sheet skin is graded toward the chosen master. Output: <project>/test67/rig/<char>.png (RGBA).

  python3 poc/ep1/rig_cutout.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).parent))

import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import pose_layer  # noqa: E402
import puppet  # noqa: E402

OUT = puppet.PD / "test67" / "rig"
MIN_POCKET = 1000


def cutout(name: str) -> Path:
    r = puppet.RIGS[name]
    OUT.mkdir(parents=True, exist_ok=True)
    img = Image.open(r["src"]).convert("RGB").crop(r["crop"])
    tmp = OUT / f"{name}_rgb.png"
    img.save(tmp)
    rgb = np.asarray(img, np.float32)
    a = pose_layer.matte(tmp, mode="plain", keep_gaps=True).astype(np.float32) / 255
    bgc = np.median(np.concatenate([rgb[:6].reshape(-1, 3), rgb[:, :6].reshape(-1, 3)]), 0)
    near = ((np.linalg.norm(rgb - bgc, axis=2) < 30) & (a > .5)).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(near)
    pocket = np.isin(lab, [i for i in range(1, n) if st[i, 4] > MIN_POCKET])
    pocket = cv2.dilate(pocket.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    a = np.where(pocket, 0, a)
    a = cv2.GaussianBlur(a, (3, 3), 0)
    rgba = np.dstack([rgb / 255, a])
    if r["grade"] == "krishna":
        rgba = puppet._grade_krishna(rgba)
    out = OUT / f"{name}.png"
    Image.fromarray((np.clip(rgba, 0, 1) * 255).astype(np.uint8), "RGBA").save(out)
    return out


if __name__ == "__main__":
    for c in puppet.RIGS:
        print(cutout(c))
