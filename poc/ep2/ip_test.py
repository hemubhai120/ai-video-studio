#!/usr/bin/env python3
"""Ep2 TEST: ControlNet OpenPose + IP-Adapter (identity) figures, composited with the new compositor.

Same two frames as cn_test.py (Nakula kneeling at the bank touching the water; four fallen brothers +
Yudhishthira in grief), now txt2img with:
  pose      hand-drawn OpenPose skeleton (ControlNet, scale 1.0)
  identity  IP-Adapter Plus  <- the approved v2 cut-out with hand items removed (layers/<id>_cut.png)
            IP-Adapter Plus-Face <- face crop of the approved v2 master image
Uses studio.production.posed + compositor from branch claude/cinematic-workflow (path: env CINEMATIC_WT,
default ../cinematic-wt next to this repository).

  python3 poc/ep2/ip_test.py              figures + frames -> <data>/projects/ep2-yaksha-prashna/ip_test/
  python3 poc/ep2/ip_test.py --compose    frames only
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("HKSTORIES_DATA", str(ROOT / "data"))      # the studio package comes from the worktree
WT = Path(os.environ.get("CINEMATIC_WT", ROOT.parent / "cinematic-wt"))
for p in (ROOT / "poc/ep1", Path(__file__).parent, WT):
    sys.path.insert(0, str(p))
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

from studio import config, runtime  # noqa: E402
config.use_model_cache()
from studio.production import compositor, posed  # noqa: E402

PD = config.project_dir("ep2-yaksha-prashna")
LD, CH, OUT = PD / "layers", PD / "characters/v2", PD / "ip_test"
STYLE = "epic Indian mythology digital painting, painterly, detailed face"
BG = "isolated on a plain flat light grey studio background"
NEG = ("cream dhoti, beige dhoti, blue trousers, raised arm, photo, photorealistic, 3d render, cartoon, text, watermark, deformed, extra limbs, extra fingers, bad hands, "
       "multiple people, scenery, landscape, water, lake, floor reflection, wall, bow in hand, sword, spear, weapon in hand, horse, cropped, out of frame")
WHO = {  # approved v2 identity: costume text, items-removed cut-out, master image + face centre
    "nak": ("young prince Nakula, thin moustache, wavy shoulder-length black hair, sky blue tunic with gold trim and gold sash, white trousers, gold armlets",
            "nak_walk", "nakula/master_s231.png", (.49, .13)),
    "sah": ("young prince Sahadeva, light stubble, wavy black hair, violet purple robe with gold sash and gold trim",
            "sah_walk", "sahadeva/master_s241.png", (.50, .17)),
    "arj": ("Arjuna, short black beard, long black hair, gold headband, gold armour on chest and shoulders, green dhoti, gold arm guards, quiver of arrows on his back",
            "arj_bow", "arjuna/master_s221.png", (.58, .27)),
    "bhi": ("Bhima in a bright saffron orange dhoti, giant muscular man, thick black beard, long wild black hair, bare chest, gold armbands and gold necklace",
            "bhi_angry", "bhima/master_s211.png", (.50, .14)),
    "yud": ("Yudhishthira, black beard, golden crown, ivory white and gold silk robes, gold necklaces",
            "yud_walk", "yudhishthira/master_s203.png", (.50, .22)),
}
# OpenPose COCO-18 keypoints
# usage: ip_test.py [FIGURE_ID ...] regenerates only those figures (e.g. nak_kneel arj_lie bhi_lie)
KNEEL_REACH = [(.66, .30), (.58, .36), (.56, .37), (.70, .56), (.84, .86), (.60, .36), (.63, .49), (.66, .58),
               (.46, .60), (.40, .86), (.22, .88), (.49, .60), (.62, .68), (.62, .88), (.66, .28), None, (.60, .28), None]
LIE = [(.13, .47), (.21, .52), (.22, .45), (.35, .42), (.47, .45), (.22, .60), (.33, .67), (.43, .69),
       (.51, .48), (.69, .46), (.87, .51), (.51, .58), (.68, .60), (.85, .63), (.12, .45), (.12, .49), (.16, .44), None]
LIE2 = [(.13, .50), (.21, .52), (.22, .45), (.30, .36), (.40, .30), (.22, .60), (.34, .62), (.46, .60),
        (.51, .49), (.67, .52), (.86, .56), (.51, .57), (.66, .45), (.82, .40), (.12, .48), (.12, .52), (.16, .47), None]
GRIEF = [(.50, .17), (.50, .22), (.42, .23), (.40, .34), (.47, .19), (.58, .23), (.65, .36), (.72, .46),
         (.45, .50), (.44, .70), (.44, .90), (.55, .50), (.57, .70), (.58, .90), (.48, .16), (.52, .16), (.45, .15),
         (.55, .15)]
FIGS = [  # id, who, action prompt, skeleton, size, flip, seed
    ("nak_kneel", "nak", "kneeling on one knee, leaning far forward, right arm stretched down, fingertips touching the ground in front, white trousers, side view",
     KNEEL_REACH, (1024, 1024), False, 801),
    ("nak_lie", "nak", "unconscious, lying flat on his back on the ground, eyes closed, side view, full body", LIE, (1216, 832), False, 810),
    ("sah_lie", "sah", "unconscious, lying flat on his back on the ground, eyes closed, side view, full body", LIE2, (1216, 832), True, 811),
    ("arj_lie", "arj", "unconscious, lying flat on his back, both arms resting at his sides, eyes closed, side view, full body", LIE, (1216, 832), False, 832),
    ("bhi_lie", "bhi", "unconscious, lying flat on his back on the ground, eyes closed, side view, full body, empty hands", LIE, (1216, 832), True, 843),
    ("yud_grief", "yud", "grief-stricken, tears, head bowed, one hand pressed to his face, other hand reaching out, standing, full body",
     GRIEF, (832, 1216), False, 820),
]


def refs(who):
    _, cut, master, face = WHO[who]
    c = Image.open(LD / f"{cut}_cut.png").convert("RGBA")
    bg = Image.new("RGBA", (max(c.size),) * 2, (200, 200, 200, 255))
    bg.alpha_composite(c, ((bg.width - c.width) // 2, (bg.height - c.height) // 2))
    return [bg.convert("RGB")], [posed.face_crop(Image.open(CH / master).convert("RGB"), face)]


def figures():
    OUT.mkdir(parents=True, exist_ok=True)
    posed.check_machine()
    emb = {}
    only = [a for a in sys.argv[1:] if not a.startswith("-")]
    for who in sorted({f[1] for f in FIGS if not only or f[0] in only}):
        body, face = refs(who)
        body[0].save(OUT / f"ref_{who}_body.png")
        face[0].save(OUT / f"ref_{who}_face.png")
        emb[who] = posed.encode_refs([body, face])
        print(f"[ip] encoded {who}", flush=True)
    only = [a for a in sys.argv[1:] if not a.startswith("-")]
    for fid, who, action, kp, size, flip, seed in FIGS:
        if only and fid not in only:
            continue
        posed.generate(f"{action}, {BG}, {WHO[who][0]}, {STYLE}", NEG, posed.skeleton(kp, size, flip), emb[who],
                       OUT / f"{fid}.png", seed, ip_scales=(0.55, 0.6), control_scale=1.0)
        import pose_layer
        im = Image.open(OUT / f"{fid}.png").convert("RGB")
        a = pose_layer.matte(OUT / f"{fid}.png", mode="plain", keep_gaps=True)
        ys, xs = np.nonzero(a > 10)
        Image.fromarray(np.dstack([np.asarray(im), a])[ys.min():ys.max() + 1, xs.min():xs.max() + 1]).save(OUT / f"{fid}_cut.png")


def rematte(fid, light_tol=45):
    """Remove floor/shadow patches the plain matte kept: background modelled per row from the image borders
    (warm grey with a floor gradient); a pixel is background if its colour matches the row's background
    (or is a darker shadow of the same colour). Keeps the largest figure blob."""
    import cv2
    im = np.asarray(Image.open(OUT / f"{fid}.png").convert("RGB"))
    lab = cv2.cvtColor(im, cv2.COLOR_RGB2LAB).astype(np.float32)
    border = np.concatenate([lab[:, :24], lab[:, -24:]], axis=1)
    bg = np.median(border, axis=1)[:, None, :]                    # per row
    d_ab = np.linalg.norm(lab[..., 1:] - bg[..., 1:], axis=2)
    dL = lab[..., 0] - bg[..., 0]
    is_bg = (d_ab < 9) & (dL > -70) & (dL < light_tol)                    # same colour: floor, its shadow or light patch
    fg = (~is_bg).astype(np.uint8)
    fg = cv2.morphologyEx(fg, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    n, lab_, st, _ = cv2.connectedComponentsWithStats(fg)
    keep = (lab_ == 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))).astype(np.uint8)
    holes = cv2.floodFill(keep.copy() * 255, None, (0, 0), 128)[1]
    keep = np.where(holes == 0, 1, keep)                          # fill enclosed holes
    import pose_layer
    a = np.minimum(pose_layer.matte(OUT / f"{fid}.png", mode="plain", keep_gaps=True), keep * 255)
    a = cv2.GaussianBlur(a, (0, 0), 0.8)
    ys, xs = np.nonzero(a > 10)
    Image.fromarray(np.dstack([im, a])[ys.min():ys.max() + 1, xs.min():xs.max() + 1]).save(OUT / f"{fid}_cut.png")


def grabcut_matte(fid, kp, size, flip):
    """GrabCut seeded by the pose skeleton (limbs = certain figure, image border = certain background).
    For figures whose clothes are as light as the grey background (Nakula's white trousers)."""
    import cv2
    im = np.asarray(Image.open(OUT / f"{fid}.png").convert("RGB"))
    H, W = im.shape[:2]
    mask = np.full((H, W), cv2.GC_PR_BGD, np.uint8)
    sk = np.asarray(posed.skeleton(kp, (W, H), flip, width=34)).any(axis=2)
    ys, xs = np.nonzero(sk)
    pad = int(0.08 * max(H, W))
    mask[max(ys.min() - pad, 0):ys.max() + pad, max(xs.min() - pad, 0):xs.max() + pad] = cv2.GC_PR_FGD
    mask[sk] = cv2.GC_FGD
    b = 12
    mask[:b], mask[-b:], mask[:, :b], mask[:, -b:] = cv2.GC_BGD, cv2.GC_BGD, cv2.GC_BGD, cv2.GC_BGD
    bgm, fgm = np.zeros((1, 65)), np.zeros((1, 65))
    cv2.grabCut(cv2.cvtColor(im, cv2.COLOR_RGB2BGR), mask, None, bgm, fgm, 6, cv2.GC_INIT_WITH_MASK)
    a = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
    n, lab_, st, _ = cv2.connectedComponentsWithStats(a)
    a = np.where(lab_ == 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA])), 255, 0).astype(np.uint8)
    a = cv2.GaussianBlur(a, (0, 0), 1.0)
    ys, xs = np.nonzero(a > 10)
    Image.fromarray(np.dstack([im, a])[ys.min():ys.max() + 1, xs.min():xs.max() + 1]).save(OUT / f"{fid}_cut.png")


def compose():
    for f in FIGS:
        if f[0] == "nak_kneel":
            grabcut_matte(f[0], f[3], f[4], f[5])
            continue
        rematte(f[0])
    # the only bank in this plate is the mossy tongue on the left (plate x 0-500, edge at y ~405);
    # Nakula kneels at its tip, hand reaching to the water on the right
    lay1 = {"size": [1920, 1080], "plate": str(LD / "bg_forest_lake.png"), "plate_crop": [0, 180, 704, 576],
            "water": {"polygons": [[[0, 616], [1920, 616], [1920, 1080], [0, 1080]], [[1370, 500], [1920, 500], [1920, 616], [1370, 616]]]},
            "light": {"from": [0.3, -1.0]},
            "layers": [{"id": "nakula", "cut": str(OUT / "nak_kneel_cut.png"), "anchor": [1130, 600], "height": 560,
                        "contact": "feet", "reflection": True}]}
    lay2 = {"size": [1920, 1080], "plate": str(PD / "cn_test/bg_bank.png"), "light": {"from": [-0.5, -1.0]},
            "water": {"polygons": [[[560, 760], [1300, 740], [1900, 770], [1900, 900], [1250, 935], [700, 920], [400, 900], [420, 850]],
                                   [[0, 600], [1920, 600], [1920, 680], [0, 680]]]},
            "layers": [{"id": "yudhishthira", "cut": str(OUT / "yud_grief_cut.png"), "anchor": [1560, 720], "height": 540},
                       {"id": "arjuna", "cut": str(OUT / "arj_lie_cut.png"), "anchor": [430, 735], "width": 520, "contact": "body"},
                       {"id": "nakula", "cut": str(OUT / "nak_lie_cut.png"), "anchor": [1060, 725], "width": 470, "contact": "body"},
                       {"id": "sahadeva", "cut": str(OUT / "sah_lie_cut.png"), "anchor": [520, 1040], "width": 540, "contact": "body"},
                       {"id": "bhima", "cut": str(OUT / "bhi_lie_cut.png"), "anchor": [1350, 1045], "width": 620, "contact": "body"}]}
    for name, lay in (("frame1_nakula", lay1), ("frame2_brothers", lay2)):
        (OUT / f"{name}.layout.json").write_text(json.dumps(lay, indent=2), encoding="utf-8")
        img, rep = compositor.compose(lay)
        img.save(OUT / f"{name}.png")
        (OUT / f"{name}.report.json").write_text(json.dumps(rep, indent=2), encoding="utf-8")
        print(f"[ip] {name}: {rep['verdict']} {[i['message'] for i in rep['issues']]}", flush=True)


if __name__ == "__main__":
    if sys.argv[1:] != ["--compose"]:
        with runtime.JobLock("ep2 ip-adapter test"):
            ok, av = runtime.wait_for_memory(11.0, wait_s=300)
            if not ok:
                raise SystemExit(f"[ip] only {av:.1f} GB RAM free (need ~11); stopping safely")
            figures()
    compose()
