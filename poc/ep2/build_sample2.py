#!/usr/bin/env python3
"""Ep2 corrected SAMPLE (recording 63.30-111.92 s): layered character animation, not camera-only.

Every character is a cut-out pose layer (gen_layers.py) on an EMPTY plate, so the number of people is exact.
Character motion = position/scale/rotation over time + pose transitions (walk -> kneel, kneel -> fall -> lying),
walk bob, bending to the water, reflection + ripples, falls with impact shake. The Yaksha's presence is one
consistent element: emerald mist + a pair of glowing golden eyes (the Yaksha reference's eye colour).
Fixed layout of the four fallen brothers on the shore for continuity. Captions + audio = build_sample.py
(narration only cut with atrim, never stretched or pitched).

  python3 poc/ep2/build_sample2.py [-o output/HKstories-ep2-yaksha-SAMPLE2-lake.mp4] [--frames 3,9,20]
"""
from __future__ import annotations

import argparse
import math
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import build_sample as B  # noqa: E402

W, H, FPS, XF = 1920, 1080, 30, 0.4
LD = B.PD / "layers"
T0, T1 = 63.30, 111.92
B.SFX = {"thud": [(85.55, .9), (92.35, .8), (100.95, .9), (102.55, 1.0)],
         "arrows": [(93.45, .45), (94.35, .4), (95.25, .4)], "flash": [(72.0, .7)]}

_cache: dict = {}


def cut(name: str) -> np.ndarray:
    if name not in _cache:
        im = cv2.imread(str(LD / f"{name}_cut.png"), cv2.IMREAD_UNCHANGED).astype(np.float32) / 255
        _cache[name] = im[..., [2, 1, 0, 3]]
    return _cache[name]


def plate(name: str, dark: float = 0.0, blur: int = 0) -> np.ndarray:
    k = (name, round(dark, 2), blur)
    if k not in _cache:
        im = cv2.imread(str(LD / f"{name}.png"))[..., ::-1].astype(np.float32) / 255
        im = cv2.resize(im, (W, H), interpolation=cv2.INTER_LANCZOS4)
        if blur:
            im = cv2.GaussianBlur(im, (0, 0), blur)
        _cache[k] = im * (1 - dark)
    return _cache[k].copy()


def place(fr: np.ndarray, lay: np.ndarray, x: float, yb: float, h: float, rot: float = 0, a: float = 1,
          px: float = .5, py: float = 1.0, flip: bool = False, refl: float = 0, wl: float | None = None) -> None:
    """Composite RGBA `lay` so its pivot (px,py of the layer) sits at (x,yb), scaled to height h, rotated rot deg."""
    if a <= 0.002:
        return
    lh, lw = lay.shape[:2]
    s = h / lh
    M = cv2.getRotationMatrix2D((px * lw, py * lh), rot, s)
    M[0, 2] += x - px * lw
    M[1, 2] += yb - py * lh
    if flip:
        lay = lay[:, ::-1]
    out = cv2.warpAffine(lay, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    al = out[..., 3:4] * a
    if refl > 0 and wl is not None:                      # mirror below the waterline, faint, rippled, darkened
        r = out[:int(wl)][::-1]
        n = min(len(r), H - int(wl))
        if n > 0:
            rr = r[:n].copy()
            yy = np.arange(n, dtype=np.float32)[:, None]
            sh = (4 * np.sin(yy / 6 + x / 40)).astype(np.float32)
            mx = (np.arange(W, dtype=np.float32)[None, :] + sh).astype(np.float32)
            my = np.repeat(yy, W, 1).astype(np.float32)
            rr = cv2.remap(rr, mx, my, cv2.INTER_LINEAR)
            ra = rr[..., 3:4] * refl * a * np.linspace(1, 0, n, dtype=np.float32)[:, None, None]
            sl = fr[int(wl):int(wl) + n]
            sl[:] = sl * (1 - ra) + rr[..., :3] * .75 * ra
    fr[:] = fr * (1 - al) + out[..., :3] * al


def ease(u: float) -> float:
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def lerp(a, b, u):
    return a + (b - a) * u


def camera(fr: np.ndarray, z: float, cx: float = W / 2, cy: float = H / 2, dx: float = 0, dy: float = 0) -> np.ndarray:
    M = np.float32([[z, 0, (1 - z) * cx + dx], [0, z, (1 - z) * cy + dy]])
    return cv2.warpAffine(fr, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def shake(t: float, hits: list[float], amp: float = 9) -> tuple[float, float]:
    dx = dy = 0.0
    for h in hits:
        d = t - h
        if 0 <= d < .45:
            k = amp * math.exp(-d * 9)
            dx += k * math.sin(d * 95); dy += k * math.cos(d * 80)
    return dx, dy


# ---------------------------------------------------------------- supernatural presence (one consistent look)
rng = np.random.default_rng(7)
_noise = cv2.GaussianBlur(rng.random((H // 4 * 2, W // 4 * 2)).astype(np.float32), (0, 0), 18)
_noise = (_noise - _noise.min()) / np.ptp(_noise)


def mist(fr: np.ndarray, t: float, amt: float) -> None:
    if amt <= 0:
        return
    ox = int((t * 22) % (W // 4)); oy = int((t * 6) % (H // 4))
    n = _noise[oy:oy + H // 4, ox:ox + W // 4]
    n = cv2.resize(n, (W, H))[..., None]
    a = np.clip((n - .35) * 1.6, 0, 1) * amt
    fr[:] = fr * (1 - a) + np.float32([.35, .85, .62]) * a


def _eyes() -> np.ndarray:
    # approved Yaksha face (eyes to beard), scaled 2x only (less blur), sharpened, soft oval fade into the mist
    im = cv2.imread(str(B.PD / "characters/v2/yaksha/master_s271.png"))[170:520, 210:640].astype(np.float32) / 255
    im = cv2.resize(im, (860, 700), interpolation=cv2.INTER_LANCZOS4)
    im = np.clip(im * 1.6 - cv2.GaussianBlur(im, (0, 0), 3) * .6, 0, 1)[..., ::-1]
    yy, xx = np.mgrid[0:700, 0:860].astype(np.float32)
    a = np.clip(1.3 - np.sqrt(((xx - 430) / 430) ** 2 + ((yy - 330) / 370) ** 2) * 1.3, 0, 1) ** 1.3
    o = np.zeros((H, W, 4), np.float32)
    o[20:720, 530:1390, :3] = im; o[20:720, 530:1390, 3] = a
    return o


def _eyes_old() -> np.ndarray:
    o = np.zeros((H, W, 4), np.float32)
    for ex in (W / 2 - 170, W / 2 + 170):
        cv2.ellipse(o, (int(ex), 300), (120, 42), 0 if ex < W / 2 else 0, 0, 360, (1, .78, .22, 1), -1, cv2.LINE_AA)
        cv2.ellipse(o, (int(ex), 300), (16, 38), 0, 0, 360, (.05, .12, .05, 1), -1, cv2.LINE_AA)
    glow = cv2.GaussianBlur(o, (0, 0), 30) * 1.6
    o = np.maximum(o, glow * np.float32([1, .8, .3, .9]))
    return np.clip(o, 0, 1)


EYES = _eyes()


def eyes(fr: np.ndarray, t: float, amt: float, y: float = 0) -> None:
    if amt <= 0:
        return
    e = EYES if not y else np.roll(EYES, int(y), 0)
    a = e[..., 3:4] * amt * (.85 + .15 * math.sin(t * 5))
    fr[:] = fr * (1 - a) + e[..., :3] * a


def flash(fr: np.ndarray, t: float, at: float) -> None:
    d = t - at
    if 0 <= d < .5:
        f = (1 - d / .5) ** 2
        fr[:] = fr * (1 - f) + np.float32([1, .97, .85]) * f


def ripples(fr: np.ndarray, t: float, x: float, y: float, start: float) -> None:
    ov = np.zeros_like(fr)
    for k in range(3):
        d = t - start - k * .5
        if 0 <= d < 2.2:
            r = int(20 + d * 120)
            cv2.ellipse(ov, (int(x), int(y)), (r, r // 5), 0, 0, 360, (1, 1, 1), 3, cv2.LINE_AA)
            ov *= 1
            a = .35 * (1 - d / 2.2)
            m = ov[..., :1] * a
            fr[:] = fr * (1 - m) + m
            ov[:] = 0


def arrows(fr: np.ndarray, t: float, shots: list[float]) -> None:
    for s in shots:
        d = t - s
        if 0 <= d < .6:
            p0 = np.array([1010, 330]); v = np.array([900, -760])
            a = p0 + v * d / .6; b = a - v * .12
            cv2.line(fr, tuple(int(c) for c in b), tuple(int(c) for c in a), (1, .9, .55), 4, cv2.LINE_AA)


# ---------------------------------------------------------------- the fallen brothers: one fixed layout
LAY = {"nak": ("nak_lie", 640, 905, 430), "sah": ("sah_lie", 520, 1050, 450),   # (layer, x, ground y, body LENGTH)
       "arj": ("arj_lie", 230, 985, 430), "bhi": ("bhi_lie", 930, 1010, 500)}
STAND = {"arj": ("arj_bow", 430, 1015, 470), "bhi": ("bhi_angry", 1480, 1035, 520)}


def lying(fr: np.ndarray, who: str, a: float = 1) -> None:
    n, x, y, ln = LAY[who]
    lay = cut(n)
    h = ln * lay.shape[0] / lay.shape[1]
    sh = np.zeros_like(fr); cv2.ellipse(sh, (int(x), int(y - 6)), (int(ln * .5), int(h * .22)), 0, 0, 360, (1, 1, 1), -1)
    sh = cv2.GaussianBlur(sh, (0, 0), 12)[..., :1] * .45 * a
    fr[:] = fr * (1 - sh)
    place(fr, lay, x, y, h, a=a)


def fall(fr: np.ndarray, t: float, who: str, t_start: float, dur: float = .8, stand=None) -> None:
    """Standing pose tips over (rotation about the feet) and dissolves into the lying pose at the same spot."""
    n, x, y, h = stand or STAND[who]
    u = (t - t_start) / dur
    if u < 0:
        place(fr, cut(n), x, y, h)
    elif u < 1:
        e = ease(u)
        place(fr, cut(n), x, y, h, rot=-80 * e * e, a=1 - ease((u - .55) / .45))
        lying(fr, who, a=ease((u - .5) / .5))
    else:
        lying(fr, who)


# ---------------------------------------------------------------- shots (absolute recording time)
def s_walk(t):                                                      # 63.30-67.90 Nakula walks to the lake
    u = (t - 63.30) / 4.6
    fr = plate("bg_forest_lake")
    bob = abs(math.sin(t * 2 * math.pi * .9)) * 10
    place(fr, cut("nak_walk"), lerp(760, 1000, u), 1040 - bob, lerp(560, 700, u), rot=1.5 * math.sin(t * 2 * math.pi * .9))
    return camera(fr, lerp(1.0, 1.06, ease(u)))


def nak_kneel(fr, t, x, yb, h, bend):
    place(fr, cut("nak_kneel"), x, yb, h, rot=bend, px=.55, py=1.0, refl=.35, wl=yb - 6)


def s_kneel(t):                                                     # 67.90-72.06 kneels at the edge, reaches down
    u = (t - 67.90) / 4.16
    fr = plate("bg_water_edge", dark=.35 * u)
    k = ease((t - 67.95) / .9)
    if k < 1:
        place(fr, cut("nak_walk"), 900, 905 + 40 * k, 760 * (1 - .25 * k), a=1 - k)
    nak_kneel(fr, t, 900, 905, 700, bend=-10 * ease((t - 69.0) / 2.6))
    mist(fr, t, .45 * ease((t - 71.2) / .8))
    return camera(fr, lerp(1.0, 1.05, ease(u)))


def s_voice(t):                                                     # 72.06-76.00 "ఆగు!" - the presence
    u = (t - 72.06) / 3.94
    fr = plate("bg_mist_sky")
    mist(fr, t, .55)
    eyes(fr, t, ease((t - 72.1) / .9))
    flash(fr, t, 72.06)
    dx, dy = shake(t, [72.1], 12)
    return camera(fr, lerp(1.0, 1.10, ease(u)), dx=dx, dy=dy)


def s_react(t):                                                     # 76.00-79.78 Nakula looks up, startled
    fr = plate("bg_water_edge", dark=.4, blur=3)
    eyes(fr, t, .35, y=-120)
    nak_kneel(fr, t, 900, 1420, 1500, bend=lerp(-10, 4, ease((t - 76.1) / .9)))
    mist(fr, t, .35)
    return camera(fr, 1.0 + .02 * ease((t - 76) / 3.8))


def s_drink(t):                                                     # 79.78-84.53 ignores it and drinks
    fr = plate("bg_water_edge", dark=.4)
    nak_kneel(fr, t, 900, 905, 700, bend=lerp(4, -14, ease((t - 80.3) / 2.4)))
    ripples(fr, t, 760, 915, 82.4)
    mist(fr, t, .3)
    eyes(fr, t, .25, y=-140)
    return camera(fr, lerp(1.08, 1.16, ease((t - 79.78) / 4.75)), cy=820)


def shore(t, dark=0.0):
    fr = plate("bg_shore_wide", dark=dark)
    return fr


def s_fall_nak(t):                                                  # 84.53-88.39 Nakula collapses on the shore
    fr = shore(t)
    fall(fr, t, "nak", 84.75, .8, stand=("nak_kneel", 700, 880, 300))
    mist(fr, t, .3)
    dx, dy = shake(t, [85.55])
    return camera(fr, lerp(1.12, 1.04, ease((t - 84.53) / 3.86)), cx=700, cy=820, dx=dx, dy=dy)


def s_sah(t):                                                       # 88.39-92.83 Sahadeva arrives, same fate
    fr = shore(t)
    lying(fr, "nak")
    u = ease((t - 88.45) / 2.9)
    x = lerp(1640, 1260, u)
    bob = abs(math.sin(t * 2 * math.pi * .9)) * 8 * (1 - ease((t - 91.2) / .3))
    if t < 91.55:
        place(fr, cut("sah_walk"), x, 900 - bob, 470)
    else:
        fall(fr, t, "sah", 91.55, .8, stand=("sah_walk", 1260, 900, 470))
    mist(fr, t, .3)
    dx, dy = shake(t, [92.35])
    return camera(fr, 1.04, dx=dx, dy=dy)


def s_arjuna(t):                                                    # 92.83-96.20 Arjuna shoots at the voice
    fr = plate("bg_mist_sky")
    eyes(fr, t, .55, y=-90)
    mist(fr, t, .35)
    pull = .5 + .5 * math.cos(2 * math.pi * (t - 93.45) / .9)
    place(fr, cut("arj_bow_items"), 820, 1100, 980, rot=2 * pull)   # the narration says he shoots: bow only here
    arrows(fr, t, [93.45, 94.35, 95.25])
    return camera(fr, lerp(1.0, 1.05, ease((t - 92.83) / 3.4)))


def s_bhima(t):                                                     # 96.20-99.24 Bhima wants to fight
    fr = shore(t, dark=.1)
    mist(fr, t, .35)
    s = 1 + .025 * math.sin((t - 96.2) * 7) * ease((t - 96.4) / .4)
    place(fr, cut("bhi_angry"), 960, 1120, 1000 * s)
    dx, dy = shake(t, [96.6, 97.9], 7)
    return camera(fr, lerp(1.0, 1.06, ease((t - 96.2) / 3.0)), dx=dx, dy=dy)


def s_both_fall(t):                                                 # 99.24-104.78 both drink and fall
    fr = shore(t)
    lying(fr, "nak"); lying(fr, "sah")
    fall(fr, t, "arj", 100.15)
    fall(fr, t, "bhi", 101.75)
    mist(fr, t, .3)
    dx, dy = shake(t, [100.95, 102.55])
    return camera(fr, lerp(1.0, 1.04, ease((t - 99.24) / 5.5)), dx=dx, dy=dy)


def four(fr):
    for w in ("nak", "sah"):
        lying(fr, w)


def s_yud_walk(t):                                                  # 104.78-107.91 Yudhishthira arrives
    fr = shore(t, dark=.08)
    four(fr)
    u = ease((t - 104.8) / 3.0)
    bob = abs(math.sin(t * 2 * math.pi * .8)) * 8
    place(fr, cut("yud_walk"), lerp(60, 330, u), 930 - bob, 560)
    lying(fr, "arj"); lying(fr, "bhi")                              # front row drawn over him
    mist(fr, t, .25)
    return camera(fr, 1.02)


def s_yud_grief(t):                                                 # 107.91-111.92 sees them; breaks down
    if t < 109.6:
        fr = shore(t, dark=.12)
        four(fr)
        k = ease((t - 107.95) / 1.0)
        place(fr, cut("yud_walk"), 330, 930, 560, a=1 - k)
        place(fr, cut("yud_kneel"), 330, 940, 560 * (1 - .12 * k) if k < 1 else 493, a=k)
        lying(fr, "arj"); lying(fr, "bhi")
        mist(fr, t, .25)
        return camera(fr, lerp(1.0, 1.15, ease((t - 107.91) / 1.7)), cx=600, cy=800)
    fr = plate("bg_shore_wide", dark=.2, blur=6)
    place(fr, cut("yud_kneel"), 960, 2050, 2000, rot=-1.5 * ease((t - 109.6) / 2))
    mist(fr, t, .2)
    fr = camera(fr, lerp(1.0, 1.05, ease((t - 109.6) / 2.3)))
    fade = ease((t - 111.4) / .5)
    return fr * (1 - fade)


SHOTS = [(63.30, 67.90, s_walk), (67.90, 72.06, s_kneel), (72.06, 76.00, s_voice), (76.00, 79.78, s_react),
         (79.78, 84.53, s_drink), (84.53, 88.39, s_fall_nak), (88.39, 92.83, s_sah), (92.83, 96.20, s_arjuna),
         (96.20, 99.24, s_bhima), (99.24, 104.78, s_both_fall), (104.78, 107.91, s_yud_walk), (107.91, 111.92, s_yud_grief)]


def frame(t: float) -> np.ndarray:
    for i, (a, b, fn) in enumerate(SHOTS):
        if a <= t < b or (i == len(SHOTS) - 1 and t >= a):
            f = fn(t)
            if i + 1 < len(SHOTS) and t > b - XF / 2 and SHOTS[i + 1][2] is not s_voice:
                k = (t - (b - XF / 2)) / XF
                f = f * (1 - k) + SHOTS[i + 1][2](t) * k
            elif i > 0 and t < a + XF / 2 and fn is not s_voice:
                k = (a + XF / 2 - t) / XF
                f = f * (1 - k) + SHOTS[i - 1][2](t) * k
            return np.clip(f, 0, 1)
    return np.zeros((H, W, 3), np.float32)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", default=str(B.ROOT / "output/HKstories-ep2-yaksha-SAMPLE2-lake.mp4"))
    ap.add_argument("--frames", help="only write PNG frames at these sample-relative seconds")
    a = ap.parse_args()
    out = Path(a.o); wd = out.parent / (out.stem + "_work"); wd.mkdir(parents=True, exist_ok=True)
    if a.frames:
        for s in a.frames.split(","):
            f = frame(T0 + float(s))
            cv2.imwrite(str(wd / f"f{float(s):05.1f}.png"), (f[..., ::-1] * 255).astype(np.uint8))
        print(wd); return
    ass = wd / "captions.ass"; B.captions(T0, ass)
    vid = wd / "video.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-vf", f"vignette=PI/5,{B.LS.subs_filter(ass)},format=yuv420p",
                           "-c:v", "libx264", "-preset", "medium", "-crf", "18", str(vid)], stdin=subprocess.PIPE)
    n = int(round((T1 - T0) * FPS))
    for i in range(n):
        ff.stdin.write((frame(T0 + i / FPS) * 255).astype(np.uint8).tobytes())
    ff.stdin.close()
    if ff.wait():
        raise SystemExit("ffmpeg failed")
    mix = wd / "mix.wav"; B.audio(T0, T1, mix)
    print(out, B.loudness.master(vid, mix, out))


if __name__ == "__main__":
    main()
