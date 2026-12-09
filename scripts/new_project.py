#!/usr/bin/env python3
"""Create a new video project from a genre template.

  python3 scripts/new_project.py <slug> --type <type> [--title "..."] [--format shorts]

Types: telugu-story, mahabharata-episode, devotional, youtube-short, cinematic-story

Creates projects/<slug>/ with project.json and empty images/ audio/ music/
videos/ folders. Drop your media in, edit project.json, then run:

  python3 scripts/produce.py projects/<slug>/project.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.studio import ROOT, log  # noqa: E402

TEMPLATES = ROOT / "templates" / "projects"


def main() -> None:
    types = sorted(p.stem for p in TEMPLATES.glob("*.json"))
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slug", help="folder name, e.g. mahabharata-ep01 (lowercase, dashes)")
    ap.add_argument("--type", required=True, choices=types)
    ap.add_argument("--title", help="video title (Telugu is fine)")
    ap.add_argument("--format", choices=["youtube", "shorts", "square"], help="override the template's format")
    a = ap.parse_args()

    dest = ROOT / "projects" / a.slug
    pj = dest / "project.json"
    if pj.exists():
        raise SystemExit(f"{pj} already exists — not overwriting. Edit it, or pick another slug.")
    text = (TEMPLATES / f"{a.type}.json").read_text(encoding="utf-8")
    title = a.title or a.slug.replace("-", " ").title()
    text = text.replace("__TITLE__", title.replace('"', '\\"')).replace("__SLUG__", a.slug)
    cfg = json.loads(text)
    if a.format:
        cfg["format"] = a.format
    for sub in ("images", "audio", "music", "videos", "sfx"):
        (dest / sub).mkdir(parents=True, exist_ok=True)
    pj.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    needed = sorted({v for s in cfg.get("scenes", []) for k, v in s.items() if k in ("image", "video", "narration")}
                    | {cfg[k] for k in ("narration",) if cfg.get(k)}
                    | ({cfg["music"]["file"]} if cfg.get("music", {}).get("file") else set()))
    log(f"created {pj}")
    print(f"Project: {pj}\nAdd these files (or edit project.json to match yours):")
    for n in needed:
        print(f"  projects/{a.slug}/{n}")
    print(f"Then: python3 scripts/produce.py projects/{a.slug}/project.json")


if __name__ == "__main__":
    main()
