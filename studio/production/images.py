#!/usr/bin/env python3
"""Free, local still-image generation (CPU or GPU) with a result cache.

Only commercially usable open models are allowed here (see MODELS). Each image
gets a .meta.json sidecar recording model, licence, prompt, seed and timing, so
every published frame is traceable. Identical requests are served from the
cache in <data>/cache/images and never generated twice.

Examples
--------
  python3 -m studio.production.images --prompt "octopus on a coral reef, cinematic" -o out.png
  python3 -m studio.production.images --storyboard <data>/projects/x/storyboard.json   # all scenes
  python3 -m studio.production.images --prompt "..." --model sdxl --steps 25 --bench
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import time
from pathlib import Path

from studio import config

# Commercial-use status was checked in Z0 (docs/Z0_BENCHMARKS.md). Do not add
# non-commercial models (e.g. FLUX.1-dev, SDXL-Turbo, SD3 research licences).
MODELS = {
    "ssd-1b": {"repo": "segmind/SSD-1B", "licence": "Apache-2.0", "variant": "fp16"},
    "sdxl": {"repo": "stabilityai/stable-diffusion-xl-base-1.0",
             "licence": "CreativeML Open RAIL++-M (use restrictions in Attachment A)", "variant": "fp16"},
}

DEFAULT_NEGATIVE = ("text, watermark, logo, signature, caption, letters, blurry, lowres, jpeg artifacts, "
                    "deformed, disfigured, extra limbs, cartoon, anime, illustration, painting, oversaturated")
STYLE_SUFFIX = ("cinematic still, photorealistic, 3d render quality, dramatic volumetric lighting, "
                "shallow depth of field, 35mm film look, highly detailed, 8k")

_PIPES: dict = {}


def _pipeline(model: str):
    if model in _PIPES:
        return _PIPES[model]
    config.use_model_cache()
    import torch
    from diffusers import DPMSolverMultistepScheduler, StableDiffusionXLPipeline
    spec = MODELS[model]
    cuda = torch.cuda.is_available()
    dtype = torch.float16 if cuda else torch.bfloat16  # bf16 is fast on CPUs with AMX/AVX512-BF16
    pipe = StableDiffusionXLPipeline.from_pretrained(spec["repo"], torch_dtype=dtype, variant=spec["variant"],
                                                     use_safetensors=True)
    pipe.scheduler = DPMSolverMultistepScheduler.from_config(pipe.scheduler.config, use_karras_sigmas=True)
    pipe.to("cuda" if cuda else "cpu")
    pipe.set_progress_bar_config(disable=True)
    _PIPES[model] = pipe
    return pipe


def cache_key(model: str, prompt: str, negative: str, seed: int, w: int, h: int, steps: int, cfg: float) -> str:
    raw = json.dumps([model, prompt, negative, seed, w, h, steps, cfg], ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()[:20]


def generate(prompt: str, out: Path, model: str = "ssd-1b", negative: str = DEFAULT_NEGATIVE,
             seed: int = 1, width: int = 768, height: int = 1344, steps: int = 20, cfg: float = 6.0,
             style: bool = True) -> dict:
    full = f"{prompt}, {STYLE_SUFFIX}" if style else prompt
    key = cache_key(model, full, negative, seed, width, height, steps, cfg)
    cdir = config.sub("cache", "images")
    cached = cdir / f"{key}.png"
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if cached.exists():
        shutil.copyfile(cached, out)
        meta = json.loads((cdir / f"{key}.meta.json").read_text(encoding="utf-8"))
        meta["cache_hit"] = True
    else:
        import torch
        pipe = _pipeline(model)
        t0 = time.time()
        g = torch.Generator("cpu").manual_seed(seed)
        img = pipe(prompt=full, negative_prompt=negative, width=width, height=height,
                   num_inference_steps=steps, guidance_scale=cfg, generator=g).images[0]
        secs = round(time.time() - t0, 1)
        img.save(cached)
        meta = {"model": model, "repo": MODELS[model]["repo"], "licence": MODELS[model]["licence"],
                "prompt": full, "negative": negative, "seed": seed, "width": width, "height": height,
                "steps": steps, "cfg": cfg, "seconds": secs, "device": str(pipe.device),
                "ai_generated": True, "created": time.strftime("%Y-%m-%dT%H:%M:%S")}
        (cdir / f"{key}.meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        shutil.copyfile(cached, out)
        meta["cache_hit"] = False
    out.with_suffix(".meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta


def missing(path: Path) -> list[tuple[str, Path]]:
    """Generated-image scenes whose image file is not in the project yet (no model loaded)."""
    sb = json.loads(Path(path).read_text(encoding="utf-8"))
    pdir = Path(path).parent
    return [(sc["id"], pdir / sc["visual"]["asset"]) for sc in sb["scenes"]
            if sc.get("visual", {}).get("source") == "generated" and not (pdir / sc["visual"]["asset"]).exists()]


def from_storyboard(path: Path, model: str, steps: int, force_ids: set[str] | None = None) -> list[dict]:
    sb = json.loads(Path(path).read_text(encoding="utf-8"))
    pdir = Path(path).parent
    w, h = (768, 1344) if sb.get("format", "shorts") == "shorts" else (1344, 768)
    results = []
    for sc in sb["scenes"]:
        v = sc.get("visual", {})
        if v.get("source") != "generated":
            continue
        out = pdir / v["asset"]
        if out.exists() and not (force_ids and sc["id"] in force_ids):
            print(f"[images] {sc['id']}: exists, skip")
            continue
        meta = generate(v["prompt"], out, model=model, seed=int(v.get("seed", 1)), width=w, height=h, steps=steps,
                        negative=v.get("negative", DEFAULT_NEGATIVE))
        print(f"[images] {sc['id']}: {meta['seconds']} s{' (cache)' if meta['cache_hit'] else ''} -> {out}",
              flush=True)
        results.append({"id": sc["id"], **meta})
    return results


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--prompt")
    ap.add_argument("--storyboard", type=Path)
    ap.add_argument("-o", "--out", type=Path, default=Path("image.png"))
    ap.add_argument("--model", default="ssd-1b", choices=sorted(MODELS))
    ap.add_argument("--steps", type=int, default=20)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--width", type=int, default=768)
    ap.add_argument("--height", type=int, default=1344)
    ap.add_argument("--only", default="", help="comma list of scene ids to (re)generate")
    a = ap.parse_args()
    if a.storyboard:
        from_storyboard(a.storyboard, a.model, a.steps, set(filter(None, a.only.split(","))) or None)
    elif a.prompt:
        m = generate(a.prompt, a.out, a.model, seed=a.seed, width=a.width, height=a.height, steps=a.steps)
        print(json.dumps({k: m[k] for k in ("seconds", "cache_hit", "device", "licence")}))
    else:
        ap.error("--prompt or --storyboard required")


if __name__ == "__main__":
    main()
