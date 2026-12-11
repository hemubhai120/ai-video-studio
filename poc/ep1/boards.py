#!/usr/bin/env python3
"""Reference boards for Ep1: one board per character (chosen master + turnaround sheet + other candidates
+ palette swatches sampled from the chosen master) and a contact sheet of every candidate.

  python3 poc/ep1/boards.py        # reads characters/selection.json
Output: characters/<id>/BOARD_<id>.jpg, characters/ALL_CANDIDATES.jpg (also copied to output/HKstories-ep1-prep/)
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from studio import config  # noqa: E402

SLUG = "ep1-jambavan-krishna"
SPEC = json.loads(Path(__file__).with_name("characters.json").read_text(encoding="utf-8"))
FONT = ROOT / "assets" / "fonts"


def font(size: int):
    for name in ("NotoSans-Bold.ttf", "NotoSans-Regular.ttf"):
        for p in FONT.rglob(name):
            return ImageFont.truetype(str(p), size)
    return ImageFont.load_default()


def palette(img: Image.Image, n: int = 6) -> list[tuple[int, int, int]]:
    q = img.convert("RGB").resize((160, 230)).quantize(colors=n, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette()[: n * 3]
    counts = sorted(q.getcolors(), reverse=True)
    return [tuple(pal[i * 3:i * 3 + 3]) for _, i in counts]


def fit(img: Image.Image, h: int) -> Image.Image:
    return img.resize((round(img.width * h / img.height), h), Image.LANCZOS)


def main() -> None:
    cdir = config.project_dir(SLUG) / "characters"
    sel = json.loads((cdir / "selection.json").read_text(encoding="utf-8"))
    out = ROOT / "output" / "HKstories-ep1-prep"
    out.mkdir(parents=True, exist_ok=True)
    f_big, f_small = font(34), font(22)
    for cid, c in SPEC["characters"].items():
        s = sel[cid]
        master = Image.open(cdir / cid / s["master"]).convert("RGB")
        board = Image.new("RGB", (2400, 1700), (24, 22, 28))
        d = ImageDraw.Draw(board)
        d.text((40, 24), f"{c['name']}  —  master: {s['master']}" + (f"  ·  sheet: {s['sheet']}" if s.get("sheet") else ""),
               font=f_big, fill=(240, 220, 170))
        m = fit(master, 1180)
        board.paste(m, (40, 90))
        x = 40 + m.width + 40
        if s.get("sheet"):
            sh = Image.open(cdir / cid / s["sheet"]).convert("RGB")
            sh = sh.resize((2400 - x - 40, round(sh.height * (2400 - x - 40) / sh.width)))
            board.paste(sh, (x, 90))
            y = 90 + sh.height + 30
        else:
            y = 90
        others = [p for p in sorted((cdir / cid).glob("master_s*.png")) if p.name != s["master"]]
        ox = x
        for p in others[:4]:
            t = fit(Image.open(p).convert("RGB"), 330)
            board.paste(t, (ox, y))
            d.text((ox, y + 335), f"candidate {p.stem}", font=f_small, fill=(170, 170, 170))
            ox += t.width + 20
        y += 380
        d.text((x, y), "palette (sampled from the master):", font=f_small, fill=(200, 200, 200))
        for i, col in enumerate(palette(master)):
            d.rectangle([x + i * 110, y + 34, x + i * 110 + 96, y + 110], fill=col)
            d.text((x + i * 110, y + 116), "#%02X%02X%02X" % col, font=f_small, fill=(200, 200, 200))
        import textwrap
        for i, ln in enumerate(textwrap.wrap("Locked prompt: " + c["identity"], 150)):
            d.text((40, 1520 + i * 34), ln, font=f_small, fill=(200, 200, 200))
        d.text((40, 1640), "AI-generated illustration (SSD-1B, Apache-2.0, local). Reference only — not footage.",
               font=f_small, fill=(150, 150, 150))
        p = cdir / cid / f"BOARD_{cid}.jpg"
        board.save(p, quality=90)
        shutil.copyfile(p, out / p.name)
    # all candidates
    tiles = []
    for cid in SPEC["characters"]:
        for p in sorted((cdir / cid).glob("master_s*.png")):
            t = fit(Image.open(p).convert("RGB"), 420)
            dd = ImageDraw.Draw(t)
            mark = "  ★ chosen" if p.name == sel[cid]["master"] else ""
            dd.rectangle([0, 0, t.width, 30], fill=(0, 0, 0))
            dd.text((6, 2), f"{cid}/{p.stem}{mark}", font=font(20), fill=(255, 220, 120) if mark else (230, 230, 230))
            tiles.append(t)
    cols = 6
    W = max(t.width for t in tiles)
    sheet = Image.new("RGB", (cols * W, ((len(tiles) + cols - 1) // cols) * 420), (20, 20, 20))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % cols) * W, (i // cols) * 420))
    sheet.save(cdir / "ALL_CANDIDATES.jpg", quality=88)
    shutil.copyfile(cdir / "ALL_CANDIDATES.jpg", out / "ALL_CANDIDATES.jpg")
    print("[ep1] boards written")


if __name__ == "__main__":
    main()
