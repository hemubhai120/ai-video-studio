#!/usr/bin/env python3
"""Ep3: a costume variant of an approved character with the SAME face (IP-Adapter Plus-Face, face crop of the
approved master), e.g. Savitri in the forest look with the face of Savitri princess B.

  python3 poc/ep3/gen_ip_ref.py savitri/master_s302.png 0.5,0.22 0.3 savitri_forest_ip 302 303
"""
import os, sys, json, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("HKSTORIES_DATA", str(ROOT / "data")); os.environ.setdefault("HF_HUB_OFFLINE", "1")
WT = Path(os.environ.get("CINEMATIC_WT", ROOT.parent / "cinematic-wt"))
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(WT))
from PIL import Image
from studio import config
config.use_model_cache()
from studio.production import images, posed

SPEC = json.loads((Path(__file__).with_name("characters.json")).read_text(encoding="utf-8"))
PD = config.project_dir("ep3-savitri") / "characters"
src, centre, size, cid, *seeds = sys.argv[1:]
cx, cy = map(float, centre.split(","))
face = posed.face_crop(Image.open(PD / src).convert("RGB"), (cx, cy), float(size))
(PD / cid).mkdir(parents=True, exist_ok=True)
face.save(PD / cid / "face_ref.png")
c = SPEC["characters"]["savitri_forest"]
prompt = f"{c['identity']}, {c['master_scene']}, {SPEC['style']}"
eb, ef = posed.encode_refs([[face], [face]])
import torch
base = images._pipeline("ssd-1b")
base.unet._load_ip_adapter_weights([posed.ssd1b_state(a, base.unet) for a in ("ip-adapter-plus", "ip-adapter-plus-face")])
base.set_ip_adapter_scale([0.0, 0.7])
for s in seeds:
    t = time.time()
    im = base(prompt=prompt, negative_prompt=SPEC["negative"] + ", jewellery, necklace, earrings", num_inference_steps=24,
              guidance_scale=6.5, width=832, height=1216,
              ip_adapter_image_embeds=[eb.to(base.unet.dtype), ef.to(base.unet.dtype)],
              generator=torch.Generator("cpu").manual_seed(int(s))).images[0]
    im.save(PD / cid / f"master_s{s}.png")
    print(f"[ep3] {cid} seed {s} {time.time()-t:.0f}s", flush=True)
