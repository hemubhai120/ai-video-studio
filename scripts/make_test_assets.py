#!/usr/bin/env python3
"""Generate royalty-free *test* assets locally (no downloads, no paid APIs):

  assets/images/test_01..04.png   gradient "scene" images with Telugu+English titles
  assets/images/bg_01..04.png     the same scenes without text (backgrounds)
  assets/audio/test_narration.wav English narration via espeak-ng (offline TTS)
  assets/audio/test_narration_te.wav Telugu narration via espeak-ng
  assets/audio/sample_narration.wav  ~6 s English narration for the 10 s sample
  assets/music/test_music.wav     synthesized ambient pad (tanpura-like drone)
  assets/sfx/test_whoosh.wav      synthesized whoosh

Usage: python3 scripts/make_test_assets.py [--force]
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.studio import ROOT, log, run  # noqa: E402

from PIL import Image, ImageDraw, ImageFilter, ImageFont, features  # noqa: E402

SCENES = [
    ("#1a0f3c", "#ff8c42", "కథ ప్రారంభం", "Scene 1 · The Beginning"),
    ("#0b3d2e", "#f4d35e", "అడవిలో ప్రయాణం", "Scene 2 · Journey in the Forest"),
    ("#3a0ca3", "#4cc9f0", "ధర్మ యుద్ధం", "Scene 3 · The Righteous Battle"),
    ("#5f0f40", "#ffba08", "శుభం", "Scene 4 · The End"),
]
NARRATION_EN = ("Welcome to the AI video studio. This is a short test story. "
                "A brave prince walks through the forest, and finds the light of dharma.")
NARRATION_SAMPLE = "Welcome to the AI video studio. A brave prince walks through the forest, and finds the light of dharma."
NARRATION_TE = "నమస్కారం. ఇది ఒక చిన్న పరీక్ష కథ. ధర్మమే జయం."


def font(path_hint: str, size: int) -> ImageFont.FreeTypeFont:
    cands = [Path("/usr/share/fonts/truetype/noto") / path_hint,
             *Path("/usr/share/fonts").rglob(path_hint)]
    for c in cands:
        if c.exists():
            layout = ImageFont.Layout.RAQM if features.check("raqm") else ImageFont.Layout.BASIC
            return ImageFont.truetype(str(c), size, layout_engine=layout)
    return ImageFont.load_default(size)


def gradient(w, h, c1, c2) -> Image.Image:
    a = Image.new("RGB", (w, h), c1)
    b = Image.new("RGB", (w, h), c2)
    big = Image.linear_gradient("L").resize((w * 2, h * 2)).rotate(25)
    mask = big.crop((w // 2, h // 2, w // 2 + w, h // 2 + h))
    img = Image.composite(b, a, mask)
    # soft "sun" glow so Ken Burns motion is visible
    glow = Image.new("L", (w, h), 0)
    ImageDraw.Draw(glow).ellipse((w * .55, h * .15, w * .85, h * .65), fill=200)
    img = Image.composite(Image.new("RGB", (w, h), "#fff3c4"), img, glow.filter(ImageFilter.GaussianBlur(120)))
    return img


def make_images(force: bool) -> None:
    out = ROOT / "assets" / "images"
    te = font("NotoSansTelugu-Bold.ttf", 150)
    en = font("NotoSans-Regular.ttf", 64)
    for i, (c1, c2, t_te, t_en) in enumerate(SCENES, 1):
        p = out / f"test_{i:02d}.png"
        bgp = out / f"bg_{i:02d}.png"
        if p.exists() and bgp.exists() and not force:
            continue
        img = gradient(2400, 1600, c1, c2)  # 3:2, larger than 1080p for cropping
        d = ImageDraw.Draw(img)
        # silhouette "mountains"
        d.polygon([(0, 1600), (0, 1150), (500, 850), (900, 1150), (1400, 780),
                   (1900, 1100), (2400, 900), (2400, 1600)], fill="#0a0a12")
        img.save(bgp)
        d.text((1200, 640), t_te, font=te, fill="white", anchor="mm",
               stroke_width=4, stroke_fill="#00000099")
        d.text((1200, 800), t_en, font=en, fill="#ffe8b0", anchor="mm")
        img.save(p)
        log(f"wrote {p}")


def make_audio(force: bool) -> None:
    aud, mus, sfx = ROOT / "assets" / "audio", ROOT / "assets" / "music", ROOT / "assets" / "sfx"
    espeak = shutil.which("espeak-ng") or shutil.which("espeak")
    if espeak:
        for text, voice, name in [(NARRATION_EN, "en-us", "test_narration.wav"),
                                  (NARRATION_TE, "te", "test_narration_te.wav"),
                                  (NARRATION_SAMPLE, "en-us", "sample_narration.wav")]:
            p = aud / name
            if force or not p.exists():
                raw = aud / f".{name}.raw.wav"
                run([espeak, "-v", voice, "-s", "150", "-w", raw, text])
                # resample to 48 kHz stereo, normalise level
                run(["ffmpeg", "-i", raw, "-af", "loudnorm=I=-16:TP=-1.5", "-ar", "48000", "-ac", "2", p])
                raw.unlink()
                log(f"wrote {p}")
    else:
        log("espeak-ng not found: skipping narration (apt-get install espeak-ng)")

    p = mus / "test_music.wav"
    if force or not p.exists():
        # D drone (tanpura-like) with slow tremolo, 30 s, fades in/out
        expr = ("0.18*sin(2*PI*146.83*t)+0.12*sin(2*PI*220*t)+0.10*sin(2*PI*293.66*t)"
                "+0.05*sin(2*PI*587.33*t)*(0.5+0.5*sin(2*PI*0.25*t))")
        run(["ffmpeg", "-f", "lavfi", "-i", f"aevalsrc='{expr}':s=48000:d=30",
             "-af", "afade=t=in:d=2,afade=t=out:st=27:d=3,aecho=0.8:0.7:60:0.3", "-ac", "2", p])
        log(f"wrote {p}")
    p = sfx / "test_whoosh.wav"
    if force or not p.exists():
        run(["ffmpeg", "-f", "lavfi", "-i", "anoisesrc=d=0.8:c=pink:a=0.6:r=48000",
             "-af", "bandpass=f=1200:width_type=o:w=2,afade=t=in:d=0.3,afade=t=out:st=0.35:d=0.45",
             "-ac", "2", p])
        log(f"wrote {p}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--force", action="store_true", help="regenerate even if files exist")
    a = ap.parse_args()
    make_images(a.force)
    make_audio(a.force)


if __name__ == "__main__":
    main()
