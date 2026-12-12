#!/usr/bin/env python3
"""Generate Ep2 master character references locally (SSD-1B, Apache-2.0, free, CPU).

Respects the studio safeguards: one job at a time (JobLock in the data root), a RAM
check before each image, offline model loading (never downloads), result cache.
Output: <data>/projects/ep2-yaksha-prashna/characters/<id>/{master_s<seed>.png, sheet_s<seed>.png}

  python3 poc/ep2/gen_refs.py               # all characters
  python3 poc/ep2/gen_refs.py --only krishna --kind master --steps 24
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("HF_HUB_OFFLINE", "1")  # use the cached model only; never download

from studio import config, runtime  # noqa: E402

config.use_model_cache()  # HF_HOME must be set before diffusers/huggingface_hub are imported
from studio.production import images  # noqa: E402

import os
SPEC_FILE = os.environ.get("EP2_SPEC", "characters.json")   # e.g. characters_v2.json (iconic-props design)
SPEC = json.loads((Path(__file__).with_name(SPEC_FILE)).read_text(encoding="utf-8"))
VTAG = "" if SPEC_FILE == "characters.json" else Path(SPEC_FILE).stem.split("_")[-1]
SLUG = "ep2-yaksha-prashna"
NEED_GB = 7.0
NEED_LOADED_GB = 2.5   # headroom once the model is resident


def prompts(cid: str, kind: str) -> tuple[str, int, int]:
    c = SPEC["characters"][cid]
    if kind == "master":
        return f"{c['identity']}, {c['master_scene']}, {SPEC['style']}", 832, 1216
    return f"{SPEC['sheet_suffix']}, {c['identity']}, {SPEC['sheet_style']}", 1344, 768


def token_count(text: str) -> int:
    """CLIP tokens incl. start/end; SDXL silently drops everything past 77."""
    config.use_model_cache()
    from transformers import CLIPTokenizer
    tok = CLIPTokenizer.from_pretrained(images.MODELS[SPEC["model"]]["repo"], subfolder="tokenizer")
    return len(tok(text)["input_ids"])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", nargs="*", help="character ids")
    ap.add_argument("--kind", choices=["master", "sheet", "both"], default="both")
    ap.add_argument("--steps", type=int, default=24)
    ap.add_argument("--cfg", type=float, default=6.5)
    ap.add_argument("--check", action="store_true", help="only check every prompt fits 77 CLIP tokens")
    a = ap.parse_args()
    out_root = config.project_dir(SLUG) / "characters" / VTAG
    ids = a.only or list(SPEC["characters"])
    kinds = ["master", "sheet"] if a.kind == "both" else [a.kind]
    if a.check:
        bad = 0
        for cid, c in SPEC["characters"].items():
            for kind in ("master", "sheet"):
                n = token_count(prompts(cid, kind)[0])
                bad += n > 77
                print(f"{cid:15s} {kind:6s} {n:3d} tokens {'OK' if n <= 77 else 'TOO LONG (truncated)'}")
        n = token_count(SPEC["negative"])
        print(f"negative               {n:3d} tokens"); bad += n > 77
        raise SystemExit(1 if bad else 0)
    log, loaded = [], False
    with runtime.JobLock(f"ep2 character references ({','.join(ids)})"):
        for kind in kinds:
            for cid in ids:
                c = SPEC["characters"][cid]
                if kind == "sheet" and c.get("no_sheet"):
                    continue
                prompt, w, h = prompts(cid, kind)
                for seed in c["seeds"]:
                    need = NEED_GB if not loaded else NEED_LOADED_GB   # the loaded pipeline already holds its RAM
                    ok, av = runtime.wait_for_memory(need, wait_s=300)
                    if not ok:
                        raise SystemExit(f"[ep2] only {av:.1f} GB RAM free (< {need}); stopping safely")
                    out = out_root / cid / f"{kind}_s{seed}.png"
                    t = time.time()
                    meta = images.generate(prompt, out, model=SPEC["model"], negative=SPEC["negative"],
                                           seed=seed, width=w, height=h, steps=a.steps, cfg=a.cfg, style=False)
                    loaded = loaded or not meta["cache_hit"]
                    print(f"[ep2] {cid} {kind} seed {seed}: {out.name} "
                          f"({'cache' if meta['cache_hit'] else f'{time.time()-t:.0f}s'}, RAM free {runtime.available_gb():.1f} GB)",
                          flush=True)
                    log.append({"id": cid, "kind": kind, "seed": seed, "file": str(out.relative_to(out_root)),
                                "cache_hit": meta["cache_hit"], "seconds": meta.get("seconds")})
    (out_root / "generation_log.json").write_text(json.dumps(log, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
