#!/usr/bin/env python3
"""Pack the Kaggle input for the Ep3 AI-video PoC — ONLY user-approved first frames.

  python3 poc/ep3/vtest_pack.py c1_follow=v1a c2_lifeforce=v2b c3_wake=v3a
  -> output/HKstories-ep3-vtest-kaggle-input.zip  (frames/ 832x480, refs/ approved Ep3 masters, clips.json
     with attempts_used = the cross-session attempt ledger <data>/projects/ep3-savitri/vtest/attempts.json)
Upload the zip to Kaggle as a private Dataset named 'hk-ep3-vtest'.
"""
from __future__ import annotations

import json, sys, zipfile, io
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
PD = ROOT / "data/projects/ep3-savitri"
REFS = json.loads((Path(__file__).with_name("refs.json")).read_text())
CFG = json.loads((Path(__file__).with_name("vtest_clips.json")).read_text())


def fit(im: Image.Image, w: int, h: int) -> Image.Image:
    im = im.convert("RGB"); s = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    l, t = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((l, t, l + w, t + h))


def main() -> None:
    choice = dict(a.split("=", 1) for a in sys.argv[1:])
    clips = {c["id"]: c for c in CFG["clips"]}
    if set(choice) != set(clips):
        sys.exit(f"give an approved frame for every clip: {', '.join(f'{k}=<{"|".join(c['frame_options'])}>' for k, c in clips.items())}")
    w, h = CFG["size"]; out = ROOT / "output/HKstories-ep3-vtest-kaggle-input.zip"
    man = dict(CFG); man["clips"] = []
    ledger = PD / "vtest/attempts.json"          # attempts used so far (updated by vtest_measure.py)
    man["attempts_used"] = json.loads(ledger.read_text()) if ledger.exists() else {cid: 0 for cid in clips}
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        def put(name, im):
            if name in z.namelist(): return   # a reference shared by two clips is stored once
            b = io.BytesIO(); im.save(b, "PNG"); z.writestr(name, b.getvalue())
        for cid, c in clips.items():
            fid = choice[cid]
            if fid not in c["frame_options"]:
                sys.exit(f"{cid}: {fid} is not one of {c['frame_options']}")
            put(f"frames/{cid}.png", fit(Image.open(PD / "vtest/frames" / f"{fid}.png"), w, h))
            refs = []
            for who in c["refs"]:
                im = Image.open(PD / "characters" / REFS[who][0]).convert("RGB")
                im.thumbnail((832, 832)); put(f"refs/{who}.png", im); refs.append(f"refs/{who}.png")
            man["clips"].append(dict(c, first_frame=f"frames/{cid}.png", approved_frame=fid, ref_files=refs))
        z.writestr("clips.json", json.dumps(man, indent=1, ensure_ascii=False))
    print(out, f"{out.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
