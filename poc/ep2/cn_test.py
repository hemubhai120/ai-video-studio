#!/usr/bin/env python3
"""Ep2 ControlNet-OpenPose TEST (two frames only; nothing in the production workflow changes).

Pose = a hand-drawn OpenPose skeleton (no detector model). Identity = the approved v2 cut-out (items removed) used
as the img2img init, arranged roughly into the pose (rotated for lying), so face/costume/colours come from the
approved reference; ControlNet (xinsir/controlnet-openpose-sdxl-1.0, Apache-2.0) bends the body into the pose.
Figures are made on plain grey, cut out and composited on empty plates.

  python3 poc/ep2/cn_test.py            -> <data>/projects/ep2-yaksha-prashna/cn_test/{frame1_nakula,frame2_brothers}.png
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, Path(__file__).parent, ROOT / "poc/ep1"):
    sys.path.insert(0, str(p))
import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

from studio import config, runtime  # noqa: E402
config.use_model_cache()
from studio.production import images  # noqa: E402
import layers as L  # noqa: E402
import shots as SH  # noqa: E402

PD = config.project_dir("ep2-yaksha-prashna")
LD, OUT = PD / "layers", PD / "cn_test"
CN_REPO = "xinsir/controlnet-openpose-sdxl-1.0"

LIMBS = [(2, 3), (2, 6), (3, 4), (4, 5), (6, 7), (7, 8), (2, 9), (9, 10), (10, 11), (2, 12), (12, 13), (13, 14),
         (2, 1), (1, 15), (15, 17), (1, 16), (16, 18)]
COL = [(255, 0, 0), (255, 85, 0), (255, 170, 0), (255, 255, 0), (170, 255, 0), (85, 255, 0), (0, 255, 0), (0, 255, 85),
       (0, 255, 170), (0, 255, 255), (0, 170, 255), (0, 85, 255), (0, 0, 255), (85, 0, 255), (170, 0, 255),
       (255, 0, 255), (255, 0, 170), (255, 0, 85)]
# 18 COCO keypoints (x, y in 0..1): nose, neck, Rsho, Relb, Rwri, Lsho, Lelb, Lwri, Rhip, Rknee, Rank, Lhip, Lknee,
# Lank, Reye, Leye, Rear, Lear
KNEEL_DRINK = [(.62, .24), (.56, .31), (.50, .32), (.57, .46), (.70, .64), (.62, .31), (.67, .40), (.64, .28),
               (.49, .56), (.44, .79), (.29, .81), (.55, .56), (.68, .63), (.66, .81), (.62, .22), (.65, .23),
               (.57, .22), None]
LIE = [(.13, .47), (.21, .52), (.22, .45), (.35, .42), (.47, .45), (.22, .60), (.33, .67), (.43, .69),
       (.51, .48), (.69, .46), (.87, .51), (.51, .58), (.68, .60), (.85, .63), (.12, .45), (.12, .49), (.16, .44), None]
LIE2 = [(.13, .50), (.21, .52), (.22, .45), (.30, .36), (.40, .30), (.22, .60), (.34, .62), (.46, .60),
        (.51, .49), (.67, .52), (.86, .56), (.51, .57), (.66, .45), (.82, .40), (.12, .48), (.12, .52), (.16, .47), None]
GRIEF = [(.50, .16), (.50, .21), (.42, .23), (.40, .37), (.51, .30), (.58, .23), (.64, .37), (.70, .48),
         (.45, .50), (.44, .70), (.44, .90), (.55, .50), (.57, .70), (.58, .90), (.48, .15), (.52, .15), (.45, .14),
         (.55, .14)]


def skeleton(kp, size, flip=False):
    w, h = size
    im = np.zeros((h, w, 3), np.uint8)
    pts = [None if p is None else (int((1 - p[0] if flip else p[0]) * w), int(p[1] * h)) for p in kp]
    for i, (a, b) in enumerate(LIMBS):
        pa, pb = pts[a - 1], pts[b - 1]
        if pa and pb:
            cv2.line(im, pa, pb, tuple(int(c * .6) for c in COL[i]), 8, cv2.LINE_AA)
    for i, p in enumerate(pts):
        if p:
            cv2.circle(im, p, 6, COL[i], -1, cv2.LINE_AA)
    return Image.fromarray(im)


def init_from(cut_name, size, rot=0, box=None):
    """Approved cut-out on grey; box=(x0,y0,x1,y1) fractions to fit it into (keeps aspect)."""
    w, h = size
    cut = Image.open(LD / f"{cut_name}_cut.png").convert("RGBA")
    if rot:
        cut = cut.rotate(rot, expand=True)
    x0, y0, x1, y1 = box or (.05, .05, .95, .95)
    bw, bh = int((x1 - x0) * w), int((y1 - y0) * h)
    cut.thumbnail((bw, bh))
    bg = Image.new("RGBA", size, (200, 200, 200, 255))
    bg.alpha_composite(cut, (int(x0 * w + (bw - cut.width) / 2), int(y1 * h - cut.height)))
    return bg.convert("RGB")


_PIPE = None


def pipe():
    global _PIPE
    if _PIPE is None:
        import torch
        from diffusers import ControlNetModel, StableDiffusionXLControlNetImg2ImgPipeline
        base = images._pipeline("ssd-1b")
        cn = ControlNetModel.from_pretrained(CN_REPO, torch_dtype=base.unet.dtype)
        _PIPE = StableDiffusionXLControlNetImg2ImgPipeline(controlnet=cn, **{k: v for k, v in base.components.items()
                                                                             if k in ("vae", "text_encoder", "text_encoder_2", "tokenizer", "tokenizer_2", "unet", "scheduler")})
        _PIPE.set_progress_bar_config(disable=True)
        _PIPE._torch = torch
    return _PIPE


def figure(fid, prompt, init, pose, seed, strength=.78, cscale=.95):
    p = pipe()
    t = time.time()
    im = p(prompt=f"{prompt}, plain light grey background, {L.PST}", negative_prompt=SH.NEG + ", multiple people, background scenery",
           image=init, control_image=pose, strength=strength, controlnet_conditioning_scale=cscale,
           num_inference_steps=28, guidance_scale=6.5, generator=p._torch.Generator("cpu").manual_seed(seed)).images[0]
    im.save(OUT / f"{fid}.png"); init.save(OUT / f"{fid}_init.png"); pose.save(OUT / f"{fid}_pose.png")
    import pose_layer
    a = pose_layer.matte(OUT / f"{fid}.png", mode="plain", keep_gaps=True)
    ys, xs = np.nonzero(a > 10)
    Image.fromarray(np.dstack([np.asarray(im), a])[ys.min():ys.max() + 1, xs.min():xs.max() + 1]).save(OUT / f"{fid}_cut.png")
    print(f"[cn] {fid} ({time.time()-t:.0f}s)", flush=True)


def paste(bg, fid, x, yb, h=None, w=None, shadow=True):
    c = Image.open(OUT / f"{fid}_cut.png")
    s = (h / c.height) if h else (w / c.width)
    c = c.resize((int(c.width * s), int(c.height * s)), Image.LANCZOS)
    if shadow:
        sh = Image.new("L", bg.size, 0)
        a = np.zeros((bg.size[1], bg.size[0]), np.float32)
        cv2.ellipse(a, (int(x), int(yb - 4)), (int(c.width * .5), max(8, int(c.height * .12))), 0, 0, 360, 1, -1)
        a = cv2.GaussianBlur(a, (0, 0), 10) * .45
        sh = Image.fromarray((a * 255).astype(np.uint8))
        bg.paste(Image.new("RGB", bg.size, (10, 14, 8)), (0, 0), sh)
    bg.alpha_composite(c, (int(x - c.width / 2), int(yb - c.height))) if bg.mode == "RGBA" else bg.paste(c, (int(x - c.width / 2), int(yb - c.height)), c)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with runtime.JobLock("ep2 controlnet test"):
        ok, av = runtime.wait_for_memory(10.0, wait_s=300)
        if not ok:
            raise SystemExit(f"[cn] only {av:.1f} GB RAM free (need ~10); stopping safely")
        S, SL = (1024, 1024), (1216, 832)
        figure("nak_kneel", f"{L.NK}, kneeling on the ground, one hand touching the water, drinking, side view, face visible",
               init_from("nak_walk", S, box=(.35, .12, .75, .85)), skeleton(KNEEL_DRINK, S), 701)
        for i, (who, src, rot, kp, flip) in enumerate([("nak", "nak_walk", 90, LIE, False), ("sah", "sah_walk", -90, LIE2, True),
                                                       ("arj", "arj_bow", 90, LIE2, False), ("bhi", "bhi_angry", -90, LIE, True)]):
            figure(f"{who}_lie", f"{getattr(L, {'nak': 'NK', 'sah': 'SD', 'arj': 'AR', 'bhi': 'BH'}[who])}, unconscious, lying on his back on the ground, eyes closed, side view, full body",
                   init_from(src, SL, rot, box=(.06, .25, .94, .80)), skeleton(kp, SL, flip), 710 + i)
        figure("yud_grief", f"{L.YU}, grief-stricken face, tears, head bowed, one hand on his chest, reaching out, full body",
               init_from("yud_walk", (832, 1216)), skeleton(GRIEF, (832, 1216)), 720, strength=.7)
        images.generate("wide green grassy lake bank filling the lower half of the image, calm lake behind, trees on the far shore, "
                        f"soft daylight, empty, no people, {L.PSTL}", OUT / "bg_bank.png", model="ssd-1b",
                        negative=SH.NEG + ", people, person, man", seed=741, width=1344, height=768, steps=24, cfg=6.5, style=False)
    compose()


def compose():
    # frame 1: Nakula on the lotus-lake bank (existing approved-style plate), medium framing for a clear face
    bg = Image.open(LD / "bg_forest_lake.png").convert("RGB").resize((1920, 1080), Image.LANCZOS)
    paste(bg, "nak_kneel", 430, 640, h=520)
    f1 = bg.crop((60, 160, 60 + 1280, 160 + 720)).resize((1920, 1080), Image.LANCZOS)
    f1.save(OUT / "frame1_nakula.png")
    # frame 2: wide shot, four separate bodies on the bank, Yudhishthira approaching in grief
    bg = Image.open(OUT / "bg_bank.png").convert("RGB").resize((1920, 1080), Image.LANCZOS)
    paste(bg, "yud_grief", 1380, 800, h=560)
    for fid, x, y, w in [("arj_lie", 420, 800, 520), ("nak_lie", 1010, 860, 500), ("sah_lie", 560, 1045, 540), ("bhi_lie", 1300, 1050, 600)]:
        paste(bg, fid, x, y, w=w)
    bg.save(OUT / "frame2_brothers.png")
    print("[cn] frames:", OUT)


if __name__ == "__main__":
    if sys.argv[1:] == ["--compose"]:
        compose()
    else:
        main()
