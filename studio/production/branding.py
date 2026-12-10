"""Channel watermark: a small text badge (e.g. "HKstories") burned into a corner of the final video.

Storyboard:  "branding": {"text": "HKstories", "position": "tl", "width": 0.24}
The badge PNG is generated locally with Pillow (Noto Sans Bold, OFL) into <project>/branding/.
It is not the "NOT FOR PUBLICATION" preview mark: that one is added by compile until the voice is confirmed.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
FONT = ROOT / "assets" / "fonts" / "NotoSans-Bold.ttf"
POSITIONS = ("tl", "tr", "bl", "br")


def badge(text: str, out: Path, height: int = 120) -> Path:
    """White bold text on a translucent dark rounded pill; transparent outside."""
    font = ImageFont.truetype(str(FONT), int(height * 0.58))
    l, t, r, b = font.getbbox(text)
    pad_x, w = int(height * 0.42), (r - l)
    W, H = w + 2 * pad_x, height
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, W - 1, H - 1), radius=H // 2, fill=(0, 0, 0, 140))
    d.text((pad_x - l, (H - (b - t)) // 2 - t), text, font=font, fill=(255, 255, 255, 235))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


def project_fields(sb: dict, pdir: Path) -> dict:
    """project.json fields (logo, logo_pos, logo_width) for the storyboard's branding, or {}."""
    br = sb.get("branding") or {}
    text = str(br.get("text", "")).strip()
    if not text:
        return {}
    pos = br.get("position", "tl")
    if pos not in POSITIONS:
        raise ValueError(f"branding.position must be one of {POSITIONS}")
    width = float(br.get("width", 0.24))
    if not 0.05 <= width <= 0.5:
        raise ValueError("branding.width must be between 0.05 and 0.5 (fraction of the video width)")
    logo = badge(text, pdir / "branding" / "logo.png")
    return {"logo": str(logo.relative_to(pdir)), "logo_pos": pos, "logo_width": width}
