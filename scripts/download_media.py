#!/usr/bin/env python3
"""Download a video/audio you are AUTHORISED to use (your own uploads,
Creative-Commons / public-domain material, or content you have a licence for)
with yt-dlp, and record its source + licence next to the file.

You must pass --i-have-rights; the script refuses otherwise. Respect each
site's terms of service.

Examples
--------
  python3 scripts/download_media.py URL --i-have-rights --license "CC-BY 4.0"
  python3 scripts/download_media.py URL --i-have-rights --audio-only -o assets/music
  python3 scripts/download_media.py URL --info          # metadata only, no download
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.studio import ROOT, log, require  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url")
    ap.add_argument("-o", "--outdir", default=str(ROOT / "assets" / "videos"))
    ap.add_argument("--audio-only", action="store_true")
    ap.add_argument("--max-height", type=int, default=1080)
    ap.add_argument("--i-have-rights", action="store_true", help="confirm you may use this media")
    ap.add_argument("--license", default="", help="licence / permission note to store with the file")
    ap.add_argument("--info", action="store_true", help="print metadata only")
    a = ap.parse_args()
    ytdlp = require("yt-dlp")
    if a.info:
        out = subprocess.run([ytdlp, "-J", "--no-warnings", a.url], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if out.returncode:
            raise SystemExit(out.stderr)
        j = json.loads(out.stdout)
        for k in ("title", "uploader", "duration", "license", "webpage_url"):
            print(f"{k}: {j.get(k)}")
        return
    if not a.i_have_rights:
        raise SystemExit("Refusing: pass --i-have-rights to confirm you are authorised to use this media.")
    outdir = Path(a.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    tmpl = str(outdir / "%(title).80s_%(id)s.%(ext)s")
    if a.audio_only:
        fmt = ["-f", "bestaudio/best", "-x", "--audio-format", "mp3"]
    else:
        fmt = ["-f", f"bv*[height<={a.max_height}]+ba/b[height<={a.max_height}]/b", "--merge-output-format", "mp4"]
    cmd = [ytdlp, *fmt, "--write-info-json", "--no-playlist", "--restrict-filenames", "-o", tmpl,
           "--print", "after_move:filepath", a.url]
    log("$ " + " ".join(cmd))
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode:
        raise SystemExit(proc.stderr[-2000:])
    path = Path(proc.stdout.strip().splitlines()[-1])
    (path.parent / (path.name + ".source.json")).write_text(json.dumps({
        "url": a.url, "downloaded": date.today().isoformat(), "license_note": a.license,
        "user_confirmed_rights": True}, indent=2), encoding="utf-8")
    log(f"downloaded {path}")
    print(path)


if __name__ == "__main__":
    main()
