#!/usr/bin/env python3
"""Create a YouTube thumbnail (1280x720 JPG < 2 MB) or Shorts cover
(1080x1920) with a bold Telugu/English title, outline and gradient.

Text is shaped with libraqm, so Telugu conjuncts (e.g. ప్రా, ద్ధ) render correctly.

Examples
--------
  # from an image
  python3 scripts/make_thumbnail.py --image assets/images/krishna.png \
      --title "కురుక్షేత్ర యుద్ధం" --subtitle "Mahabharata Ep. 12" -o output/thumb.jpg
  # from a frame of the video at 5.2 s, Shorts cover
  python3 scripts/make_thumbnail.py --video output/final.mp4 --at 5.2 --format shorts \
      --title "భక్తి కథ" -o output/cover.jpg
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.studio import FONTS_DIR, ensure_parent, log  # noqa: E402

from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps, features  # noqa: E402

SIZES = {"youtube": (1280, 720), "shorts": (1080, 1920), "square": (1080, 1080)}


def find_font(names: list[str]) -> str:
    for d in (FONTS_DIR, Path("/usr/share/fonts")):
        for n in names:
            hits = list(d.rglob(n))
            if hits:
                return str(hits[0])
    raise SystemExit(f"font not found: {names} (apt-get install fonts-noto-core)")


def load_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    layout = ImageFont.Layout.RAQM if features.check("raqm") else ImageFont.Layout.BASIC
    return ImageFont.truetype(path, size, layout_engine=layout)


def is_indic(ch: str) -> bool:
    return "\u0900" <= ch <= "\u0DFF"  # Devanagari .. Sinhala (Telugu = 0C00-0C7F)


def runs(text: str) -> list[tuple[str, bool]]:
    """Split text into (chunk, indic?) runs; spaces/punctuation join the current run."""
    out: list[list] = []
    for ch in text:
        kind = is_indic(ch) if ch.isalnum() or is_indic(ch) else (out[-1][1] if out else False)
        if out and out[-1][1] == kind:
            out[-1][0] += ch
        else:
            out.append([ch, kind])
    return [(a, b) for a, b in out]


class MixedFont:
    """A Telugu font + a Latin fallback, used as one font."""

    def __init__(self, indic_path: str, latin_path: str, size: int):
        self.size = size
        self.indic = load_font(indic_path, size)
        self.latin = load_font(latin_path, size)

    def pick(self, indic: bool):
        return self.indic if indic else self.latin


def text_width(draw, text: str, f: MixedFont) -> float:
    return sum(draw.textlength(chunk, font=f.pick(k)) for chunk, k in runs(text))


def draw_centered(draw, cx: int, y: int, text: str, f: MixedFont, **kw) -> None:
    x = cx - text_width(draw, text, f) / 2
    for chunk, k in runs(text):
        font = f.pick(k)
        draw.text((x, y), chunk, font=font, anchor="ls", **kw)
        x += draw.textlength(chunk, font=font)


def wrap(draw, text, font, max_w) -> list[str]:
    lines, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if text_width(draw, trial, font) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    return lines + ([cur] if cur else [])


def fit_text(draw, text, fonts, max_w, max_h, start):
    size = start
    while size > 24:
        f = MixedFont(*fonts, size)
        lines = wrap(draw, text, f, max_w)
        h = len(lines) * size * 1.25
        if h <= max_h and all(text_width(draw, l, f) <= max_w for l in lines):
            return f, lines
        size -= 6
    f = MixedFont(*fonts, size)
    return f, wrap(draw, text, f, max_w)


def make(out: str, title: str, subtitle: str = "", image: str | None = None, video: str | None = None,
         at: float = 1.0, fmt: str = "youtube", color: str = "#FFD60A", position: str = "bottom") -> str:
    W, H = SIZES[fmt]
    with tempfile.TemporaryDirectory() as td:
        if video:
            image = str(Path(td) / "frame.png")
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(at), "-i", video, "-frames:v", "1",
                            image], check=True)
        if image:
            bg = ImageOps.fit(Image.open(image).convert("RGB"), (W, H), Image.LANCZOS)
        else:
            bg = Image.new("RGB", (W, H), "#20123a")
    bg = ImageEnhance.Contrast(ImageEnhance.Color(bg).enhance(1.25)).enhance(1.1)
    # dark gradient behind the text for readability
    grad = Image.linear_gradient("L").resize((W, H))
    if position == "top":
        grad = grad.transpose(Image.FLIP_TOP_BOTTOM)
    shade = Image.new("RGB", (W, H), "black")
    bg = Image.composite(shade, bg, grad.point(lambda v: int(v * 0.85)))
    d = ImageDraw.Draw(bg)
    bold = find_font(["NotoSansTelugu-Black.ttf", "NotoSansTelugu-ExtraBold.ttf", "NotoSansTelugu-Bold.ttf"])
    reg = find_font(["NotoSansTelugu-SemiBold.ttf", "NotoSansTelugu-Regular.ttf"])
    lat_bold = find_font(["NotoSans-Black.ttf", "NotoSans-ExtraBold.ttf", "NotoSans-Bold.ttf", "DejaVuSans-Bold.ttf"])
    lat_reg = find_font(["NotoSans-SemiBold.ttf", "NotoSans-Regular.ttf", "DejaVuSans.ttf"])
    pad = int(W * 0.05)
    box_h = H * (0.42 if fmt == "youtube" else 0.30)
    f, lines = fit_text(d, title, (bold, lat_bold), W - 2 * pad, box_h, int(H * (0.17 if fmt == "youtube" else 0.08)))
    lh = int(f.size * 1.22)
    sub_size = int(f.size * 0.42)
    total = len(lines) * lh + (sub_size * 1.6 if subtitle else 0)
    y = (H - pad - total) if position == "bottom" else pad
    stroke = max(4, f.size // 14)
    for line in lines:
        draw_centered(d, W // 2, int(y + f.size), line, f, fill=color, stroke_width=stroke, stroke_fill="black")
        y += lh
    if subtitle:
        sf = MixedFont(reg, lat_reg, sub_size)
        draw_centered(d, W // 2, int(y + sub_size * 1.2), subtitle, sf, fill="white",
                      stroke_width=max(2, sub_size // 12), stroke_fill="black")
    ensure_parent(out)
    q = 92
    while True:
        bg.save(out, quality=q, optimize=True)
        if Path(out).stat().st_size < 2_000_000 or q < 60:
            break
        q -= 8
    log(f"wrote {out} ({W}x{H}, {Path(out).stat().st_size // 1024} KB)")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--title", required=True)
    ap.add_argument("--subtitle", default="")
    ap.add_argument("--image")
    ap.add_argument("--video")
    ap.add_argument("--at", type=float, default=1.0, help="frame time when using --video")
    ap.add_argument("--format", default="youtube", choices=list(SIZES))
    ap.add_argument("--color", default="#FFD60A", help="title colour (default saffron-yellow)")
    ap.add_argument("--position", default="bottom", choices=["bottom", "top"])
    ap.add_argument("-o", "--output", required=True)
    a = ap.parse_args()
    make(a.output, a.title, a.subtitle, a.image, a.video, a.at, a.format, a.color, a.position)


if __name__ == "__main__":
    main()
