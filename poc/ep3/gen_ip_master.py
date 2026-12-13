#!/usr/bin/env python3
"""Ep3: character master in the HKstories painting style, matched to a reference image the USER supplied
(IP-Adapter Plus = costume/body from the whole reference, Plus-Face = face crop).

  python3 poc/ep3/gen_ip_master.py <ref.png> cx,cy side <out_dir> body_scale face_scale "<prompt>" seed [seed ...]
"""
import os, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("HKSTORIES_DATA", str(ROOT / "data")); os.environ.setdefault("HF_HUB_OFFLINE", "1")
WT = Path(os.environ.get("CINEMATIC_WT", ROOT.parent / "cinematic-wt"))
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(WT))
from PIL import Image
from studio import config
config.use_model_cache()
from studio.production import images, posed

STYLE = "epic Indian mythology digital painting, cinematic fantasy concept art, painterly, golden rim light, highly detailed"
NEG = ("photo, photorealistic, 3d render, flat vector, chibi, cartoon, text, watermark, logo, signature, blurry, lowres, "
       "deformed, bad anatomy, extra limbs, extra fingers, two heads, cropped head, crowd, gore, blood, modern clothes")
PD = config.project_dir("ep3-savitri") / "characters"
ref, centre, side, out, sb, sf, prompt, *seeds = sys.argv[1:]
cx, cy = map(float, centre.split(","))
im = Image.open(PD / ref).convert("RGB")
face = posed.face_crop(im, (cx, cy), float(side))
s = min(im.size); body = im.crop(((im.width - s) // 2, 0, (im.width + s) // 2, s)).resize((768, 768))
(PD / out).mkdir(parents=True, exist_ok=True); face.save(PD / out / "face_ref.png"); body.save(PD / out / "body_ref.png")
eb, ef = posed.encode_refs([[body], [face]])
import torch
base = images._pipeline("ssd-1b")
base.unet._load_ip_adapter_weights([posed.ssd1b_state(a, base.unet) for a in ("ip-adapter-plus", "ip-adapter-plus-face")])
base.set_ip_adapter_scale([float(sb), float(sf)])
for sd in seeds:
    t = time.time()
    img = base(prompt=f"{prompt}, {STYLE}", negative_prompt=NEG, num_inference_steps=24, guidance_scale=6.5, width=832,
               height=1216, ip_adapter_image_embeds=[eb.to(base.unet.dtype), ef.to(base.unet.dtype)],
               generator=torch.Generator("cpu").manual_seed(int(sd))).images[0]
    img.save(PD / out / f"master_s{sd}.png")
    print(f"[ep3] {out} seed {sd} {time.time()-t:.0f}s", flush=True)
