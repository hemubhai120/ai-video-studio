#!/usr/bin/env python3
"""Ep1 silent visual test — scenes 6-7 (shots 6a 6b 6c 7a 7b), 1080x1920 @30 fps, ESTIMATED timing.

Compositor (numpy + OpenCV + Pillow/raqm, deterministic): every shot = a 2.5D depth-parallax plate
(Depth Anything V2 Small, as studio.production.parallax) + animated cut-out layers / panels / particles /
light + Telugu labels + exact-script captions. No audio (a silent track only), "TEST PREVIEW" watermark.
Timing comes from make_docs.timing() (estimate); with the real narration every cue re-times by word.

  python3 poc/ep1/test67_build.py [--draft]      # draft = 540x960 quick look
Output: output/HKstories-ep1-test-scenes6-7.mp4  (+ contact sheet .jpg, + pose-method comparison .jpg)
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).parent))

from studio import config  # noqa: E402

config.use_model_cache()

import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

import make_docs as MD  # noqa: E402
import pose_layer  # noqa: E402
from studio.production import parallax  # noqa: E402

SLUG = "ep1-jambavan-krishna"
PD = config.project_dir(SLUG)
TD = PD / "test67"
FONTS = ROOT / "assets" / "fonts"
FPS = 30
W, H = 1080, 1920
LINES = ["L12", "L13", "L14", "L15", "L16"]


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    p = next(FONTS.rglob(name))
    return ImageFont.truetype(str(p), size, layout_engine=ImageFont.Layout.RAQM)


def ease(p: float) -> float:
    p = min(max(p, 0.0), 1.0)
    return p * p * (3 - 2 * p)


def back_out(p: float) -> float:
    p = min(max(p, 0.0), 1.0)
    c = 1.70158
    return 1 + (c + 1) * (p - 1) ** 3 + c * (p - 1) ** 2


# ------------------------------------------------------------------ timing
def timeline() -> dict:
    T, _ = MD.timing()
    off = T["L12"]["start"] - 0.4
    L = {k: {**T[k], "start": T[k]["start"] - off, "end": T[k]["end"] - off} for k in LINES}

    def wt(lid: str, word: str) -> float:
        return MD.word_time(L[lid], word)
    cut = lambda lid: L[lid]["start"] - 0.35  # noqa: E731 — a shot starts just before its line
    shots = [("6a", 0.0, cut("L13")), ("6b", cut("L13"), cut("L14")), ("6c", cut("L14"), cut("L15")),
             ("7a", cut("L15"), cut("L16")), ("7b", cut("L16"), L["L16"]["end"] + 1.0)]
    return {"lines": L, "wt": wt, "shots": shots, "end": shots[-1][2], "offset_in_episode": off}


# ------------------------------------------------------------------ layers
def load_rgba(path: Path, crop: tuple | None = None, matte: bool = True, ink: bool = False,
              fade_bottom: float = 0.0) -> np.ndarray:
    img = Image.open(path).convert("RGB")
    if crop:
        img = img.crop(crop)
    if not matte:
        return np.dstack([np.asarray(img, np.float32) / 255, np.ones(img.size[::-1], np.float32)])
    tmp = TD / "work" / f"{path.stem}{'_c' if crop else ''}.png"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    if not tmp.exists():
        img.save(tmp)
    rgb = np.asarray(img, np.float32) / 255
    if ink:   # ink drawing on light paper: alpha from darkness (removes the paper halo)
        lum = rgb @ np.array([.299, .587, .114], np.float32)
        a = np.clip((.80 - lum) * 4.0, 0, 1)
    else:
        a = pose_layer.matte(tmp).astype(np.float32) / 255
    ys, xs = np.where(a > .5)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1   # trim to the figure
    out = np.dstack([rgb, a])[y0:y1, x0:x1].copy()
    if fade_bottom:   # waist-up figures: soften the hard bottom edge of the portrait
        n = int(out.shape[0] * fade_bottom)
        out[-n:, :, 3] *= np.linspace(1, 0, n, dtype=np.float32)[:, None]
    return out


def place(frame: np.ndarray, layer: np.ndarray, cx: float, cy: float, height: float, rot: float = 0.0,
          alpha: float = 1.0, tint: tuple | None = None, flip: bool = False) -> None:
    """Composite an RGBA layer so its centre is at (cx, cy) and its height is `height` px."""
    if alpha <= 0.003:
        return
    lh, lw = layer.shape[:2]
    s = height / lh
    M = cv2.getRotationMatrix2D((lw / 2, lh / 2), rot, s)
    M[0, 2] += cx - lw / 2
    M[1, 2] += cy - lh / 2
    src = layer[:, ::-1] if flip else layer
    out = cv2.warpAffine(src, M, (frame.shape[1], frame.shape[0]), flags=cv2.INTER_LINEAR,
                         borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    a = out[..., 3:4] * alpha
    rgb = out[..., :3] if tint is None else np.broadcast_to(np.array(tint, np.float32), out[..., :3].shape)
    frame *= 1 - a
    frame += rgb * a


class Plate:
    """2.5D parallax plate (depth-weighted remap), same method as studio.production.parallax.render."""

    def __init__(self, path: Path, w: int, h: int, move: str, strength: float = 0.04):
        img = cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2RGB).astype(np.float32) / 255
        d = parallax.depth_map(path)
        self.ow, self.oh = int(w * 1.1), int(h * 1.1)
        ar = img.shape[1] / img.shape[0]
        if ar > self.ow / self.oh:   # crop to the output aspect
            nw = int(img.shape[0] * self.ow / self.oh)
            x = (img.shape[1] - nw) // 2
            img, d = img[:, x:x + nw], d[:, x:x + nw]
        self.img = cv2.resize(img, (self.ow, self.oh), interpolation=cv2.INTER_LANCZOS4)
        self.d = cv2.GaussianBlur(cv2.resize(d.astype(np.float32), (self.ow, self.oh)), (0, 0), 3)
        self.ys, self.xs = np.mgrid[0:self.oh, 0:self.ow].astype(np.float32)
        self.w, self.h, self.move, self.k = w, h, move, strength

    def frame(self, p: float, shake: tuple = (0, 0), zoom: float = 0.0) -> np.ndarray:
        e = ease(p)
        cx, cy = self.ow / 2, self.oh / 2
        if self.move in ("push-in", "pull-out"):
            e = 1 - e if self.move == "pull-out" else e
            s = self.k * 1.6 * e * (0.35 + self.d) + zoom
            mx = cx + (self.xs - cx) / (1 + s)
            my = cy + (self.ys - cy) / (1 + s)
        else:
            dx = {"drift-left": 1, "drift-right": -1}.get(self.move, 0)
            shift = self.k * self.ow * (e - .5) * (0.3 + self.d)
            mx = cx + (self.xs + dx * shift - cx) / (1.03 + zoom)
            my = cy + (self.ys - cy) / (1.03 + zoom)
        f = cv2.remap(self.img, mx + shake[0], my + shake[1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        x0, y0 = (self.ow - self.w) // 2, (self.oh - self.h) // 2
        return f[y0:y0 + self.h, x0:x0 + self.w].copy()


def glow(frame: np.ndarray, cx: float, cy: float, r: float, col: tuple, k: float) -> None:
    h, w = frame.shape[:2]
    x0, x1, y0, y1 = int(max(cx - 3 * r, 0)), int(min(cx + 3 * r, w)), int(max(cy - 3 * r, 0)), int(min(cy + 3 * r, h))
    if x1 <= x0 or y1 <= y0:
        return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    g = np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * r * r))[..., None] * k
    frame[y0:y1, x0:x1] = 1 - (1 - frame[y0:y1, x0:x1]) * (1 - g * np.array(col, np.float32))   # screen


def shake_at(t: float, hits: list[float], amp: float) -> tuple[float, float]:
    sx = sy = 0.0
    for h in hits:
        dt = t - h
        if 0 <= dt < .45:
            k = amp * math.exp(-dt * 9)
            sx += k * math.sin(dt * 95)
            sy += k * math.cos(dt * 77)
    return sx, sy


class Particles:
    def __init__(self, n: int, seed: int, w: int, h: int):
        r = np.random.RandomState(seed)   # fixed seed: deterministic
        self.p = r.rand(n, 2) * [w, h]
        self.v = (r.rand(n, 2) - .5) * [14, 8] + [0, -6]
        self.s = 1 + r.rand(n) * 2.5
        self.a = .25 + r.rand(n) * .5
        self.w, self.h = w, h

    def draw(self, frame: np.ndarray, t: float, speed: float = 1.0, col=(1.0, .78, .45)) -> None:
        pts = (self.p + self.v * t * speed) % [self.w, self.h]
        for (x, y), s, a in zip(pts, self.s, self.a):
            cv2.circle(frame, (int(x), int(y)), int(s), tuple(c * a + (1 - a) * 0 for c in col), -1, cv2.LINE_AA)


def burst(frame: np.ndarray, t: float, t0: float, cx: float, cy: float, seed: int, n: int = 26, sc: float = 1.0,
          col=(.42, .36, .3)) -> None:
    dt = t - t0
    if not 0 <= dt < 1.2:
        return
    r = np.random.RandomState(seed)
    ang = r.rand(n) * 2 * math.pi
    spd = (300 + r.rand(n) * 700) * sc
    size = (4 + r.rand(n) * 16) * sc
    for a, v, s in zip(ang, spd, size):
        x = cx + math.cos(a) * v * dt
        y = cy + math.sin(a) * v * dt + 900 * dt * dt * sc
        cv2.circle(frame, (int(x), int(y)), max(1, int(s * (1 - dt / 1.2))), col, -1, cv2.LINE_AA)


def battle_tile(k: int, arena: np.ndarray, krishna, jamb, boulder, tree) -> np.ndarray:
    """Option (a) battle panel: the locked master cut-outs + a prop + an effect on the arena plate (static)."""
    S = 900
    ah, aw = arena.shape[:2]
    y0 = [0, aw // 3, aw // 2, aw // 5][k]
    base = cv2.resize(arena[y0:y0 + aw], (S, S)) * .55
    if k == 0:    # weapons: clash
        place(base, jamb, S * .72, S * .58, S * 1.15, rot=-8, flip=True)
        place(base, krishna, S * .28, S * .64, S * .95, rot=6)
        cv2.line(base, (int(S * .15), int(S * .85)), (int(S * .85), int(S * .12)), (1, .95, .8), 9, cv2.LINE_AA)
        for a in range(12):
            r = S * (.06 + .14 * (a % 3) / 2)
            ang = a * math.pi / 6
            cv2.line(base, (int(S * .5), int(S * .45)), (int(S * .5 + math.cos(ang) * r), int(S * .45 + math.sin(ang) * r)),
                     (1, .8, .3), 4, cv2.LINE_AA)
        glow(base, S * .5, S * .45, S * .05, (1, .8, .4), 1.0)
    elif k == 1:  # rocks
        place(base, jamb, S * .76, S * .60, S * 1.05, rot=-5, flip=True)
        place(base, krishna, S * .22, S * .70, S * .80, rot=8)
        for j in range(4):
            cv2.line(base, (int(S * (.52 + j * .02)), int(S * (.30 + j * .05))), (int(S * .80), int(S * (.20 + j * .05))),
                     (.85, .85, .8), 3, cv2.LINE_AA)
        place(base, boulder, S * .45, S * .35, S * .42, rot=20)
    elif k == 2:  # trees
        place(base, jamb, S * .78, S * .62, S * 1.05, flip=True)
        place(base, krishna, S * .24, S * .68, S * .85, rot=-4)
        place(base, tree, S * .62, S * .70, S * .55, rot=-40)
    else:         # fists
        place(base, jamb, S * .70, S * .58, S * 1.1, rot=-10, flip=True)
        place(base, krishna, S * .30, S * .62, S * 1.0, rot=10)
        for r in (.06, .11, .16):
            cv2.circle(base, (int(S * .5), int(S * .80)), int(S * r), (1, .9, .6), 5, cv2.LINE_AA)
        glow(base, S * .5, S * .80, S * .05, (1, .9, .6), 1.0)
    return np.dstack([np.clip(base, 0, 1), np.ones((S, S), np.float32)])


# ------------------------------------------------------------------ text
class Text:
    def __init__(self, sc: float):
        self.sc = sc
        self.cap = font("NotoSansTelugu-Bold.ttf", int(54 * sc))
        self.lab = font("NotoSerifTelugu-Bold.ttf", int(84 * sc))
        self.small = font("NotoSans-Bold.ttf", int(26 * sc)) if list(FONTS.rglob("NotoSans-Bold.ttf")) else self.cap
        self.cache: dict = {}

    def render(self, key, text, fnt, fill, stroke, maxw) -> np.ndarray:
        if key in self.cache:
            return self.cache[key]
        words, lines, cur = text.split(), [], ""
        tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
        for w_ in words:
            cand = (cur + " " + w_).strip()
            if tmp.textlength(cand, font=fnt) > maxw and cur:
                lines.append(cur)
                cur = w_
            else:
                cur = cand
        lines.append(cur)
        lh = int(fnt.size * 1.55)
        im = Image.new("RGBA", (int(maxw + 40 * self.sc), lh * len(lines) + int(30 * self.sc)), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for i, ln in enumerate(lines):
            tw = d.textlength(ln, font=fnt)
            d.text(((im.width - tw) / 2, 10 * self.sc + i * lh), ln, font=fnt, fill=fill,
                   stroke_width=stroke, stroke_fill=(0, 0, 0, 255))
        arr = np.asarray(im, np.float32) / 255
        self.cache[key] = arr
        return arr


def overlay(frame: np.ndarray, arr: np.ndarray, x: float, y: float, alpha: float = 1.0) -> None:
    h, w = arr.shape[:2]
    x, y = int(x), int(y)
    fx0, fy0, fx1, fy1 = max(x, 0), max(y, 0), min(x + w, frame.shape[1]), min(y + h, frame.shape[0])
    if fx1 <= fx0 or fy1 <= fy0 or alpha <= 0:
        return
    a = arr[fy0 - y:fy1 - y, fx0 - x:fx1 - x]
    al = a[..., 3:4] * alpha
    frame[fy0:fy1, fx0:fx1] = frame[fy0:fy1, fx0:fx1] * (1 - al) + a[..., :3] * al


# ------------------------------------------------------------------ build
def build(draft: bool) -> Path:
    sc = .5 if draft else 1.0
    w, h = int(W * sc), int(H * sc)
    TL = timeline()
    L, wt = TL["lines"], TL["wt"]
    sel = json.loads((PD / "characters" / "selection.json").read_text(encoding="utf-8"))
    # layers
    boy = load_rgba(TD / "chars" / "boy.png")
    nurse = load_rgba(TD / "chars" / "nurse.png")
    roar = load_rgba(TD / "chars" / "jambavan_roar_a.png", fade_bottom=.12)
    krishna = load_rgba(PD / "characters" / "krishna" / sel["krishna"]["master"], fade_bottom=.12)
    ksheet = Image.open(PD / "characters" / "krishna" / sel["krishna"]["sheet"])
    k_sil = load_rgba(PD / "characters" / "krishna" / sel["krishna"]["sheet"], crop=(0, 0, ksheet.width // 4, ksheet.height))
    jewel = load_rgba(PD / "characters" / "syamantaka" / sel["syamantaka"]["master"])
    boulder = load_rgba(TD / "props" / "boulder.png", crop=(0, 0, 1024, 800))
    tree = load_rgba(TD / "props" / "tree.png", ink=True)
    arena_img = np.asarray(Image.open(TD / "plates" / "arena.png").convert("RGB"), np.float32) / 255
    panels = [battle_tile(k, arena_img, krishna, roar, boulder, tree) for k in range(4)]   # option (a): cut-outs
    plates = {"6a": Plate(TD / "plates" / "chamber.png", w, h, "push-in"),
              "6b": Plate(TD / "plates" / "tunnel.png", w, h, "push-in", .06),
              "6c": Plate(TD / "plates" / "chamber.png", w, h, "drift-left", .05),
              "7a": Plate(TD / "plates" / "arena.png", w, h, "push-in"),
              "7b": Plate(TD / "plates" / "cavemouth.png", w, h, "pull-out", .05)}
    dust = Particles(70, 7, w, h)
    tx = Text(sc)
    k_cry = wt("L12", "కేక")
    t_name = wt("L13", "జాంబవంతుడు")
    t_words = [wt("L15", x) for x in ("ఆయుధాలు", "రాళ్లు", "చెట్లు", "పిడికిళ్లు")]
    t_day, t_28 = wt("L15", "పగలూ"), wt("L15", "రోజులు")
    t_12 = wt("L16", "పన్నెండు")
    out = ROOT / "output" / f"HKstories-ep1-test-scenes6-7{'-draft' if draft else ''}.mp4"
    n = int(round(TL["end"] * FPS))
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                           "-r", str(FPS), "-i", "-", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                           "-shortest", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
                           "-profile:v", "high", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)],
                          stdin=subprocess.PIPE)
    events = []
    for i in range(n):
        t = i / FPS
        sid, s0, s1 = next(s for s in TL["shots"] if s[1] <= t < s[2]) if t < TL["shots"][-1][2] else TL["shots"][-1]
        p = (t - s0) / (s1 - s0)
        lt = t - s0
        if sid == "6a":
            if t < k_cry:
                f = plates["6a"].frame(p * .8)
                f *= .55
                bx, by = w * .5, h * .70
                place(f, boy, bx, by, h * .34)
                pulse = .75 + .25 * math.sin(t * 5.5)
                place(f, jewel, bx - w * .005, by + h * .012, h * .045, alpha=.95)
                glow(f, bx - w * .005, by + h * .012, h * .05, (1, .62, .2), .9 * pulse)
                place(f, k_sil, w * .12, h * .55, h * .62, tint=(.02, .02, .05), alpha=ease(lt / 1.5) * .92)
                glow(f, w * .12, h * .30, h * .05, (.35, .45, 1), .25 * ease(lt / 1.5))   # faint rim on the silhouette
                dust.draw(f, t, .6)
            else:   # the nurse cries out: snap to her
                dt = t - k_cry
                f = plates["6a"].frame(.9, shake_at(t, [k_cry], 10 * sc), zoom=.12)
                f = cv2.GaussianBlur(f, (0, 0), 6 * sc) * .45
                place(f, nurse, w * .55 + (1 - ease(dt / .25)) * w * .2, h * .56, h * .62 * (1 + .04 * ease(dt / .3)))
                if dt < .1:
                    f = f * .3 + .7
        elif sid == "6b":
            t_in = s0 + .7
            f = plates["6b"].frame(p, shake_at(t, [t_in + .45], 14 * sc))
            f *= .35 + .4 * ease((t - t_in) / .5)
            if t < t_in:   # eyes in the dark first
                k = ease((t - s0) / .35)
                for ex in (-.035, .035):
                    glow(f, w * (.5 + ex), h * .40, h * .008, (1, .62, .15), 1.6 * k)
            else:
                q = ease((t - t_in) / .55)
                place(f, roar, w * .5, h * (.50 + .06 * q), h * (.25 + .62 * q))
                burst(f, t, t_in + .45, w * .5, h * .80, 3, sc=sc)
                dust.draw(f, t, 2.5, col=(.55, .45, .35))
            if t >= t_name - .1:
                q = back_out((t - t_name + .1) / .4)
                card = tx.render("name", "జాంబవంతుడు — ఎలుగుబంట్ల రాజు", tx.lab, (255, 214, 120, 255), int(5 * sc), w * .9)
                overlay(f, card, (w - card.shape[1]) / 2 + (1 - q) * -w * .6, h * .14, min(1, q))
        elif sid == "6c":
            f = plates["6c"].frame(p) * .6
            place(f, roar, w * .66, h * .40, h * .64 * (1 + .02 * lt), flip=True)
            glow(f, w * .30, h * .47, h * .08, (.45, .6, 1.0), .5)
            glow(f, w * .30, h * .47, h * .04, (1, .85, .45), .3)
            place(f, krishna, w * .30, h * .70, h * .56)
            dust.draw(f, 0.0)          # dust frozen: time stands still
        elif sid == "7a":
            if t < t_day - .15:
                f = plates["7a"].frame(p * .4) * .25
                for k, tw in enumerate(t_words):
                    if t >= tw - .08:
                        q = back_out((t - tw + .08) / .22)
                        pw, ph = w * .47, h * .47
                        cx = w * (.26 if k % 2 == 0 else .74)
                        cy = h * (.26 if k < 2 else .74)
                        tile = panels[k]
                        border = np.zeros((tile.shape[0] + 16, tile.shape[1] + 16, 4), np.float32)
                        border[..., 3] = 1
                        border[8:-8, 8:-8] = tile
                        place(f, border, cx, cy, pw * q, rot=(k % 2 * 2 - 1) * 1.5)
                        if t - tw < .08:
                            f = f * .5 + .5
                sx, sy = shake_at(t, t_words, 12 * sc)
                f = np.roll(f, (int(sy), int(sx)), (0, 1))
            else:
                q = (t - t_day) / max(t_28 - t_day, .1)
                hits = [t_day + k * .55 for k in range(int((t_28 - t_day) / .55) + 1)] + [t_28]
                f = plates["7a"].frame(.4 + .6 * min(max(q, 0), 1), shake_at(t, hits, 9 * sc))
                lunge = math.sin((t - t_day) * 2 * math.pi / .55)
                place(f, roar, w * (.66 - .05 * max(-lunge, 0)), h * (.40 + .02 * max(-lunge, 0)), h * .64, flip=True)
                place(f, krishna, w * (.30 + .05 * max(lunge, 0)), h * .70, h * .56)
                for hh in hits:
                    burst(f, t, hh, w * .5, h * .5, int(hh * 100) % 997, n=14, sc=sc * .6, col=(1, .85, .5))
                cyc = .5 + .5 * math.cos(min(max(q, 0), 1) * 3 * 2 * math.pi)   # 3 day/night sweeps
                day, night = np.array([1.12, 1.0, .82], np.float32), np.array([.30, .42, .95], np.float32)
                f *= (day * cyc + night * (1 - cyc)) * (.35 + .65 * cyc)
                days = 1 + int(27 * ease(min(max(q, 0), 1))) if t < t_28 else 28
                for k in range(days):     # scratch marks on the wall
                    x = w * (.08 + (k % 14) * .06)
                    y = h * (.06 + (k // 14) * .07)
                    cv2.line(f, (int(x), int(y)), (int(x + w * .02), int(y + h * .05)), (.92, .88, .8), max(1, int(4 * sc)), cv2.LINE_AA)
                cnt = tx.render(f"d{days}", f"రోజు {days}", tx.lab, (255, 230, 170, 255), int(6 * sc), w * .8)
                overlay(f, cnt, (w - cnt.shape[1]) / 2, h * .20, 1)
        else:   # 7b
            f = plates["7b"].frame(p) * .75
            f *= np.array([.85, .88, 1.0], np.float32)
            n12 = min(12, max(0, int((t - t_12 + .2) / .07)))
            for k in range(n12):   # tally marks on a rock
                grp, j = divmod(k, 5)
                x = w * (.12 + grp * .22 + j * .035)
                if j == 4:
                    cv2.line(f, (int(x - w * .15), int(h * .52)), (int(x + w * .01), int(h * .46)), (.9, .9, .85), max(1, int(5 * sc)), cv2.LINE_AA)
                else:
                    cv2.line(f, (int(x), int(h * .45)), (int(x), int(h * .53)), (.9, .9, .85), max(1, int(5 * sc)), cv2.LINE_AA)
            if n12:
                lab = tx.render("12", "12 రోజులు", tx.lab, (235, 235, 255, 255), int(5 * sc), w * .6)
                overlay(f, lab, w * .12, h * .36, ease((t - t_12) / .3))
            walk = ease((t - wt("L16", "వెళ్లిపోయారు") + 1.2) / 3.0)   # small citizen silhouettes walk away
            sil = np.zeros_like(f)
            sa = np.zeros(f.shape[:2], np.float32)
            for k in range(5):
                x = w * (.40 + k * .045 + walk * .10)
                y = h * (.74 - walk * .10) + (k % 2) * h * .01
                s_ = (1 - walk * .5) * h * .04
                a = 1 - ease((t - L["L16"]["end"]) / .8)
                if a > .05:
                    cv2.circle(sa, (int(x), int(y - s_ * 1.3)), max(1, int(s_ * .24)), 1.0, -1, cv2.LINE_AA)
                    pts = np.array([[x - s_ * .25, y + s_ * .7], [x + s_ * .25, y + s_ * .7], [x + s_ * .18, y - s_ * 1.05],
                                    [x - s_ * .18, y - s_ * 1.05]], np.int32)
                    cv2.fillPoly(sa, [pts], 1.0, cv2.LINE_AA)
            sa = cv2.GaussianBlur(sa, (0, 0), 1.2)[..., None] * .8 * a
            f = f * (1 - sa) + np.array([.04, .04, .07], np.float32) * sa
            for k in range(0):
                if a > .05:
                    cv2.circle(f, (int(x), int(y - s_ * 1.3)), max(1, int(s_ * .22)), (.03, .03, .05), -1, cv2.LINE_AA)
                pts = np.array([[x - s_ * .28, y + s_ * .6], [x + s_ * .28, y + s_ * .6], [x + s_ * .2, y - s_],
                                [x - s_ * .2, y - s_]], np.int32)
                if a > .05:
                    cv2.fillPoly(f, [pts], (.03, .03, .05), cv2.LINE_AA)
        # transitions: short dip at each shot start (except the nurse snap / panel cuts)
        if lt < .12 and sid != "6a":
            f *= .2 + .8 * lt / .12
        if t > TL["end"] - .5:
            f *= max(0, (TL["end"] - t) / .5)
        # captions = exact script text, cut at the (estimated) line times
        for lid in LINES:
            if L[lid]["start"] - .05 <= t <= L[lid]["end"] + .25:
                cap = tx.render(lid, L[lid]["text"], tx.cap, (255, 255, 255, 255), int(5 * sc), w * .86)
                overlay(f, cap, (w - cap.shape[1]) / 2, h * .80, 1)
        wm = tx.render("wm", "TEST PREVIEW · silent · estimated timing · AI-assisted illustrations",
                       tx.small, (255, 255, 255, 170), int(2 * sc), w * .95)
        overlay(f, wm, (w - wm.shape[1]) / 2, h * .955, .8)
        ff.stdin.write((np.clip(f, 0, 1) * 255).astype(np.uint8).tobytes())
        if i % 150 == 0:
            print(f"[ep1] frame {i}/{n} ({sid})", flush=True)
        events.append(sid)
    ff.stdin.close()
    if ff.wait() != 0:
        raise SystemExit("ffmpeg failed")
    rep = {"video": str(out), "duration_s": round(n / FPS, 2), "shots": [(s, round(a, 2), round(b, 2)) for s, a, b in TL["shots"]],
           "cues": {"cry": k_cry, "name": t_name, "panels": t_words, "day_cycle": t_day, "day28": t_28, "twelve": t_12},
           "lines": {k: (round(v["start"], 2), round(v["end"], 2)) for k, v in L.items()},
           "episode_offset_s": round(TL["offset_in_episode"], 2), "timing": "estimate (no narration yet)"}
    out.with_suffix(".json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--draft", action="store_true")
    a = ap.parse_args()
    build(a.draft)


if __name__ == "__main__":
    main()
