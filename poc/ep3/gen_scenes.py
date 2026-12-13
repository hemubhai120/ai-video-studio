#!/usr/bin/env python3
"""Ep3 full video: one illustration per shot in scenes_full.SHOTS (same method as Ep2: SSD-1B + IP-Adapter Plus
(body) + Plus-Face from the APPROVED references listed in refs.json). Resumable; existing images are kept.

  python3 poc/ep3/gen_scenes.py [SHOT_ID ...]     -> <data>/projects/ep3-savitri/scenes/<id>.png
"""
from __future__ import annotations

import gc, json, os, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("HKSTORIES_DATA", str(ROOT / "data")); os.environ.setdefault("HF_HUB_OFFLINE", "1")
WT = Path(os.environ.get("CINEMATIC_WT", ROOT.parent / "cinematic-wt"))
for p in (ROOT, WT, Path(__file__).parent):
    sys.path.insert(0, str(p))
from PIL import Image  # noqa: E402
from studio import config  # noqa: E402
config.use_model_cache()
from studio.production import images, posed  # noqa: E402
import scenes_full as SF  # noqa: E402

PD = config.project_dir("ep3-savitri")
CH, OUT = PD / "characters", PD / "scenes"
REFS = json.loads((Path(__file__).with_name("refs.json")).read_text())   # who -> [master, [cx, cy], side, body, face]
STYLE = "epic Indian mythology digital painting, cinematic, painterly, golden rim light, detailed face"
W, H, STEPS, CFG = 1344, 768, 24, 6.0


def refs(who):
    m, c, s, _, _ = REFS[who]
    im = Image.open(CH / m).convert("RGB")
    body = im.resize((768, 768 * im.height // im.width)).crop((0, 0, 768, 768))
    face = posed.face_crop(im, tuple(c), s)
    body.save(OUT / f"ref_{who}_body.png"); face.save(OUT / f"ref_{who}_face.png")
    return body, face


def main() -> None:
    only = set(sys.argv[1:])
    OUT.mkdir(parents=True, exist_ok=True)
    force = os.environ.get("FORCE") == "1"   # FORCE=1: redo listed shots even if they exist
    todo = [s for s in SF.SHOTS if (not only or s[0] in only) and (force or not (OUT / f"{s[0]}.png").exists())]
    if not todo:
        print("nothing to do"); return
    names = sorted({s[4] for s in todo if s[4]})
    pairs = {w: refs(w) for w in names}
    bodies = [pairs[w][0] for w in names] or [Image.new("RGB", (512, 512), (128, 128, 128))]
    faces = [pairs[w][1] for w in names] or bodies
    eb, ef = posed.encode_refs([bodies, faces]); gc.collect()
    import torch
    base = images._pipeline("ssd-1b")
    base.unet._load_ip_adapter_weights([posed.ssd1b_state(a, base.unet) for a in ("ip-adapter-plus", "ip-adapter-plus-face")])
    log = OUT / "generation_log.json"
    rec = json.loads(log.read_text()) if log.exists() else {}
    for sid, line, _f0, _f1, who, prompt, seed, _mv, _fx in todo:
        k = names.index(who) if who in names else 0
        sb, sf = (REFS[who][3], REFS[who][4]) if who else (0.0, 0.0)
        base.set_ip_adapter_scale([sb, sf])
        full = f"{prompt}, {STYLE}"
        neg = SF.negative((sid, line, 0, 0, who))
        t = time.time()
        im = base(prompt=full, negative_prompt=neg, num_inference_steps=STEPS, guidance_scale=CFG, width=W, height=H,
                  ip_adapter_image_embeds=[eb[:, k:k + 1].to(base.unet.dtype), ef[:, k:k + 1].to(base.unet.dtype)],
                  generator=torch.Generator("cpu").manual_seed(seed)).images[0]
        im.save(OUT / f"{sid}.png")
        rec[sid] = {"line": line, "prompt": full, "negative": neg, "seed": seed, "who": who, "ip_scales": [sb, sf],
                    "steps": STEPS, "cfg": CFG, "size": [W, H],
                    "model": "segmind/SSD-1B (Apache-2.0) + h94/IP-Adapter plus, plus-face (Apache-2.0)",
                    "seconds": round(time.time() - t)}
        log.write_text(json.dumps(rec, indent=1, ensure_ascii=False))
        print(f"[scene] {sid} {who} {time.time() - t:.0f}s", flush=True)


if __name__ == "__main__":
    main()
