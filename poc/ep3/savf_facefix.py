"""Face fix for the two generated Savitri figure layers (v1c walk, v3c sit): remove the inherited
moustache-like stroke above the lip. Local, free: SSD-1B (Apache-2.0) masked img2img ("inpaint")
on an upscaled crop of the LOWER FACE only, with IP-Adapter Plus-Face on the CORRECTED master
(master_s303_lipfix.png) so identity follows the approved Savitri. Pose, cut-out matte, hair,
saree and jewellery are untouched (only pixels inside the feathered mask change; alpha is kept).

  python3 poc/ep3/savf_facefix.py [--strength 0.5] [--seed 7] [--only walk|sit]

Writes <layers>/savf_<walk|sit>_facefix_cut.png (originals are kept) + a zoom comparison.
"""
import argparse
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("HKSTORIES_DATA", str(ROOT / "data")); os.environ.setdefault("HF_HUB_OFFLINE", "1")
WT = Path(os.environ.get("CINEMATIC_WT", ROOT.parent / "cinematic-wt"))   # provides studio.production.posed
for _p in (ROOT, WT):
    sys.path.insert(0, str(_p))
from studio import config  # noqa: E402
config.use_model_cache()   # HF cache in the data root (models already there; offline)
PD = ROOT / "data/projects/ep3-savitri"
LAY, CH = PD / "vtest/layers", PD / "characters"
MASTER = CH / "savitri_forest_ip/master_s303_lipfix.png"

# per figure: face crop box in the cut layer (square), lower-face mask ellipse (in crop fractions), prompt
JOBS = {
    "walk": {"src": "savf_walk_cut.png", "crop": (160, 40, 270, 150),
             "mask": (0.30, 0.46, 0.80, 0.86),
             "prompt": "side profile close-up of a beautiful young Indian woman, soft feminine face, clean smooth "
                       "upper lip, natural soft lips, gentle expression"},
    "sit": {"src": "savf_sit_cut.png", "crop": (455, 75, 565, 185),
            "mask": (0.20, 0.50, 0.80, 0.88),
            "prompt": "close-up of a beautiful young Indian woman smiling gently, soft feminine face, clean smooth "
                      "upper lip, natural soft lips, symmetrical features"},
}
STYLE = "cinematic illustrated 2D painting, warm light, detailed"
NEG = ("moustache, mustache, facial hair, beard, stubble, beard shadow, hairy upper lip, man, masculine, male, "
       "deformed mouth, extra teeth, blurry, text, watermark")


def lower_face_mask(size, box, feather):
    m = Image.new("L", (size, size), 0)
    x0, y0, x1, y1 = [v * size for v in box]
    ImageDraw.Draw(m).ellipse((x0, y0, x1, y1), fill=255)
    return m.filter(ImageFilter.GaussianBlur(feather))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--strength", type=float, default=0.5)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--only")
    a = ap.parse_args()
    import torch
    from diffusers import StableDiffusionXLInpaintPipeline

    from studio.production import posed
    base = posed.pipeline()                      # SSD-1B + IP-Adapter Plus / Plus-Face already attached
    keep = ("vae", "text_encoder", "text_encoder_2", "tokenizer", "tokenizer_2", "unet", "scheduler")
    pipe = StableDiffusionXLInpaintPipeline(**{k: v for k, v in base.components.items() if k in keep},
                                            image_encoder=None, feature_extractor=None)
    pipe.set_progress_bar_config(disable=True)
    m = Image.open(MASTER).convert("RGB")
    body = m.resize((768, 768 * m.height // m.width)).crop((0, 0, 768, 768))
    face = posed.face_crop(m, (0.5, 0.22), 0.3)
    eb, ef = posed.encode_refs([[body], [face]])
    pipe.set_ip_adapter_scale([0.25, 0.6])
    for name, j in JOBS.items():
        if a.only and a.only != name:
            continue
        cut = Image.open(LAY / j["src"]).convert("RGBA")
        x0, y0, x1, y1 = j["crop"]
        S = 1024
        flat = Image.alpha_composite(Image.new("RGBA", cut.size, (128, 110, 95, 255)), cut).convert("RGB")
        crop = flat.crop(j["crop"]).resize((S, S), Image.LANCZOS)
        mask = lower_face_mask(S, j["mask"], 40)
        out = pipe(prompt=f"{j['prompt']}, {STYLE}", negative_prompt=NEG, image=crop, mask_image=mask,
                   strength=a.strength, num_inference_steps=30, guidance_scale=6.0, width=S, height=S,
                   ip_adapter_image_embeds=[eb.to(pipe.unet.dtype), ef.to(pipe.unet.dtype)],
                   generator=torch.Generator("cpu").manual_seed(a.seed)).images[0]
        small = out.resize((x1 - x0, y1 - y0), Image.LANCZOS)
        msk = mask.resize((x1 - x0, y1 - y0), Image.LANCZOS)
        res = cut.copy()
        patch = Image.composite(small.convert("RGBA"), cut.crop(j["crop"]), msk)
        patch.putalpha(cut.crop(j["crop"]).getchannel("A"))        # keep the matte exactly
        res.paste(patch, (x0, y0))
        dst = LAY / j["src"].replace("_cut.png", "_facefix_cut.png")
        res.save(dst)
        before = crop.resize((512, 512)); after = Image.composite(out, crop, mask).resize((512, 512))
        cmp = Image.new("RGB", (1034, 512), "white"); cmp.paste(before, (0, 0)); cmp.paste(after, (522, 0))
        cmp.save(LAY / f"_facefix_{name}_cmp.png")
        print(f"[facefix] {name}: {dst.name}", flush=True)


if __name__ == "__main__":
    main()
