#!/usr/bin/env python3
"""Character pose layer for Ep1: img2img from a chosen MASTER reference (keeps face, costume and colours),
then a cut-out matte (grey-background key + Depth Anything V2 Small depth + OpenCV cleanup) -> RGBA PNG.

Same SSD-1B weights as the references (no extra model download, HF offline). One job at a time (JobLock),
RAM checked before loading. Output goes next to --out with a .meta.json (master, seed, strength, prompt).

  python3 poc/ep1/pose_layer.py --char krishna --master master_s12.png \
      --pose "standing, open palm extended, polite request" --seed 5 --strength 0.6 -o /tmp/k.png
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("HF_HUB_OFFLINE", "1")

import numpy as np  # noqa: E402

from studio import config, runtime  # noqa: E402

config.use_model_cache()  # HF_HOME must be set before diffusers/huggingface_hub are imported
from studio.production import images  # noqa: E402

SPEC = json.loads(Path(__file__).with_name("characters.json").read_text(encoding="utf-8"))
SLUG = "ep1-jambavan-krishna"
BG = "full body, plain light grey background"


def img2img(init, prompt: str, seed: int, strength: float, steps: int):
    import torch
    from diffusers import StableDiffusionXLImg2ImgPipeline
    base = images._pipeline(SPEC["model"])
    pipe = StableDiffusionXLImg2ImgPipeline(**base.components)
    pipe.set_progress_bar_config(disable=True)
    g = torch.Generator("cpu").manual_seed(seed)
    return pipe(prompt=prompt, negative_prompt=SPEC["negative"], image=init, strength=strength,
                num_inference_steps=steps, guidance_scale=6.5, generator=g).images[0]


def matte(img_path: Path, mode: str = "auto", keep_gaps: bool = False) -> np.ndarray:
    """Alpha 0..255 for the main figure.

    mode "plain": plain studio background -> background = border-connected pixels close to the border colour
                  (keeps light parts of the figure such as grey hair, which a global colour key would cut);
    mode "depth": scene background -> near pixels by depth (Otsu), largest blob, holes filled;
    mode "auto":  "plain" when the border colour is uniform, else "depth";
    mode "both":  the original rule (colour AND depth), kept for reproducibility of earlier tests.
    keep_gaps:    fill only small holes, so real gaps (arm vs. torso) stay open - needed for rigs."""
    if mode != "both":
        return _matte2(Path(img_path), mode, keep_gaps)
    import cv2
    from PIL import Image

    from studio.production import parallax
    rgb = np.asarray(Image.open(img_path).convert("RGB")).astype(np.float32)
    h, w, _ = rgb.shape
    border = np.concatenate([rgb[:8].reshape(-1, 3), rgb[-8:].reshape(-1, 3), rgb[:, :8].reshape(-1, 3),
                             rgb[:, -8:].reshape(-1, 3)])
    bgc = np.median(border, axis=0)
    dist = np.linalg.norm(rgb - bgc, axis=2)
    colour_fg = dist > 38
    d = parallax.depth_map(img_path)
    d = cv2.resize(d.astype(np.float32), (w, h))
    d = (d - d.min()) / (np.ptp(d) + 1e-6)
    _, depth_fg = cv2.threshold((d * 255).astype(np.uint8), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    m = (colour_fg & (depth_fg > 0)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m)
    if n > 1:
        m = (lab == 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))).astype(np.uint8)
    # fill holes
    ff = m.copy()
    cv2.floodFill(ff, np.zeros((h + 2, w + 2), np.uint8), (0, 0), 1)
    m = m | (1 - ff)
    return cv2.GaussianBlur(m.astype(np.float32) * 255, (5, 5), 0).astype(np.uint8)


def _matte2(img_path: Path, mode: str, keep_gaps: bool = False) -> np.ndarray:
    import cv2
    from PIL import Image

    from studio.production import parallax
    rgb = np.asarray(Image.open(img_path).convert("RGB")).astype(np.float32)
    h, w, _ = rgb.shape
    border = np.concatenate([rgb[:6].reshape(-1, 3), rgb[-6:].reshape(-1, 3), rgb[:, :6].reshape(-1, 3),
                             rgb[:, -6:].reshape(-1, 3)])
    if mode == "auto":
        mode = "plain" if float(np.std(border, axis=0).mean()) < 22 else "depth"
    if mode == "plain":
        bgc = np.median(border, axis=0)
        near = (np.linalg.norm(rgb - bgc, axis=2) < 30).astype(np.uint8)
        n, lab = cv2.connectedComponents(near)
        edge = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
        bg = np.isin(lab, list(edge))
        m = (~bg).astype(np.uint8)
    else:
        d = parallax.depth_map(img_path)
        d = cv2.resize(d.astype(np.float32), (w, h))
        d = (d - d.min()) / (np.ptp(d) + 1e-6)
        _, t = cv2.threshold((d * 255).astype(np.uint8), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        m = (t > 0).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m)
    if n > 1:
        m = (lab == 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))).astype(np.uint8)
    if keep_gaps:
        # fill only SMALL holes (specks); real gaps, e.g. between an arm and the body, stay open
        n, lab, stats, _ = cv2.connectedComponentsWithStats((1 - m).astype(np.uint8))
        for i in range(1, n):
            x, y, bw, bh, area = stats[i]
            touches = x == 0 or y == 0 or x + bw == w or y + bh == h
            if not touches and area < 0.0015 * h * w:
                m[lab == i] = 1
    else:
        ff = m.copy()
        cv2.floodFill(ff, np.zeros((h + 2, w + 2), np.uint8), (0, 0), 1)
        m = m | (1 - ff)
    m = cv2.erode(m, np.ones((3, 3), np.uint8))
    return cv2.GaussianBlur(m.astype(np.float32) * 255, (5, 5), 0).astype(np.uint8)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--char", required=True)
    ap.add_argument("--master", required=True, help="file name inside characters/<char>/")
    ap.add_argument("--pose", required=True)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--strength", type=float, default=0.6)
    ap.add_argument("--steps", type=int, default=24)
    ap.add_argument("-o", "--out", required=True)
    a = ap.parse_args()
    from PIL import Image
    c = SPEC["characters"][a.char]
    master = config.project_dir(SLUG) / "characters" / a.char / a.master
    prompt = f"{c['identity']}, {a.pose}, {BG}, {SPEC['sheet_style']}"
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with runtime.JobLock(f"ep1 pose layer {a.char}"):
        ok, av = runtime.wait_for_memory(7.0, wait_s=120)
        if not ok:
            raise SystemExit(f"[ep1] only {av:.1f} GB RAM free; stopping safely")
        t = time.time()
        img = img2img(Image.open(master).convert("RGB"), prompt, a.seed, a.strength, a.steps)
        rgb_path = out.with_name(out.stem + "_rgb.png")
        img.save(rgb_path)
        alpha = matte(rgb_path)
    rgba = img.convert("RGBA")
    rgba.putalpha(Image.fromarray(alpha))
    rgba.save(out)
    meta = {"char": a.char, "master": str(master.name), "prompt": prompt, "negative": SPEC["negative"],
            "seed": a.seed, "strength": a.strength, "steps": a.steps, "model": SPEC["model"],
            "seconds": round(time.time() - t, 1), "ai_generated": True,
            "alpha_coverage": round(float((alpha > 128).mean()), 3)}
    out.with_suffix(".meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(json.dumps(meta, indent=1))


if __name__ == "__main__":
    main()
