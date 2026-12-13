#!/usr/bin/env python3
"""Ep3 AI-video PoC, starting frames, method 2 (layered): one figure per character -> cut-out -> composed on an
empty background plate. Fixes what single-image generation could not do (two people / a lying person in one frame).

  figures  SSD-1B + ControlNet OpenPose (pose from drawn keypoints) + IP-Adapter Plus/Plus-Face from the APPROVED
           Ep3 reference of THAT character only (no identity mixing). Satyavan lying = his approved master cut out
           (depth-seeded GrabCut) and rotated: exact approved identity.
  plates   SSD-1B, empty scene, Ep3 style.
  compose  studio/production/compositor.py (cinematic worktree): matte clean-up, contact shadow, colour match, haze.

  python3 poc/ep3/vtest_layers.py [--step figures|plates|compose|all]
  -> <data>/projects/ep3-savitri/vtest/layers/  and  vtest/frames/v1c.png, v2c.png, v3c.png
"""
from __future__ import annotations

import argparse, json, os, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("HKSTORIES_DATA", str(ROOT / "data")); os.environ.setdefault("HF_HUB_OFFLINE", "1")
WT = Path(os.environ.get("CINEMATIC_WT", ROOT.parent / "cinematic-wt"))
for p in (ROOT, WT, Path(__file__).parent, ROOT / "poc/ep1"):
    sys.path.insert(0, str(p))
import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFilter  # noqa: E402
from studio import config  # noqa: E402
config.use_model_cache()
from studio.production import images, parallax  # noqa: E402
import scenes_full as SF  # noqa: E402

PD = config.project_dir("ep3-savitri")
CH, OUT, FR = PD / "characters", PD / "vtest/layers", PD / "vtest/frames"
REFS = json.loads((Path(__file__).with_name("refs.json")).read_text())
GREY = "plain light grey background, full body"
STYLE = "epic Indian mythology digital painting, cinematic, painterly, detailed face"
PSTL = "epic Indian mythology digital painting, cinematic, painterly"
NEG = SF.NEG_BASE + ", background scenery, multiple people, cropped, cut off feet"


def walk_left(s=1.0):   # COCO-18 keypoints, side view walking to the left (x, y as fractions of the canvas)
    return [(.45, .115), (.50, .20), (.48, .21), (.43, .34), (.41, .46), (.53, .21), (.58, .33), (.61, .44),
            (.49, .52), (.43, .70), (.38, .88), (.53, .52), (.57, .70), (.62, .88), (.44, .105), (.46, .105), None, (.50, .11)]


STAND_REACH = [(.47, .12), (.50, .20), (.42, .21), (.34, .30), (.25, .37), (.58, .21), (.62, .34), (.62, .46),
               (.45, .52), (.45, .70), (.45, .88), (.55, .52), (.55, .70), (.55, .88), (.46, .11), (.50, .11), (.44, .12), (.54, .12)]
SIT = [(.50, .24), (.50, .33), (.42, .34), (.37, .47), (.44, .58), (.58, .34), (.63, .47), (.56, .58),
       (.45, .63), (.28, .72), (.46, .80), (.55, .63), (.72, .72), (.54, .80), (.48, .225), (.52, .225), (.45, .23), (.55, .23)]

# id, who (refs.json), pose keypoints, canvas, prompt, seed, ip scales (body, face)
FIGURES = [
    ("yama_walk", "yama", walk_left(), (832, 1216), f"{SF.YAMA}, walking, side view, {GREY}", 3401, (0.45, 0.55)),
    ("savf_walk", "savf", walk_left(), (832, 1216), f"{SF.SAVF}, walking, side view, {GREY}", 3402, (0.35, 0.55)),
    ("yama_reach", "yama", STAND_REACH, (832, 1216), f"{SF.YAMA}, standing, reaching out his right hand downwards, {GREY}", 3403, (0.45, 0.55)),
    ("savf_sit", "savf", SIT, (1024, 1024), f"{SF.SAVF}, sitting on the ground, legs folded, looking down tenderly, {GREY}", 3404, (0.35, 0.55)),
]
PLATES = [
    ("bg_path", f"long misty forest path at twilight, tall trees on both sides, empty, no people, wide shot, {PSTL}", 3411),
    ("bg_floor", f"forest clearing at dusk, soft grassy ground in the foreground, large trees, golden haze, empty, no people, wide shot, {PSTL}", 3412),
    ("bg_moon", f"moonlit forest clearing at night, soft grassy ground in the foreground, blue moonlight, fireflies, empty, no people, wide shot, {PSTL}", 3413),
]


def cut(src: Image.Image, box: tuple[int, int, int, int]) -> Image.Image:
    """Depth-seeded GrabCut of the figure inside `box` (same method as the earlier layer work)."""
    im = np.asarray(src.convert("RGB")); h, w = im.shape[:2]
    tmp = OUT / "_depth_src.png"; src.convert("RGB").save(tmp)
    d = cv2.resize(parallax.depth_map(tmp).astype(np.float32), (w, h)); d = (d - d.min()) / (np.ptp(d) + 1e-6)
    mk = np.full((h, w), cv2.GC_BGD, np.uint8); x0, y0, x1, y1 = box
    mk[y0:y1, x0:x1] = cv2.GC_PR_BGD
    mk[(d > np.percentile(d, 55)) & (mk == cv2.GC_PR_BGD)] = cv2.GC_PR_FGD
    cv2.grabCut(im[..., ::-1].copy(), mk, None, np.zeros((1, 65)), np.zeros((1, 65)), 6, cv2.GC_INIT_WITH_MASK)
    a = np.where((mk == 1) | (mk == 3), 1, 0).astype(np.uint8)
    _, lab, st, _ = cv2.connectedComponentsWithStats(a); a = (lab == 1 + np.argmax(st[1:, 4])).astype(np.uint8)
    ff = a.copy(); cv2.floodFill(ff, np.zeros((h + 2, w + 2), np.uint8), (0, 0), 1); a = a | (1 - ff)
    a = cv2.GaussianBlur((a * 255).astype(np.float32), (5, 5), 0).astype(np.uint8)
    ys, xs = np.nonzero(a > 10)
    return Image.fromarray(np.dstack([im, a])[ys.min():ys.max() + 1, xs.min():xs.max() + 1])


def to_cut(path: Path) -> Path:
    import pose_layer
    im = Image.open(path).convert("RGB"); al = pose_layer.matte(path, mode="plain", keep_gaps=True)
    ys, xs = np.nonzero(al > 10)
    out = path.with_name(path.stem + "_cut.png")
    Image.fromarray(np.dstack([np.asarray(im), al])[ys.min():ys.max() + 1, xs.min():xs.max() + 1]).save(out)
    return out


def figures() -> None:
    from studio.production import posed
    names = sorted({f[1] for f in FIGURES})
    bodies, faces = [], []
    for w in names:
        m, c, s, _, _ = REFS[w]
        im = Image.open(CH / m).convert("RGB")
        bodies.append(im.resize((768, 768 * im.height // im.width)).crop((0, 0, 768, 768)))
        faces.append(posed.face_crop(im, tuple(c), s))
    eb, ef = posed.encode_refs([bodies, faces])
    for fid, who, kp, size, prompt, seed, sc in FIGURES:
        if (OUT / f"{fid}_cut.png").exists():
            continue
        k = names.index(who)
        posed.generate(f"{prompt}, {STYLE}", NEG, posed.skeleton(kp, size), [eb[:, k:k + 1], ef[:, k:k + 1]],
                       OUT / f"{fid}.png", seed, ip_scales=sc, control_scale=0.9)
        to_cut(OUT / f"{fid}.png")
    # Satyavan lying = his approved master, cut out and rotated (exact identity, no generation)
    if not (OUT / "sat_lie_cut.png").exists():
        sat = cut(Image.open(CH / REFS["sat"][0]), (120, 20, 720, 1216))
        sat.save(OUT / "sat_stand_cut.png")
        sat.rotate(90, expand=True).save(OUT / "sat_lie_cut.png")          # head to the left
        sat.rotate(-90, expand=True).save(OUT / "sat_lie_r_cut.png")       # head to the right


def plates() -> None:
    for pid, prompt, seed in PLATES:
        if not (OUT / f"{pid}.png").exists():
            t = time.time()
            images.generate(prompt, OUT / f"{pid}.png", model="ssd-1b", negative=SF.NEG_BASE + ", people, person, man, woman",
                            seed=seed, width=1344, height=768, steps=24, cfg=6.5, style=False)
            print(f"[vtest] plate {pid} ({time.time() - t:.0f}s)", flush=True)


def orb(img: Image.Image, xy: tuple[int, int], r: int) -> Image.Image:
    """Soft golden glow (the life force) at the chest: drawn light, not a character change."""
    glow = Image.new("RGBA", img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(glow)
    for i, a in ((4.5, 70), (2.6, 120), (1.5, 200), (0.9, 255)):
        d.ellipse([xy[0] - r * i, xy[1] - r * i, xy[0] + r * i, xy[1] + r * i], fill=(255, 236, 170, a))
    return Image.alpha_composite(img.convert("RGBA"), glow.filter(ImageFilter.GaussianBlur(r * .8))).convert("RGB")


def compose(savf_fix: bool = False) -> None:
    """savf_fix: use the face-fixed Savitri layers (savf_facefix.py) and write v1c_lipfix/v3c_lipfix (+ v2c unchanged)."""
    from studio.production import compositor as C
    light = {"from": [-0.5, -1.0], "shadow_opacity": 0.4, "shadow_length": 0.3, "color_match": 0.35}
    L = lambda i, a, h, c="feet": {"id": i, "cut": f"{i}_cut.png", "anchor": a, "height": h, "contact": c, "reflection": False}  # noqa: E731
    SW, SS = ("savf_walk_facefix", "savf_sit_facefix") if savf_fix else ("savf_walk", "savf_sit")
    sat = Image.open(OUT / "sat_lie_r_cut.png"); sat_len = lambda h: round(sat.width * h / sat.height)  # noqa: E731
    l2 = sat_len(300); ax2 = l2 // 2 - 40          # v2: the cut end of the legs (master ends at the knees) is off-frame
    head2 = ax2 + l2 // 2
    l3 = sat_len(290); ax3 = 790; crop3 = ax3 - l3 // 2 + 20   # v3: closer framing that starts after the cut end
    lays = {
        "v1c": {"plate": "bg_path.png", "layers": [dict(L("yama_walk", [760, 760], 470), flip=True, bg_colour=[150, 118, 82]),
                                                   L(SW, [1180, 960], 620)]},
        "v2c": {"plate": "bg_floor.png", "layers": [dict(L("yama_reach", [head2 + 360, 930], 760), bg_colour=[127, 104, 88]),
                                                   L("sat_lie_r", [ax2, 990], 300, "body")], "orb": (head2 - round(l2 * .36), 870)},
        "v3c": {"plate": "bg_moon.png", "layers": [L(SS, [1150, 960], 560), L("sat_lie_r", [ax3, 990], 290, "body")],
                "crop": (crop3, 1080 - round((1920 - crop3) * 9 / 16), 1920, 1080)},
    }
    for fid, spec in lays.items():
        if savf_fix and fid == "v2c":
            continue                      # no Savitri in v2c: unchanged
        if savf_fix:
            fid = f"{fid}_lipfix"         # never overwrite the approved frames
        lay = {"size": [1920, 1080], "plate": spec["plate"], "light": light, "water": None, "haze": 0.1, "grain": 0.02,
               "layers": spec["layers"]}
        (OUT / f"{fid}_layout.json").write_text(json.dumps(lay, indent=1))
        img, rep = C.compose(lay, OUT)
        if spec.get("orb"):
            img = orb(img, spec["orb"], 24)
        if spec.get("crop"):
            img = img.crop(spec["crop"])
        img.resize((1344, 768), Image.LANCZOS).save(FR / f"{fid}.png")
        (OUT / f"{fid}_report.json").write_text(json.dumps(rep, indent=1, default=str))
        print(f"[vtest] composed {fid}: issues {[i.get('message') for i in rep.get('issues', [])]}", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("--step", default="all"); a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True); FR.mkdir(parents=True, exist_ok=True)
    if a.step in ("figures", "all"):
        figures()
    if a.step in ("plates", "all"):
        plates()
    if a.step == "compose-savf-fix":
        compose(savf_fix=True)
    if a.step in ("compose", "all"):
        compose()


if __name__ == "__main__":
    main()
