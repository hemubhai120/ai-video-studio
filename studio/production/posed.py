"""Posed character figures: ControlNet OpenPose (pose) + IP-Adapter (identity) on SSD-1B.

  * pose      — an OpenPose COCO-18 skeleton drawn from keypoints (no pose-detector model)
  * identity  — IP-Adapter Plus (costume/colours/overall look, from the approved reference
                with its hand items removed) and IP-Adapter Plus-Face (face, from a face
                crop of the approved reference)
  * output    — the figure on plain grey, ready to cut out and place with `compositor.py`

Models (all commercial-safe, downloaded once into the data-root HF cache):
  segmind/SSD-1B                                   Apache-2.0  (base, already used by images.py)
  xinsir/controlnet-openpose-sdxl-1.0              Apache-2.0  (2.4 GB)
  h94/IP-Adapter sdxl_models/ip-adapter-plus[-face]_sdxl_vit-h   Apache-2.0  (2 × 0.85 GB)
  h94/IP-Adapter models/image_encoder (OpenCLIP ViT-H-14)         MIT         (2.5 GB)

The IP-Adapter weights are trained for SDXL; SSD-1B is a distilled SDXL whose 68 attention
layers keep SDXL's layer names, so the adapter layers are mapped by name (`ssd1b_state`).
Identity transfer is approximate: faces can still drift — compare with the approved sheet.

CLOUD ONLY: refused on machines with < 14 GB RAM (the 8 GB laptop never generates images).
Peak RAM ~12 GB: the image encoder runs first and is freed before the pipeline is loaded.
"""
from __future__ import annotations

import gc
import os
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

MODELS = {
    "controlnet-openpose": {"repo": "xinsir/controlnet-openpose-sdxl-1.0", "licence": "Apache-2.0"},
    "ip-adapter-plus": {"repo": "h94/IP-Adapter", "file": "sdxl_models/ip-adapter-plus_sdxl_vit-h.safetensors", "licence": "Apache-2.0"},
    "ip-adapter-plus-face": {"repo": "h94/IP-Adapter", "file": "sdxl_models/ip-adapter-plus-face_sdxl_vit-h.safetensors", "licence": "Apache-2.0"},
    "image-encoder": {"repo": "h94/IP-Adapter", "subfolder": "models/image_encoder", "licence": "MIT (OpenCLIP ViT-H-14)"},
    "sdxl-unet-config": {"repo": "stabilityai/stable-diffusion-xl-base-1.0", "file": "unet/config.json",
                         "licence": "config only (layer names for the mapping)"},
}
MIN_TOTAL_RAM_GB = 14.0

# OpenPose COCO-18: nose, neck, Rsho, Relb, Rwri, Lsho, Lelb, Lwri, Rhip, Rknee, Rank, Lhip, Lknee,
# Lank, Reye, Leye, Rear, Lear  (x, y in 0..1 of the image; None = not visible)
LIMBS = [(2, 3), (2, 6), (3, 4), (4, 5), (6, 7), (7, 8), (2, 9), (9, 10), (10, 11), (2, 12), (12, 13), (13, 14),
         (2, 1), (1, 15), (15, 17), (1, 16), (16, 18)]
COLOURS = [(255, 0, 0), (255, 85, 0), (255, 170, 0), (255, 255, 0), (170, 255, 0), (85, 255, 0), (0, 255, 0),
           (0, 255, 85), (0, 255, 170), (0, 255, 255), (0, 170, 255), (0, 85, 255), (0, 0, 255), (85, 0, 255),
           (170, 0, 255), (255, 0, 255), (255, 0, 170), (255, 0, 85)]


def check_machine() -> None:
    """Refuse on small machines (the laptop profile must never run image generation)."""
    try:
        import psutil
        total = psutil.virtual_memory().total / 2 ** 30
    except ImportError:
        total = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2 ** 30
    if total < MIN_TOTAL_RAM_GB:
        raise SystemExit(f"[posed] refused: {total:.1f} GB RAM (needs >= {MIN_TOTAL_RAM_GB} GB; cloud only)")


def skeleton(kp: list, size: tuple[int, int], flip: bool = False, width: int = 8) -> Image.Image:
    """Draw an OpenPose control image from 18 keypoints."""
    w, h = size
    im = np.zeros((h, w, 3), np.uint8)
    pts = [None if p is None else (int((1 - p[0] if flip else p[0]) * w), int(p[1] * h)) for p in kp]
    for i, (a, b) in enumerate(LIMBS):
        pa, pb = pts[a - 1], pts[b - 1]
        if pa and pb:
            cv2.line(im, pa, pb, tuple(int(c * .6) for c in COLOURS[i]), width, cv2.LINE_AA)
    for i, p in enumerate(pts):
        if p:
            cv2.circle(im, p, max(4, width - 2), COLOURS[i], -1, cv2.LINE_AA)
    return Image.fromarray(im)


def _file(key: str) -> str:
    from huggingface_hub import hf_hub_download
    m = MODELS[key]
    return hf_hub_download(m["repo"], m["file"])


def ssd1b_state(adapter_key: str, unet) -> dict:
    """IP-Adapter state dict re-indexed from SDXL's attention layers onto this UNet's (by layer name)."""
    import json

    from accelerate import init_empty_weights
    from diffusers import UNet2DConditionModel
    from safetensors.torch import load_file
    raw = load_file(_file(adapter_key))
    sd = {"image_proj": {}, "ip_adapter": {}}
    for k, v in raw.items():
        head, rest = k.split(".", 1)
        sd[head][rest] = v
    with init_empty_weights():
        sdxl = UNet2DConditionModel.from_config(json.loads(Path(_file("sdxl-unet-config")).read_text()))
    sdxl_idx = {n: i for i, n in enumerate(sdxl.attn_processors)}
    out = {}
    for j, name in enumerate(unet.attn_processors):
        if name.endswith("attn1.processor"):
            continue
        i = sdxl_idx[name]                       # KeyError = an unknown architecture: stop rather than guess
        for p in ("to_k_ip.weight", "to_v_ip.weight"):
            out[f"{j}.{p}"] = sd["ip_adapter"][f"{i}.{p}"]
    return {"image_proj": sd["image_proj"], "ip_adapter": out}


def encode_refs(refs: list[list[Image.Image]], dtype=None) -> list:
    """CLIP hidden states for each adapter's reference images (+ the unconditional ones), then free the encoder."""
    import torch
    from huggingface_hub import snapshot_download
    from transformers import CLIPImageProcessor, CLIPVisionModelWithProjection
    root = snapshot_download(MODELS["image-encoder"]["repo"], allow_patterns=["models/image_encoder/*"])
    enc = CLIPVisionModelWithProjection.from_pretrained(Path(root) / "models/image_encoder")
    proc = CLIPImageProcessor()
    out = []
    with torch.no_grad():
        for imgs in refs:
            px = proc(images=imgs, return_tensors="pt").pixel_values
            pos = enc(px, output_hidden_states=True).hidden_states[-2]            # (n, 257, 1280)
            neg = enc(torch.zeros_like(px), output_hidden_states=True).hidden_states[-2]
            e = torch.stack([neg, pos], 0)                                        # (2, n, 257, 1280): CFG order
            out.append(e.to(dtype) if dtype is not None else e)
    del enc
    gc.collect()
    return out


_PIPE = None


def pipeline(adapters: tuple[str, ...] = ("ip-adapter-plus", "ip-adapter-plus-face")):
    """SSD-1B + ControlNet OpenPose (txt2img) with the IP-Adapters attached (no image encoder in memory)."""
    global _PIPE
    if _PIPE is not None:
        return _PIPE
    check_machine()
    from diffusers import ControlNetModel, StableDiffusionXLControlNetPipeline

    from studio.production import images
    base = images._pipeline("ssd-1b")
    cn = ControlNetModel.from_pretrained(MODELS["controlnet-openpose"]["repo"], torch_dtype=base.unet.dtype)
    keep = ("vae", "text_encoder", "text_encoder_2", "tokenizer", "tokenizer_2", "unet", "scheduler")
    p = StableDiffusionXLControlNetPipeline(controlnet=cn, **{k: v for k, v in base.components.items() if k in keep})
    p.unet._load_ip_adapter_weights([ssd1b_state(a, p.unet) for a in adapters])
    p.set_progress_bar_config(disable=True)
    _PIPE = p
    return p


def generate(prompt: str, negative: str, pose: Image.Image, embeds: list, out: Path, seed: int,
             ip_scales: tuple[float, ...] = (0.6, 0.5), control_scale: float = 0.9, steps: int = 28,
             cfg: float = 6.0) -> Path:
    """One figure. `embeds` from encode_refs (same order as the adapters)."""
    import torch
    p = pipeline()
    p.set_ip_adapter_scale(list(ip_scales))
    t = time.time()
    w, h = pose.size
    im = p(prompt=prompt, negative_prompt=negative, image=pose, controlnet_conditioning_scale=control_scale,
           ip_adapter_image_embeds=[e.to(p.unet.dtype) for e in embeds], num_inference_steps=steps,
           guidance_scale=cfg, width=w, height=h, generator=torch.Generator("cpu").manual_seed(seed)).images[0]
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out)
    pose.save(out.with_name(out.stem + "_pose.png"))
    print(f"[posed] {out.name} ({time.time() - t:.0f}s)", flush=True)
    return out


def face_crop(img: Image.Image, center: tuple[float, float], size: float = 0.2) -> Image.Image:
    """Square 512 px crop around a face: centre and side as fractions of the image width."""
    W, H = img.size
    cx, cy, s = center[0] * W, center[1] * H, size * W
    return img.crop((int(cx - s / 2), int(cy - s / 2), int(cx + s / 2), int(cy + s / 2))).resize((512, 512), Image.LANCZOS)
