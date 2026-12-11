#!/usr/bin/env python3
"""Ep1 scene 6-7 test: two props for the cut-out battle panels (boulder, uprooted tree). Local SSD-1B, one job."""
import json, os, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
from studio import config, runtime  # noqa: E402
config.use_model_cache()
from studio.production import images  # noqa: E402
SPEC = json.loads(Path(__file__).with_name("characters.json").read_text(encoding="utf-8"))
OUT = config.project_dir("ep1-jambavan-krishna") / "test67" / "props"
PROPS = [("boulder", "one huge jagged grey boulder, single rock, plain light grey background, " + SPEC["style"], 151),
         ("tree", "one uprooted tree with trunk, branches and roots, plain light grey background, " + SPEC["style"], 152)]
with runtime.JobLock("ep1 test67 props"):
    for pid, prompt, seed in PROPS:
        ok, av = runtime.wait_for_memory(7.0, wait_s=120)
        if not ok:
            raise SystemExit(f"only {av:.1f} GB RAM free")
        m = images.generate(prompt, OUT / f"{pid}.png", model=SPEC["model"],
                            negative=SPEC["negative"] + ", person, animal", seed=seed, width=1024, height=1024, steps=24,
                            cfg=6.5, style=False)
        print(f"[ep1] props/{pid}: {m.get('seconds')}s", flush=True)
