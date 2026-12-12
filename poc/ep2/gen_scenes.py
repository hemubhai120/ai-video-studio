#!/usr/bin/env python3
"""Ep2 full video: scene illustrations for every shot in scenes_full.SHOTS.

SSD-1B txt2img + IP-Adapter Plus (costume/body, the approved v2 reference) + Plus-Face (face crop of the approved
master), weights re-indexed for SSD-1B by studio.production.posed (branch claude/cinematic-workflow, env CINEMATIC_WT).
Shots without a character reference run with the adapters at scale 0. Existing images are kept (resumable).

  python3 poc/ep2/gen_scenes.py [SHOT_ID ...]     -> <data>/projects/ep2-yaksha-prashna/scenes/<id>.png
"""
from __future__ import annotations

import gc
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("HKSTORIES_DATA", str(ROOT / "data"))
WT = Path(os.environ.get("CINEMATIC_WT", ROOT.parent / "cinematic-wt"))
for p in (Path(__file__).parent, WT):
    sys.path.insert(0, str(p))
from PIL import Image  # noqa: E402

from studio import config  # noqa: E402
config.use_model_cache()
from studio.production import images, posed  # noqa: E402

import scenes_full as SF  # noqa: E402

PD = config.project_dir("ep2-yaksha-prashna")
CH, IPT, OUT = PD / "characters/v2", PD / "ip_test", PD / "scenes"
STYLE = "epic Indian mythology digital painting, cinematic, painterly, golden rim light, detailed face"
W, H, STEPS, CFG = 1344, 768, 24, 6.0
EXTRA = {  # master image, face centre (fraction of W, H), crop side (fraction of W)
    "yak": ("yaksha/master_s271.png", (.47, .26), .26),
    "dha": ("dharma/master_s281.png", (.48, .14), .2),
    "bra": ("brahmin/master_s251.png", (.50, .36), .14),
    "deer": ("deer/master_s261.png", None, 0),
}
SCALES = {None: (0.0, 0.0), "deer": (0.45, 0.0), "yak": (0.4, 0.55), "dha": (0.4, 0.55), "bra": (0.35, 0.5)}
DEFAULT_SCALES = (0.25, 0.5)             # Pandavas: costume lighter than face so the scene prompt still leads


def refs(who: str) -> tuple[Image.Image, Image.Image]:
    if who in EXTRA:
        m, c, s = EXTRA[who]
        im = Image.open(CH / m).convert("RGB")
        body = im.resize((768, 768 * im.height // im.width)).crop((0, 0, 768, 768 * im.height // im.width))
        face = posed.face_crop(im, c, s) if c else body
        body.save(OUT / f"ref_{who}_body.png"); face.save(OUT / f"ref_{who}_face.png")
        return body, face
    return Image.open(IPT / f"ref_{who}_body.png"), Image.open(IPT / f"ref_{who}_face.png")


def main() -> None:
    only = set(sys.argv[1:])
    OUT.mkdir(parents=True, exist_ok=True)
    todo = [s for s in SF.SHOTS if (not only or s[0] in only) and (only or not (OUT / f"{s[0]}.png").exists())]
    if not todo:
        print("nothing to do"); return
    whos = sorted({s[3] for s in todo if s[3]})
    pairs = {w: refs(w) for w in whos}
    names = list(pairs) or ["none"]
    bodies = [pairs[w][0] for w in pairs] or [Image.new("RGB", (512, 512), (128, 128, 128))]
    faces = [pairs[w][1] for w in pairs] or bodies
    eb, ef = posed.encode_refs([bodies, faces])            # (2, n, 257, 1280) each; encoder freed
    gc.collect()
    import torch
    base = images._pipeline("ssd-1b")
    base.unet._load_ip_adapter_weights([posed.ssd1b_state(a, base.unet) for a in ("ip-adapter-plus", "ip-adapter-plus-face")])
    log = OUT / "generation_log.json"
    rec = json.loads(log.read_text()) if log.exists() else {}
    for sid, _s, _e, who, prompt, seed, _mv, _fx in todo:
        k = names.index(who) if who in names else 0
        sb, sf = SCALES.get(who, DEFAULT_SCALES)
        base.set_ip_adapter_scale([sb, sf])
        full = f"{prompt}, {STYLE}"
        neg = SF.negative((sid, 0, 0, who))
        t = time.time()
        im = base(prompt=full, negative_prompt=neg, num_inference_steps=STEPS, guidance_scale=CFG, width=W, height=H,
                  ip_adapter_image_embeds=[eb[:, k:k + 1].to(base.unet.dtype), ef[:, k:k + 1].to(base.unet.dtype)],
                  generator=torch.Generator("cpu").manual_seed(seed)).images[0]
        im.save(OUT / f"{sid}.png")
        rec[sid] = {"prompt": full, "negative": neg, "seed": seed, "who": who, "ip_scales": [sb, sf], "steps": STEPS,
                    "cfg": CFG, "size": [W, H], "model": "segmind/SSD-1B (Apache-2.0) + h94/IP-Adapter plus, plus-face (Apache-2.0)",
                    "seconds": round(time.time() - t)}
        log.write_text(json.dumps(rec, indent=1, ensure_ascii=False))
        print(f"[scene] {sid} {who} {time.time() - t:.0f}s", flush=True)


if __name__ == "__main__":
    main()
