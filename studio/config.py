"""Where large files live (outside git) and shared paths.

Data root resolution (first match wins):
  1. environment variable HKSTORIES_DATA
  2. "data_root" in <repo>/studio.local.json   (gitignored, per machine)
  3. <repo>/data                               (gitignored default)

Layout under the data root (everything relative, so the whole folder can be
moved between a PC and an external HDD and only the setting above changes):

  projects/<slug>/   brief, research, script, storyboard, media, project.json
  library/           reusable images / narration / music, with .meta.json sidecars
  models/hf/         Hugging Face model cache (HF_HOME)
  renders/<slug>/    final outputs (produce.py output_dir)
  cache/images/      generation cache keyed by model+prompt+seed+size+steps
  jobs/active/<id>/  the one video being made (studio/jobs.py); jobs/reports/ small reports
  keep/              things marked permanent with `studio keep` (never cleaned)
"""
from __future__ import annotations

import json
import os
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def data_root() -> Path:
    env = os.environ.get("HKSTORIES_DATA")
    if env:
        root = Path(env).expanduser()
    else:
        local = REPO / "studio.local.json"
        root = REPO / "data"
        if local.exists():
            cfg = json.loads(local.read_text(encoding="utf-8-sig"))  # tolerate a BOM (Windows editors)
            if cfg.get("data_root"):
                root = Path(cfg["data_root"]).expanduser()
    try:
        root.mkdir(parents=True, exist_ok=True)
    except OSError as e:  # e.g. a D:\ drive that does not exist on this machine
        raise SystemExit(f"[studio] data root '{root}' cannot be created ({e.strerror or e}). "
                         "Fix \"data_root\" in studio.local.json (or HKSTORIES_DATA) — "
                         "setup_windows.ps1 -DataRoot <folder> corrects it.") from None
    if not root.is_dir():
        raise SystemExit(f"[studio] data root '{root}' is not a folder")
    return root.resolve()


def sub(*parts: str) -> Path:
    p = data_root().joinpath(*parts)
    p.mkdir(parents=True, exist_ok=True)
    return p


def use_model_cache() -> Path:
    """Point Hugging Face caches into the data root (call before importing HF libs)."""
    hf = sub("models", "hf")
    os.environ.setdefault("HF_HOME", str(hf))
    # Plain HTTPS downloads (the Xet client needs extra hosts that are not allow-listed here).
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    return hf


def project_dir(slug: str) -> Path:
    return sub("projects", slug)


def profile() -> dict:
    """Selected hardware profile (config/profiles/<name>.json) — one loader shared with
    Phase 1 (scripts/lib/studio.hardware_profile). {} when none is selected."""
    import sys
    if str(REPO / "scripts") not in sys.path:
        sys.path.insert(0, str(REPO / "scripts"))
    from lib.studio import hardware_profile
    return hardware_profile()
