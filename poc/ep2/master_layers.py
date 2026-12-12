#!/usr/bin/env python3
"""Ep2 sample layers built FROM THE APPROVED v2 REFERENCE IMAGES (strict identity):
1. cut the approved figure out of its master (GrabCut seeded by depth + a figure box) -> <id>_cut.png;
2. extra poses only by light img2img of that cut-out on grey (kneel 0.6, lying 0.42 after rotating 90 deg,
   grief 0.5): costume, colours and face come from the approved image; then plain-grey matte -> _cut.png.
3. empty background plates (layers.PLATES).
  python3 poc/ep2/master_layers.py [--step cuts|poses|plates|all]"""
from __future__ import annotations
import argparse, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, Path(__file__).parent, ROOT / "poc/ep1"):
    sys.path.insert(0, str(p))
import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
from studio import config, runtime  # noqa: E402
config.use_model_cache()
from studio.production import images, parallax  # noqa: E402
import layers as L  # noqa: E402
import shots as SH  # noqa: E402

PD = config.project_dir("ep2-yaksha-prashna")
REF, OUT = PD / "characters/v2", PD / "layers"
# id: (character, approved master, crop x-range, figure box in crop, extra background boxes)
MASTERS = {
    "yud_walk": ("yudhishthira", "master_s203", (0, 832), (60, 150, 600, 1150), []),
    "bhi_angry": ("bhima", "master_s211", (0, 832), (110, 30, 720, 1125), [(0, 880, 330, 1216)]),
    "arj_bow": ("arjuna", "master_s221", (0, 832), (100, 40, 780, 1130), []),
    "nak_walk": ("nakula", "master_s231", (0, 470), (60, 80, 470, 1216), []),
    "sah_walk": ("sahadeva", "master_s241", (0, 832), (230, 60, 700, 1216), []),
}
TAG = {"nak": L.NK, "sah": L.SD, "arj": L.AR, "bhi": L.BH, "yud": L.YU}
# story scenes: NO hand-held items (user: items only in the character introduction). Item pixels are erased
# (boxes as fractions of the cut-out: x0, y0, x1, y1) and the figure is lightly re-painted "empty hands".
CLEAN = {
    "yud_walk": ([(0, 0, .31, 1), (.87, .42, 1, 1)], "standing, arms relaxed at his sides, empty hands", .45),
    "bhi_angry": ([(0, .47, .19, .85)], "standing, fists clenched, empty hands", .42),
    "arj_bow": ([(0, 0, .37, .47), (0, .44, .3, .62), (.66, .44, 1, .6), (.37, 0, .45, .16)], "standing, arms relaxed at his sides, empty hands, quiver of arrows on his back", .66),
    "nak_walk": ([(0, .4, .27, 1), (0, 0, .26, .16)], "standing, arms relaxed at his sides, empty hands", .45),
    "sah_walk": ([(.6, .26, 1, .44), (0, 0, .22, .17)], "standing, arms relaxed at his sides, empty hands", .45),
}
POSES = [  # id, from-cut, prompt, strength, rotate, canvas
    ("nak_kneel", "nak_walk", "kneeling on one knee, leaning forward, drinking water from cupped hands", .78, 0, (1024, 1024)),
    ("nak_lie", "nak_walk", "", 0, 90, (1216, 832)),
    ("sah_lie", "sah_walk", "", 0, -90, (1216, 832)),
    ("arj_lie", "arj_bow", "", 0, 90, (1216, 832)),
    ("bhi_lie", "bhi_angry", "", 0, -90, (1216, 832)),
    ("yud_kneel", "yud_walk", "kneeling on the ground, grief-stricken, crying, hands on his head", .76, 0, (832, 1216)),
]


def grabcut(lid: str) -> None:
    c, m, (x0, x1), box, bgs = MASTERS[lid]
    src = REF / c / f"{m}.png"
    im = np.asarray(Image.open(src).convert("RGB"))[:, x0:x1]
    h, w = im.shape[:2]
    d = cv2.resize(parallax.depth_map(src).astype(np.float32), (832, 1216))[:, x0:x1]
    d = (d - d.min()) / (np.ptp(d) + 1e-6)
    mk = np.full((h, w), cv2.GC_BGD, np.uint8)
    bx0, by0, bx1, by1 = box
    mk[by0:by1, bx0:min(bx1, w)] = cv2.GC_PR_BGD
    mk[(d > np.percentile(d, 60)) & (mk == cv2.GC_PR_BGD)] = cv2.GC_PR_FGD
    for a0, b0, a1, b1 in bgs:
        mk[b0:b1, a0:a1] = cv2.GC_BGD
    cv2.grabCut(im[..., ::-1].copy(), mk, None, np.zeros((1, 65)), np.zeros((1, 65)), 6, cv2.GC_INIT_WITH_MASK)
    a = np.where((mk == 1) | (mk == 3), 1, 0).astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(a)
    a = (lab == 1 + np.argmax(st[1:, 4])).astype(np.uint8)
    if lid != "arj_bow":                                                  # the bow string encloses background
        ff = a.copy(); cv2.floodFill(ff, np.zeros((h + 2, w + 2), np.uint8), (0, 0), 1); a = a | (1 - ff)
    a = cv2.GaussianBlur((a * 255).astype(np.float32), (5, 5), 0).astype(np.uint8)
    ys, xs = np.nonzero(a > 10)
    Image.fromarray(np.dstack([im, a])[ys.min():ys.max() + 1, xs.min():xs.max() + 1]).save(OUT / f"{lid}_cut.png")


def on_grey(cut: Image.Image, rot: int, size: tuple[int, int]) -> Image.Image:
    if rot:
        cut = cut.rotate(rot, expand=True)
    W, H = size
    cut.thumbnail((int(W * .9), int(H * .9)))
    bg = Image.new("RGBA", size, (200, 200, 200, 255))
    bg.alpha_composite(cut, ((W - cut.width) // 2, (H - cut.height) // 2 + (int(H * .04) if not rot else 0)))
    return bg.convert("RGB")


def img2img(init: Image.Image, prompt: str, seed: int, strength: float) -> Image.Image:
    import torch
    from diffusers import StableDiffusionXLImg2ImgPipeline
    base = images._pipeline("ssd-1b")
    pipe = StableDiffusionXLImg2ImgPipeline(**base.components); pipe.set_progress_bar_config(disable=True)
    return pipe(prompt=prompt, negative_prompt=SH.NEG + ", background scenery, multiple people", image=init,
                strength=strength, num_inference_steps=30, guidance_scale=6.5,
                generator=torch.Generator("cpu").manual_seed(seed)).images[0]


def main() -> None:
    import pose_layer
    ap = argparse.ArgumentParser(); ap.add_argument("--step", default="all"); ap.add_argument("--only", nargs="*")
    a = ap.parse_args(); OUT.mkdir(parents=True, exist_ok=True)
    if a.step in ("cuts", "all"):
        for lid in MASTERS:
            if not a.only or lid in a.only:
                grabcut(lid); print("[ep2] cut", lid, flush=True)
    with runtime.JobLock("ep2 sample layers"):
        if a.step in ("clean", "all"):
            for i, (lid, (boxes, pr, st)) in enumerate(CLEAN.items()):
                if a.only and lid not in a.only:
                    continue
                src = OUT / f"{lid}_items_cut.png"
                if not src.exists():
                    (OUT / f"{lid}_cut.png").rename(src)          # keep the item version for the introduction
                cut = Image.open(src).convert("RGBA"); arr = np.asarray(cut).copy(); h, w = arr.shape[:2]
                for x0, y0, x1, y1 in boxes:
                    arr[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w), 3] = 0
                init = on_grey(Image.fromarray(arr), 0, (832, 1216)); init.save(OUT / f"{lid}_init.png")
                t = time.time()
                im = img2img(init, f"{TAG[lid[:3]]}, {pr}, {L.GREY}, {L.PST}", 600 + i, st)
                im.save(OUT / f"{lid}.png")
                al = pose_layer.matte(OUT / f"{lid}.png", mode="plain", keep_gaps=True)
                ys, xs = np.nonzero(al > 10)
                Image.fromarray(np.dstack([np.asarray(im), al])[ys.min():ys.max() + 1, xs.min():xs.max() + 1]).save(OUT / f"{lid}_cut.png")
                print(f"[ep2] clean {lid} ({time.time()-t:.0f}s)", flush=True)
        if a.step in ("poses", "all"):
            for i, (pid, src, pr, st, rot, size) in enumerate(POSES):
                if a.only and pid not in a.only:
                    continue
                ok, av = runtime.wait_for_memory(2.5, wait_s=300)
                if not ok:
                    raise SystemExit(f"[ep2] only {av:.1f} GB free")
                t = time.time()
                if st == 0:          # lying: the approved figure itself, rotated (exact identity)
                    Image.open(OUT / f"{src}_cut.png").rotate(rot, expand=True).save(OUT / f"{pid}_cut.png")
                    print(f"[ep2] pose {pid} (rotated approved cut-out)", flush=True)
                    continue
                init = on_grey(Image.open(OUT / f"{src}_cut.png").convert("RGBA"), rot, size)
                init.save(OUT / f"{pid}_init.png")
                im = img2img(init, f"{TAG[pid[:3]]}, {pr}, {L.GREY}, {L.PST}", 500 + i, st)
                im.save(OUT / f"{pid}.png")
                al = pose_layer.matte(OUT / f"{pid}.png", mode="plain", keep_gaps=True)
                ys, xs = np.nonzero(al > 10)
                Image.fromarray(np.dstack([np.asarray(im), al])[ys.min():ys.max() + 1, xs.min():xs.max() + 1]).save(OUT / f"{pid}_cut.png")
                print(f"[ep2] pose {pid} ({time.time()-t:.0f}s)", flush=True)
        if a.step in ("plates", "all"):
            for sid, prompt, seed in L.PLATES:
                if a.only and sid not in a.only:
                    continue
                t = time.time()
                images.generate(prompt, OUT / f"{sid}.png", model="ssd-1b", negative=SH.NEG + ", people, person, man",
                                seed=seed, width=1344, height=768, steps=24, cfg=6.5, style=False)
                print(f"[ep2] plate {sid} ({time.time()-t:.0f}s)", flush=True)


if __name__ == "__main__":
    main()
