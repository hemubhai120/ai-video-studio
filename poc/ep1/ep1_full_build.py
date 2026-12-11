#!/usr/bin/env python3
"""HKstories Ep1 (Jambavan & Krishna) - the complete episode, built on the user's narration (25 lines).

  python3 poc/ep1/ep1_full_build.py --voice <folder with L01.wav..L25.wav> --ai-voice "Google AI Studio" [--draft]

* Timing comes from the recordings: lines placed one after another (0.7 s gap), one shot per line;
  visual cues are keyed to words inside the line (narration_sync alignment).
* Scenes 6-7 are rendered by test67_rig_build.py (Blender bone rigs, crowd, calendar) as one segment;
  scenes 1-5 and 8-11 are composited here from the stills made by ep1_assets.py (+ the Ep1 master/sheet art),
  2.5D parallax plates, rig sequences, panels, particles and labels.
* One mix for the whole episode (test67_rig_build.build_audio: pads without hiss, SFX, background kept
  >= 22 dB under the voice), mastered to -14 LUFS / -1 dBTP.
* Labelled AI-generated voice / NOT FOR UPLOAD when --ai-voice is given. Never publishes anything.
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

import test67_rig_build as R
from test67_rig_build import B, MD, NS, narrator, loudness, runtime, FPS, W, H, SR, TD, PD

FD = PD / "full"
ALL = [lid for lid, _sc, _opt, _txt in MD.P.LINES]
TEXT = {lid: txt for lid, _sc, _opt, txt in MD.P.LINES}
SID = {lid: s["id"][1:] for lid, s in zip(ALL, json.loads((PD / "storyboard.json").read_text(encoding="utf-8"))["scenes"])}
LEAD, GAP, TAIL = .6, .7, 1.6
CH = PD / "characters"
SHEET = {"satrajit": ("satrajit/sheet_s52.png", (709, 0, 957, 768)),
         "satrajit_side": ("satrajit/sheet_s52.png", (40, 0, 234, 768)),
         "jambavati": ("jambavati/sheet_s41.png", (410, 0, 625, 768)),
         "jambavan_young": ("jambavan_young/sheet_s32.png", (335, 0, 775, 768))}


# ------------------------------------------------------------------ timeline (whole episode)
def timeline(vdir: Path) -> dict:
    L, t = {}, LEAD
    for lid in ALL:
        x = R.read_wav(vdir / f"{lid}.wav")
        d = x.size / SR
        al = NS.shift(NS.align(NS.phrases(TEXT[lid]), NS.speech_segments(x, SR)), t)
        L[lid] = {"text": TEXT[lid], "start": float(t), "end": float(t + d), "al": al, "pcm": x}
        t += d + GAP
    for a_, b_ in zip(ALL, ALL[1:]):                 # a caption never overlaps the next line's caption
        L[a_]["cap_end"] = min(L[a_]["end"] + .25, L[b_]["start"] - .07)
    cut = lambda lid: L[lid]["start"] - R.CUT_PRE  # noqa: E731
    shots = []
    for i, lid in enumerate(ALL):
        a = 0.0 if i == 0 else cut(lid)
        b = cut(ALL[i + 1]) if i + 1 < len(ALL) else L[lid]["end"] + TAIL
        shots.append((SID[lid], a, b, lid))

    def wt(lid: str, word: str, frac: float = .5) -> float:
        for i, ph in enumerate(L[lid]["al"]):
            if word in ph["text"]:
                return float(NS.word_time(L[lid]["al"], i, word))
        print(f"[ep1] cue word not found: {lid} {word}")
        return L[lid]["start"] + frac * (L[lid]["end"] - L[lid]["start"])
    return {"lines": L, "wt": wt, "shots": shots, "end": shots[-1][2], "cut": cut}


# ------------------------------------------------------------------ drawing helpers
def ease(x: float) -> float:
    return B.ease(min(max(x, 0.0), 1.0))


def grade(f: np.ndarray, rgb, k: float = 1.0) -> np.ndarray:
    return f * (1 - k + k * np.array(rgb, np.float32))


def sepia(f: np.ndarray, k: float = 1.0) -> np.ndarray:
    lum = f @ np.array([.299, .587, .114], np.float32)
    s = np.stack([lum * 1.07, lum * .86, lum * .62], -1)
    return np.clip(f * (1 - k) + s * k, 0, 1)


def vignette(w: int, h: int, k: float = .55) -> np.ndarray:
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.sqrt(((x - w / 2) / (w * .62)) ** 2 + ((y - h / 2) / (h * .62)) ** 2)
    return (1 - k * np.clip(r - .35, 0, 1) ** 1.5)[..., None].astype(np.float32)


def framed(img: np.ndarray, border: int = 10, col=(0, 0, 0)) -> np.ndarray:
    out = np.zeros((img.shape[0] + 2 * border, img.shape[1] + 2 * border, 4), np.float32)
    out[..., :3] = col
    out[..., 3] = 1
    out[border:-border, border:-border, :3] = img[..., :3]
    return out


def rgb_of(path: Path, crop=None, size=None) -> np.ndarray:
    im = Image.open(path).convert("RGB")
    if crop:
        im = im.crop(crop)
    if size:
        im = im.resize(size, Image.LANCZOS)
    return np.asarray(im, np.float32) / 255


def rays(f: np.ndarray, cx: float, cy: float, n: int, r0: float, r1: float, rot: float, col, a: float) -> None:
    """Soft light rays (comic sun-burst), additive."""
    lay = np.zeros(f.shape[:2], np.float32)
    for k in range(n):
        ang = rot + k * 2 * math.pi / n
        p1 = (cx + math.cos(ang - .04) * r1, cy + math.sin(ang - .04) * r1)
        p2 = (cx + math.cos(ang + .04) * r1, cy + math.sin(ang + .04) * r1)
        cv2.fillPoly(lay, [np.array([(cx + math.cos(ang) * r0, cy + math.sin(ang) * r0), p1, p2], np.int32)], 1.0,
                     cv2.LINE_AA)
    lay = cv2.GaussianBlur(lay, (0, 0), 6)[..., None]
    f += lay * np.array(col, np.float32) * a


def coins(f: np.ndarray, t: float, t0: float, w: int, h: int, sc: float, n: int = 90) -> None:
    """Gold coins falling from the top and piling (deterministic)."""
    r = np.random.RandomState(5)
    x0 = r.rand(n) * w * .7 + w * .15
    d0 = r.rand(n) * 2.2
    vy = (900 + r.rand(n) * 500) * sc
    rad = (9 + r.rand(n) * 9) * sc
    for k in range(n):
        dt = t - t0 - d0[k]
        if dt < 0:
            continue
        y = min(-30 * sc + vy[k] * dt + 600 * dt * dt * sc, h * (.86 - .04 * ((k * 7) % 5)))
        sq = abs(math.cos(dt * 9 + k))
        cv2.ellipse(f, (int(x0[k]), int(y)), (int(rad[k]), max(1, int(rad[k] * (.3 + .7 * sq)))), 0, 0, 360,
                    (.98, .78, .22), -1, cv2.LINE_AA)
        cv2.ellipse(f, (int(x0[k]), int(y)), (int(rad[k]), max(1, int(rad[k] * (.3 + .7 * sq)))), 0, 0, 360,
                    (.55, .36, .05), max(1, int(2 * sc)), cv2.LINE_AA)


def paw(f: np.ndarray, cx: float, cy: float, s: float, rot: float, col, a: float) -> None:
    lay = np.zeros(f.shape[:2], np.float32)
    c, si = math.cos(rot), math.sin(rot)
    P = lambda dx, dy: (int(cx + (dx * c - dy * si) * s), int(cy + (dx * si + dy * c) * s))  # noqa: E731
    cv2.ellipse(lay, P(0, .25), (int(.42 * s), int(.34 * s)), math.degrees(rot), 0, 360, 1.0, -1, cv2.LINE_AA)
    for dx, dy in ((-.45, -.25), (-.17, -.45), (.17, -.45), (.45, -.25)):
        cv2.circle(lay, P(dx, dy), max(1, int(.13 * s)), 1.0, -1, cv2.LINE_AA)
    lay = cv2.GaussianBlur(lay, (0, 0), 1.5)[..., None] * a
    f *= 1 - lay
    f += lay * np.array(col, np.float32)


def _runs(text: str):
    """Split into (is_latin, chunk) runs (Noto Sans Telugu has no Latin glyphs)."""
    out = []
    for ch in text:
        lat = ch.isascii() and ch.isalnum()
        if out and (out[-1][0] == lat or (not ch.isalnum())):
            out[-1][1] += ch
        else:
            out.append([lat, ch])
    return out


def mixed(d: ImageDraw.ImageDraw, xy, text: str, fte, flat, fill, stroke: int, measure: bool = False) -> float:
    x, y = xy
    for lat, chunk in _runs(text):
        fnt = flat if lat else fte
        if not measure:
            d.text((x, y + (fte.size - fnt.size) * .55 if lat else y), chunk, font=fnt, fill=fill, stroke_width=stroke,
                   stroke_fill=(0, 0, 0, 255))
        x += d.textlength(chunk, font=fnt)
    return x - xy[0]


class Captions:
    def __init__(self, sc: float):
        self.sc = sc
        self.te = B.font("NotoSansTelugu-Bold.ttf", int(54 * sc))
        self.lat = B.font("NotoSans-Bold.ttf", int(50 * sc))
        self.cache: dict = {}

    def render(self, key, text, maxw) -> np.ndarray:
        if key in self.cache:
            return self.cache[key]
        tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
        lines, cur = [], ""
        for w_ in text.split():
            cand = (cur + " " + w_).strip()
            if mixed(tmp, (0, 0), cand, self.te, self.lat, None, 0, True) > maxw and cur:
                lines.append(cur)
                cur = w_
            else:
                cur = cand
        lines.append(cur)
        lh = int(self.te.size * 1.55)
        im = Image.new("RGBA", (int(maxw + 40 * self.sc), lh * len(lines) + int(30 * self.sc)), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for i, ln in enumerate(lines):
            tw = mixed(d, (0, 0), ln, self.te, self.lat, None, 0, True)
            mixed(d, ((im.width - tw) / 2, 10 * self.sc + i * lh), ln, self.te, self.lat, (255, 255, 255, 255),
                  int(5 * self.sc))
        self.cache[key] = np.asarray(im, np.float32) / 255
        return self.cache[key]


class Labels:
    """Kinetic labels: slide/scale in with a back-out ease, rounded plate behind."""

    def __init__(self, sc: float):
        self.sc = sc
        self.cache: dict = {}
        self.fnt = B.font("NotoSansTelugu-Bold.ttf", int(46 * sc))
        self.big = B.font("NotoSerifTelugu-Bold.ttf", int(96 * sc))
        lat = list(B.FONTS.rglob("NotoSans-Bold.ttf"))
        self.lat = B.font("NotoSans-Bold.ttf", int(150 * sc)) if lat else self.big
        self.lat_s = B.font("NotoSans-Bold.ttf", int(40 * sc)) if lat else self.fnt

    def lat_for(self, fnt):
        if fnt is self.lat:
            return self.lat
        return B.font("NotoSans-Bold.ttf", int(fnt.size * .92))

    def img(self, text: str, fnt, fill, plate) -> np.ndarray:
        key = (text, id(fnt), fill, plate)
        if key not in self.cache:
            d = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
            flat = self.lat_for(fnt)
            tw = mixed(d, (0, 0), text, fnt, flat, None, 0, True)
            bb = d.textbbox((0, 0), "అగ", font=fnt, stroke_width=int(4 * self.sc))
            pad = int(22 * self.sc)
            im = Image.new("RGBA", (int(tw) + 2 * pad + int(8 * self.sc), bb[3] - bb[1] + 2 * pad), (0, 0, 0, 0))
            g = ImageDraw.Draw(im)
            if plate:
                g.rounded_rectangle((0, 0, im.width - 1, im.height - 1), radius=int(18 * self.sc), fill=plate)
            mixed(g, (pad, pad - bb[1]), text, fnt, flat, fill, int(4 * self.sc))
            self.cache[key] = np.asarray(im, np.float32) / 255
        return self.cache[key]

    def show(self, f, text, x, y, t, t0, big=False, fill=(255, 236, 190, 255), plate=(20, 14, 10, 170), dur=None,
             anchor="c", fnt=None) -> None:
        if t < t0 or (dur and t > t0 + dur + .3):
            return
        q = B.back_out(min((t - t0) / .35, 1))
        a = min(1, (t - t0) / .2)
        if dur and t > t0 + dur:
            a *= 1 - (t - t0 - dur) / .3
        im = self.img(text, fnt or (self.big if big else self.fnt), fill, plate)
        s = max(.05, q)
        im2 = cv2.resize(im, (max(1, int(im.shape[1] * s)), max(1, int(im.shape[0] * s))))
        ox = {"c": im2.shape[1] / 2, "l": 0}[anchor]
        B.overlay(f, im2, x - ox, y - im2.shape[0] / 2, a)


# ------------------------------------------------------------------ episode
SMOKE = {"on": False}


def _img(path: Path) -> Path:
    """--smoke: stand-in for a still that is not generated yet (never used for a real render)."""
    if path.exists() or not SMOKE["on"]:
        return path
    return TD / ("plates/chamber.png" if "plates" in str(path) else "chars/yadava_1.png")


def build(vdir: Path, draft: bool, out: Path) -> Path:
    sc = .5 if draft else 1.0
    w, h = int(W * sc), int(H * sc)
    TL = timeline(vdir)
    L, wt, cut = TL["lines"], TL["wt"], TL["cut"]
    seqs = R.render_sequences(False)
    RF = R.RigFrames(seqs)
    sel = json.loads((CH / "selection.json").read_text(encoding="utf-8"))
    lab, tx, capr = Labels(sc), B.Text(sc), Captions(sc)
    cal = R.Calendar(int(h * .17))
    vig = vignette(w, h)
    dust = B.Particles(70, 7, w, h)
    embers = B.Particles(60, 11, w, h)

    def cutout(name: str) -> np.ndarray:
        if name in SHEET:
            p, crop = SHEET[name]
            q = FD / "work" / "crops" / f"{name}.png"           # own file per crop (load_rgba caches by stem)
            if not q.exists():
                q.parent.mkdir(parents=True, exist_ok=True)
                Image.open(CH / p).convert("RGB").crop(crop).save(q)
            return B.load_rgba(q)
        return B.load_rgba(_img(FD / "chars" / f"{name}.png"))
    jewel = B.load_rgba(CH / "syamantaka" / sel["syamantaka"]["master"])
    cuts = {k: cutout(k) for k in ("satrajit", "satrajit_side", "jambavati", "jambavan_young", "prasena", "ugrasena",
                                   "satrajit_point", "satrajit_kneel", "satrajit_bow", "family")}
    whisper_rgb = rgb_of(FD / "chars" / "whisper.png", crop=(0, 0, 768, 920)) if (FD / "chars" / "whisper.png").exists() \
        else np.zeros((10, 10, 3), np.float32) + .5
    yadava = []
    for k in range(1, 5):
        y_ = B.load_rgba(TD / "chars" / f"yadava_{k}.png")
        y_[..., :3] *= np.array([.85, .8, .78], np.float32)
        yadava.append(y_)
    portrait = {c: rgb_of(CH / c / sel[c]["master"]) for c in ("krishna", "satrajit", "jambavati", "jambavan")}

    plates: dict = {}

    def plate(name: str, move: str = "push-in", k: float = .05, folder: Path = FD) -> B.Plate:
        key = (name, move, k)
        if key not in plates:
            plates[key] = B.Plate(_img(folder / "plates" / f"{name}.png"), w, h, move, k)
        return plates[key]

    cues: list = []

    def cue(name, t, vol):
        cues.append((name, float(t), vol))

    # ---------------- per-shot cue times (also used for SFX)
    T = {
        "pd": wt("L02", "పోరాడాడు"), "iravai": wt("L02", "ఇరవై"),
        "dwaraka": wt("L03", "ద్వారకలో"), "surya": wt("L03", "సూర్యుడే"), "mani3": wt("L03", "మణిని"),
        "syam": wt("L03", "శమంతకమణి"), "praja": wt("L04", "ప్రజలు"), "surya4": wt("L04", "సూర్యుడే"),
        "ettu": wt("L05", "ఎనిమిది"), "ugra": wt("L06", "ఉగ్రసేనుడికి"), "no": wt("L06", "ఇవ్వలేదు"),
        "pras": wt("L07", "ప్రసేనుడు"), "veta": wt("L07", "వేటకు"), "tirigi": wt("L07", "తిరిగి"),
        "chevi": wt("L08", "చెవి"), "adavi": wt("L09", "అడవికి"), "simham": wt("L10", "సింహం"),
        "elugu": wt("L10", "ఎలుగుబంటి"), "guha": wt("L11", "గుహలోకి"), "lopala": wt("L11", "లోపలికి"),
        "ascharya": wt("L17", "ఆశ్చర్యంతో"), "vishnu": wt("L18", "విష్ణువువి"), "samudra": wt("L18", "సముద్రం"),
        "setu": wt("L18", "సేతువు"), "lanka": wt("L18", "లంక"), "rama": wt("L18", "రాముడివి"),
        "taaki": wt("L19", "తాకి"), "jvati": wt("L21", "జాంబవతిని"), "mani21": wt("L21", "మణిని"),
        "sabha": wt("L22", "రాజసభలో"), "tirigi22": wt("L22", "తిరిగి"), "bhag": wt("L24", "భాగవతం"),
        "chavithi": wt("L24", "చవితి"),
    }
    S = {sid: (a, b) for sid, a, b, _ in TL["shots"]}
    cue("wind", .2, .6)
    cue("thud", T["pd"] - .03, .9)
    cue("shimmer", T["mani3"], .8)
    cue("shimmer", T["surya4"], .7)
    cue("tick", T["ettu"], .8)
    cue("step", T["veta"], .4)
    cue("stinger", T["chevi"], .5)
    cue("step", S["4b"][0] + .6, .3)
    cue("roar", T["elugu"], .35)
    cue("wind", S["5b"][0], .6)
    cue("shimmer", T["vishnu"], .9)
    cue("thud", T["lanka"], .5)
    cue("shimmer", T["taaki"], .7)
    cue("shimmer", T["mani21"], .6)
    cue("shimmer", T["tirigi22"], .6)
    cue("taiko", S["11a"][0] + .1, .5)

    k_raise_n = seqs["k_raise"][1]

    def fi(t, t0):
        return int(round((t - t0) * FPS))

    # ---------------- shots
    def s1a(t, lt, p, a, b):
        f = sepia(plate("ramayana_camp", "push-in", .06).frame(p), .65) * .85
        q = ease(lt / .9)
        B.place(f, cuts["jambavan_young"], w * .66, h * (.66 + (1 - q) * .1), h * .62, alpha=q)
        embers.draw(f, t, 1.6, col=(1, .7, .3))
        return f

    def s1b(t, lt, p, a, b):
        f = R.punch(plate("arena", "push-in", .05, TD).frame(p), R.hitpulse(t, [T["pd"]], .09, 5)) * .7
        f = grade(f, (1.1, .85, .7), .6)
        RF.place(f, "j_fight", fi(t, a), w * .76, h * .92, h * .56)
        RF.place(f, "k_fight", fi(t, a), w * .24, h * .93, h * .52)
        B.burst(f, t, T["pd"], w * .5, h * .5, 41, sc=sc, col=(1, .85, .5))
        if t >= T["iravai"] - .2:
            d = 1 + 27 * ease((t - T["iravai"] + .2) / 1.4)
            cal.draw(f, w * .5, h * .17, d, flip=d < 28)
        return f

    def s2a(t, lt, p, a, b):
        f = plate("sun_shore", "push-in", .05).frame(p) * .95
        rays(f, w * .5, h * .27, 18, h * .05, h * .6, t * .08, (1, .75, .35), .25)
        B.glow(f, w * .5, h * .27, h * .1, (1, .85, .5), .6)
        B.place(f, cuts["satrajit_kneel"], w * .42, h * .74, h * .44)
        q = ease((t - T["surya"] + .3) / max(T["syam"] - T["surya"], .8))
        if t >= T["surya"] - .3:
            jy = h * (.27 + .33 * q)
            B.glow(f, w * .5, jy, h * .06, (1, .7, .25), 1.2)
            B.place(f, jewel, w * .5, jy, h * .08)
        lab.show(f, "ద్వారక", w * .06, h * .08, t, T["dwaraka"], dur=2.2, anchor="l")
        lab.show(f, "శమంతకమణి", w * .5, h * .5, t, T["syam"], big=True, fill=(255, 214, 120, 255))
        if t < a + .25:
            f = f + (1 - (t - a) / .25) * .8
        return f

    def s2b(t, lt, p, a, b):
        f = plate("dwaraka_street", "pull-out", .05).frame(p) * .9
        q = ease(lt / (b - a))
        sx, sy, sh = w * .5, h * (.60 + .06 * q), h * (.42 + .16 * q)
        B.place(f, cuts["satrajit"], sx, sy, sh)
        g = .9 + .5 * ease((t - T["surya4"]) / .5) if t > T["surya4"] else .9
        B.glow(f, sx, sy - sh * .16, h * .07, (1, .75, .3), g)
        rays(f, sx, sy - sh * .16, 14, h * .03, h * .35, t * .2, (1, .8, .4), .18 * g)
        for k, (fi_, x, y, hh, ph) in enumerate(R.CROWD[4:]):
            bow = ease((t - T["praja"] - ph * .1) / .5) * 6
            B.place(f, yadava[fi_], w * x, h * (y + .12), h * hh, rot=bow * (1 if k % 2 else -1) * .5)
        if t > T["surya4"]:
            f = f + .25 * max(0, 1 - (t - T["surya4"]) / .6) * np.array([1, .85, .55], np.float32)
        return f

    def s2c(t, lt, p, a, b):
        f = plate("treasury", "push-in", .06).frame(p) * .85
        coins(f, t, a + .1, w, h, sc)
        B.place(f, cuts["satrajit"], w * .74, h * .66, h * .55)
        lab.show(f, "రోజూ 8 భారాల బంగారం", w * .5, h * .18, t, T["ettu"] - .1, fill=(255, 220, 110, 255))
        return f

    def s3a(t, lt, p, a, b):
        f = plate("court", "push-in", .05).frame(p) * .85
        B.place(f, cuts["ugrasena"], w * .5, h * .47, h * .16, alpha=.9)
        hl = ease((t - T["ugra"]) / .4) if t > T["ugra"] else 0
        B.glow(f, w * .5, h * .45, h * .07, (1, .9, .6), .5 * hl)
        lab.show(f, "రాజు ఉగ్రసేనుడు", w * .5, h * .34, t, T["ugra"], dur=2.5)
        RF.place(f, "k_raise", min(fi(t, a + .4), k_raise_n // 2), w * .26, h * .93, h * .52, loop=False)
        turn = ease((t - T["no"] + .15) / .35) if t > T["no"] - .15 else 0
        im = cuts["satrajit"] if turn < .5 else cuts["satrajit_side"]
        sq = abs(1 - 2 * turn)
        sat = cv2.resize(im, (max(1, int(im.shape[1] * max(sq, .08))), im.shape[0]))
        B.place(f, sat, w * .74, h * .70, h * .5, flip=turn >= .5)
        return f

    def s3b(t, lt, p, a, b):
        f = plate("city_gate", "push-in", .05).frame(p)
        dim = 1 - .45 * ease((t - T["tirigi"]) / 1.0) if t > T["tirigi"] else 1
        q = ease((t - a - .2) / max(T["tirigi"] - a, 1))
        bob = abs(math.sin(t * 9)) * h * .01 * (1 - q)
        if q < .98:
            B.place(f, cuts["prasena"], w * (.5 + .05 * (1 - q)), h * (.82 - .30 * q) - bob, h * (.42 - .34 * q),
                    alpha=1 - ease((q - .85) / .13))
            dust.draw(f, t, 2.0, col=(.7, .6, .45))
        lab.show(f, "ప్రసేనుడు", w * .5, h * .14, t, T["pras"], dur=2.2)
        return f * dim

    def s4a(t, lt, p, a, b):
        f = plate("market", "push-in", .05).frame(p) * .8
        f = grade(f, (1.15, .8, .65), .7)
        B.place(f, cuts["satrajit_point"], w * .40, h * .62, h * .66)
        for k in range(9):
            tk = T["chevi"] + k * .16
            if t < tk:
                continue
            q = B.back_out(min((t - tk) / .25, 1))
            tile = framed(cv2.resize(whisper_rgb, (int(w * .3), int(w * .3 * 1.2))), int(5 * sc))
            B.place(f, tile, w * (.18 + .32 * (k % 3)), h * (.2 + .2 * (k // 3)), h * .19 * q, rot=(k % 2 - .5) * 6)
        if t > T["chevi"]:
            M = cv2.getRotationMatrix2D((w / 2, h / 2), 6 * ease((t - T["chevi"]) / .6), 1.06)
            f = cv2.warpAffine(f, M, (w, h), borderMode=cv2.BORDER_REFLECT)
        return f

    def s4b(t, lt, p, a, b):
        f = plate("forest_edge", "drift-right", .05).frame(p) * .95
        u = (t - a) / (b - a)
        for k, (fi_, x, y, hh, ph) in enumerate(R.CROWD[:9]):
            uu = ease(u * 1.3 - ph * .05)
            step = t * 3.2 + ph
            B.place(f, yadava[fi_], w * (x * .6 + .35 + .1 * uu), h * (y + .06 - .14 * uu) - abs(math.sin(math.pi * step))
                    * h * .006, h * hh * (.9 - .35 * uu), rot=math.sin(math.pi * step) * 2)
        RF.place(f, "k_walk", fi(t, a), w * (.05 + .45 * ease(u)), h * .95, h * .55)
        dust.draw(f, t, .8, col=(.95, .85, .5))
        return f

    def s5a(t, lt, p, a, b):
        f = plate("clearing", "push-in", .04).frame(p)
        M = cv2.getRotationMatrix2D((w / 2, h / 2), 6 * p, 1.08)
        f = cv2.warpAffine(f, M, (w, h), borderMode=cv2.BORDER_REFLECT) * .8
        tx_ = w * (.5 + .3 * math.sin((t - a) * .9))
        ty_ = h * (.62 + .08 * math.cos((t - a) * .7))
        y, x = np.ogrid[0:h, 0:w]
        torch = np.exp(-(((x - tx_) / (w * .35)) ** 2 + ((y - ty_) / (w * .35)) ** 2))[..., None].astype(np.float32)
        f = f * (.55 + .9 * torch * np.array([1.1, .95, .7], np.float32))
        for k in range(5):
            if t > T["simham"] - .3 + k * .08:
                paw(f, w * (.25 + .11 * k), h * (.80 - .07 * k), h * .03, -.5, (.12, .1, .08), .8)
        for k in range(4):
            if t > T["elugu"] - .2 + k * .12:
                paw(f, w * (.40 + .13 * k), h * (.66 - .08 * k + .03 * (k % 2)), h * .055, -.2, (.05, .04, .04),
                    ease((t - T["elugu"] + .2 - k * .12) / .2))
        lab.show(f, "సింహం", w * .26, h * .88, t, T["simham"], dur=2.6)
        lab.show(f, "ఎలుగుబంటి", w * .62, h * .48, t, T["elugu"], fill=(255, 190, 120, 255))
        return f

    def s5b(t, lt, p, a, b):
        f = plate("cavemouth", "push-in", .07, TD).frame(p) * .8
        u = ease((t - T["guha"]) / max(T["lopala"] - T["guha"] + 1.2, 1))
        RF.place(f, "k_walk", fi(t, a), w * (.28 + .22 * u), h * (.86 - .20 * u), h * (.42 - .26 * u),
                 tint=(.03, .03, .06), alpha=1 - ease((t - T["lopala"] - .3) / .8))
        for k, (fi_, x, y, hh, ph) in enumerate(R.CROWD[4:]):
            B.place(f, yadava[fi_], w * x, h * (y + .1), h * hh, rot=math.sin(t * 1.3 + ph) * 1.2)
        dk = ease((t - T["lopala"]) / (b - T["lopala"] + .01)) if t > T["lopala"] else 0
        return f * (1 - .85 * dk)

    def s8a(t, lt, p, a, b):
        f = plate("arena", "push-in", .05, TD).frame(p) * .5
        sh = ease(lt / 1.5)
        beam = np.zeros((h, w), np.float32)
        cv2.fillPoly(beam, [np.array([(w * .2, 0), (w * .45, 0), (w * .55, h * .95), (w * .05, h * .95)], np.int32)], 1.0)
        beam = cv2.GaussianBlur(beam, (0, 0), 30 * sc)[..., None]
        f = f + beam * sh * .35 * np.array([1, .95, .8], np.float32)
        RF.place(f, "k_raise", 0, w * .30, h * .82, h * .46, loop=False)
        RF.place(f, "j_idle", fi(t, a) // 2, w * .72, h * .99, h * .50)   # tired: slow breathing, lower in frame
        if t > T["ascharya"] - .2:
            for k in range(5):                                            # sweat glints (BhP 10.56.25)
                ph = (t * 1.7 + k * .37) % 1
                cv2.circle(f, (int(w * (.66 + .025 * k)), int(h * (.56 + .02 * (k % 2)) + ph * h * .03)),
                           max(1, int(3 * sc)), (.95, .97, 1.0), -1, cv2.LINE_AA)
        dust.draw(f, t, .3, col=(.95, .9, .75))
        return f

    def s8b(t, lt, p, a, b):
        panels = [("sea_part", T["samudra"]), ("setu", T["setu"]), ("lanka", T["lanka"])]
        if t < T["samudra"] - .2:
            f = cv2.GaussianBlur(plate("arena", "push-in", .03, TD).frame(.5), (0, 0), 8 * sc) * .45
            im = portrait["krishna"]
            pr = framed(cv2.resize(im, (int(w * .7), int(w * .7 * im.shape[0] / im.shape[1]))), int(6 * sc), (1, .85, .4))
            g = ease((t - a) / .6)
            B.glow(f, w * .5, h * .45, h * .2, (1, .85, .5), .8 * g)
            B.place(f, pr, w * .5, h * .45, h * .62 * (.92 + .08 * g), alpha=g)
            lab.show(f, "విష్ణువు", w * .5, h * .1, t, T["vishnu"], big=True, fill=(255, 220, 130, 255))
            return f
        if t > T["rama"] - .1:
            g = ease((t - T["rama"] + .1) / .5)
            f = cv2.GaussianBlur(plate("arena", "push-in", .03, TD).frame(.5), (0, 0), 8 * sc) * .45
            B.glow(f, w * .5, h * .45, h * .22, (1, .85, .5), .9)
            jy = cuts["jambavan_young"]
            B.place(f, jy, w * .5, h * .55, h * .62, alpha=g)
            lab.show(f, "ఆ రాముడివి నువ్వే!", w * .5, h * .12, t, T["rama"], big=True, fill=(255, 220, 130, 255))
            return f
        f = np.zeros((h, w, 3), np.float32) + np.array([.12, .09, .06], np.float32)
        for k, (nm, tk) in enumerate(panels):
            if t < tk - .2:
                continue
            q = B.back_out(min((t - tk + .2) / .35, 1))
            img = sepia(plate(nm, "push-in", .05).frame(min((t - tk + .2) / 3, 1)), .55)
            ph_ = int(h * .3)
            tile = framed(cv2.resize(img[int(h * .3):int(h * .3) + int(w * .62)], (int(w * .92), ph_)), int(6 * sc),
                          (.9, .75, .45))
            B.place(f, tile, w * .5, h * (.2 + .3 * k), h * .3 * q)
        lab.show(f, "రామాయణం — జాంబవంతుని జ్ఞాపకం", w * .5, h * .045, t, T["samudra"] - .2,
                 fill=(255, 225, 170, 255))
        return f

    def s9a(t, lt, p, a, b):
        f = plate("chamber", "push-in", .07, TD).frame(p) * .62
        RF.place(f, "j_idle", fi(t, a) // 2, w * .68, h * .97, h * .50)
        RF.place(f, "k_raise", fi(t, a), w * .30, h * .90, h * .54, loop=False)
        if t > T["taaki"] - .3:
            B.glow(f, w * .52, h * .40, h * .07, (1, .85, .5), ease((t - T["taaki"] + .3) / .5))
        dust.draw(f, t, .25, col=(1, .9, .6))
        return f

    def s9b(t, lt, p, a, b):
        f = cv2.GaussianBlur(plate("chamber", "drift-left", .03, TD).frame(p), (0, 0), 6 * sc) * .55
        B.place(f, jewel, w * .82, h * .30, h * .07)
        B.glow(f, w * .82, h * .30, h * .05, (1, .7, .25), .8 + .2 * math.sin(t * 4))
        im = portrait["krishna"]
        z = 1 + .03 * math.sin(lt * 1.2)
        pr = framed(cv2.resize(im, (int(w * .8 * z), int(w * .8 * z * im.shape[0] / im.shape[1]))), int(6 * sc), (1, .85, .4))
        B.place(f, pr, w * .48, h * .54, h * .7 * z)
        return f

    def s9c(t, lt, p, a, b):
        f = plate("chamber", "drift-right", .05, TD).frame(p) * .62
        RF.place(f, "j_idle", fi(t, a) // 2, w * .22, h * .93, h * .50)
        ja = ease((t - T["jvati"] + .3) / .6) if t > T["jvati"] - .3 else 0
        if ja > 0:
            B.glow(f, w * .5, h * .55, h * .12, (1, .85, .55), .5 * ja)
            B.place(f, cuts["jambavati"], w * .5, h * (.73 - .02 * ja), h * .5, alpha=ja)
            lab.show(f, "జాంబవతి", w * .5, h * .2, t, T["jvati"])
        RF.place(f, "k_raise", min(fi(t, a), k_raise_n // 2), w * .80, h * .93, h * .5, loop=False, flip=True)
        u = ease((t - T["mani21"]) / 1.2) if t > T["mani21"] else 0
        jx, jy = w * (.36 + .32 * u), h * (.62 - .18 * u + .1 * math.sin(math.pi * u) * -1)
        B.glow(f, jx, jy, h * .045, (1, .7, .25), 1.0)
        B.place(f, jewel, jx, jy, h * .06)
        return f

    def s10a(t, lt, p, a, b):
        f = plate("hall", "push-in", .06).frame(p) * .88
        B.place(f, cuts["ugrasena"], w * .5, h * .46, h * .15)
        RF.place(f, "k_raise", min(fi(t, a), k_raise_n // 2), w * .24, h * .93, h * .5, loop=False)
        B.place(f, cuts["satrajit"], w * .76, h * .70, h * .5, flip=True)
        u = ease((t - T["tirigi22"] + .3) / 1.0)
        jx, jy = w * (.36 + .30 * u), h * (.56 - .06 * math.sin(math.pi * u))
        B.glow(f, jx, jy, h * .04, (1, .7, .25), 1.0)
        B.place(f, jewel, jx, jy, h * .055)
        lab.show(f, "రాజసభ", w * .06, h * .08, t, T["sabha"], dur=2.2, anchor="l")
        return f

    def s10b(t, lt, p, a, b):
        f = cv2.GaussianBlur(plate("hall", "push-in", .03).frame(.6), (0, 0), 7 * sc) * .55
        q = ease(lt / (b - a))
        B.place(f, cuts["satrajit_bow"], w * .5, h * (.58 + .04 * q), h * .72)
        return f * (1 - .35 * q)

    def s10c(t, lt, p, a, b):
        f = plate("chavithi", "push-in", .08).frame(p) * .9
        fl = .85 + .15 * math.sin(t * 13) * math.sin(t * 7.3)
        B.glow(f, w * .5, h * .55, h * .12, (1, .7, .3), .35 * fl)
        B.place(f, cuts["family"], w * .5, h * .86, h * .36)
        lab.show(f, "భాగవతం 10.57.42", w * .5, h * .1, t, T["bhag"], dur=3.0)
        lab.show(f, "సంప్రదాయం", w * .5, h * .18, t, T["chavithi"], fill=(255, 210, 120, 255))
        if lt < .4:
            f = f + (1 - lt / .4) * .6 * np.array([1, .8, .45], np.float32)
        return f

    def s11a(t, lt, p, a, b):
        f = cv2.GaussianBlur(plate("chavithi", "push-in", .03).frame(1.0), (0, 0), 14 * sc) * .35
        q = B.back_out(min(lt / .5, 1))
        lab.show(f, "HKstories", w * .5, h * .40, t, a + .1, plate=None, fill=(255, 226, 150, 255), fnt=lab.lat)
        lab.show(f, "ఫాలో అవ్వండి", w * .5, h * .52, t, a + .5, plate=(200, 40, 36, 255), fill=(255, 255, 255, 255))
        lab.show(f, "దృశ్యాలు AI సహాయంతో చిత్రించబడ్డాయి", w * .5, h * .62, t, a + .8, plate=None,
                 fill=(220, 220, 220, 255))
        B.glow(f, w * .5, h * .40, h * .1 * max(q, .1), (1, .8, .4), .35)
        return f

    DRAW = {"1a": s1a, "1b": s1b, "2a": s2a, "2b": s2b, "2c": s2c, "3a": s3a, "3b": s3b, "4a": s4a, "4b": s4b,
            "5a": s5a, "5b": s5b, "8a": s8a, "8b": s8b, "9a": s9a, "9b": s9b, "9c": s9c, "10a": s10a, "10b": s10b,
            "10c": s10c, "11a": s11a}
    wm_text = ("AI-GENERATED VOICE · TEST PREVIEW · NOT FOR UPLOAD · AI-assisted illustrations" if R.VOICE.get("ai")
               else "TEST PREVIEW · NARRATION NOT YET APPROVED · NOT FOR UPLOAD · AI-assisted illustrations")

    def frame(t: float) -> np.ndarray:
        sid, a, b, lid = next((s for s in TL["shots"] if s[1] <= t < s[2]), TL["shots"][-1])
        if sid[0] in "67":    # frame rounding at the rig segment's edges: use the neighbouring shot
            sid, a, b, lid = next(s for s in TL["shots"] if s[0] == ("8a" if t > cut("L14") else "5b"))
        lt, p = t - a, min(max((t - a) / (b - a), 0), 1)
        f = DRAW[sid](t, lt, p, a, b)
        f = f * vig
        if lt < .12 and sid != "1a":
            f *= .2 + .8 * lt / .12
        if t < .3:
            f *= t / .3
        if t > TL["end"] - .6:
            f *= max(0, (TL["end"] - t) / .6)
        for l_ in ALL:
            if L[l_]["start"] - .05 <= t <= L[l_].get("cap_end", L[l_]["end"] + .25):
                cap = capr.render(l_, L[l_]["text"], w * .86)
                B.overlay(f, cap, (w - cap.shape[1]) / 2, h * .80, 1)
        if R.VOICE.get("final"):
            R.brand(f, sc)
        else:
            wm = tx.render("wmfull", wm_text, tx.small, (255, 255, 255, 190), int(2 * sc), w * .95)
            B.overlay(f, wm, (w - wm.shape[1]) / 2, h * .955, .85)
        return np.clip(f, 0, 1)

    def encode(path: Path, t0: float, n: int, tag: str) -> None:
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                               "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                               "-pix_fmt", "yuv420p", "-profile:v", "high", "-an", str(path)], stdin=subprocess.PIPE)
        for i in range(n):
            t = t0 + i / FPS
            ff.stdin.write((frame(t) * 255).astype(np.uint8).tobytes())
            if i % 150 == 0:
                print(f"[ep1-full] {tag} frame {i}/{n} t={t:.1f}", flush=True)
        ff.stdin.close()
        if ff.wait() != 0:
            raise SystemExit("ffmpeg failed")

    if SMOKE["on"]:                                    # one frame per shot (start, middle, end) -> PNG sheet
        tiles = []
        for sid, a, b, _ in TL["shots"]:
            if sid[0] in "67":
                continue
            for t in (a + .05, (a + b) / 2, b - .05):
                tiles.append(cv2.resize(frame(t), (216, 384)))
        while len(tiles) % 6:
            tiles.append(np.zeros_like(tiles[0]))
        rows = [np.hstack(tiles[i:i + 6]) for i in range(0, len(tiles), 6)]
        sheet = (np.vstack(rows) * 255).astype(np.uint8)
        Image.fromarray(sheet).save(out.with_suffix(".smoke.jpg"))
        print("[ep1-full] smoke sheet", out.with_suffix(".smoke.jpg"))
        return out
    work = FD / "work"
    work.mkdir(parents=True, exist_ok=True)
    sfx = "-draft" if draft else ""
    t67 = cut("L12")
    nA = int(round(t67 * FPS))
    segA = work / f"segA{sfx}.mp4"
    encode(segA, 0.0, nA, "scenes 1-5")
    # scenes 6-7: the rig build, as a segment of this timeline (lead/tail = the cut offsets)
    R.LEAD, R.TAIL = L["L12"]["start"] - t67, cut("L17") - L["L16"]["end"]
    R.VOICE.update({"dir": vdir, "segment": True})
    seg = R.build(draft, False)
    n67 = int(round(seg["TL"]["end"] * FPS))
    for name, tt, vol in seg["cues"]:
        cues.append((name, tt + t67, vol))
    t8 = (nA + n67) / FPS
    nB = int(round(TL["end"] * FPS)) - nA - n67
    segB = work / f"segB{sfx}.mp4"
    encode(segB, t8, nB, "scenes 8-11")
    lst = work / "concat.txt"
    lst.write_text("".join(f"file '{p}'\n" for p in (segA, seg["video"], segB)), encoding="utf-8")
    joined = work / f"joined{sfx}.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
                    str(joined)], check=True)
    # one mix for the whole episode
    R.LINES = ALL
    mix, used = R.build_audio(TL, cues)
    out.parent.mkdir(parents=True, exist_ok=True)
    lv = loudness.master(joined, mix, out, lufs=-14.0, max_tp=-1.0)
    rep = {"video": str(out), "duration_s": round(TL["end"], 2),
           "shots": [(s, round(a, 2), round(b, 2)) for s, a, b, _ in TL["shots"]],
           "lines": {k: (round(v["start"], 2), round(v["end"], 2)) for k, v in L.items()},
           "loudness": lv, "sfx": [(n_, round(t_, 2)) for n_, t_, _ in cues],
           "voice": (f"AI-GENERATED voice supplied by the user ({R.VOICE['ai']}), one file cut into 25 lines; "
                     "not a human recording; tool licence not checked by the studio; NOT approved"
                     if R.VOICE.get("ai") else f"user narration from {vdir} (NOT yet approved)"),
           "visuals": "AI-assisted illustrations (local SSD-1B) + Blender bone rigs; scenes 6-7 by test67_rig_build"}
    out.with_suffix(".json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    srt = []
    for i, lid in enumerate(ALL, 1):
        def ts(x):
            return f"{int(x // 3600):02d}:{int(x % 3600 // 60):02d}:{int(x % 60):02d},{int(round(x % 1 * 1000)) % 1000:03d}"
        srt.append(f"{i}\n{ts(L[lid]['start'])} --> {ts(L[lid]['end'])}\n{L[lid]['text']}\n")
    out.with_suffix(".srt").write_text("\n".join(srt), encoding="utf-8")
    print(json.dumps({k: rep[k] for k in ("video", "duration_s", "loudness")}, ensure_ascii=False))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--voice", type=Path, required=True, help="folder with L01.wav..L25.wav")
    ap.add_argument("--ai-voice", metavar="TOOL", help="the narration is AI-generated by TOOL (labels the video)")
    ap.add_argument("--draft", action="store_true")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--final", action="store_true",
                    help="approved final: continuous narration (short gaps), HKstories bug, no preview watermark")
    ap.add_argument("--smoke", action="store_true", help="test: one frame per shot, stand-ins for missing stills")
    a = ap.parse_args()
    R.VOICE["ai"] = a.ai_voice
    SMOKE["on"] = a.smoke
    if a.final:
        global LEAD, GAP
        LEAD, GAP = .3, .08                         # continuous delivery: ~0.4 s between lines incl. edge padding
        R.GAP, R.CUT_PRE = GAP, .04
        R.VOICE["final"] = True
    R.VOICE["src"] = str(a.voice)
    import contextlib
    with (contextlib.nullcontext() if a.smoke else runtime.JobLock("ep1-full")):   # smoke test: frames only
        dst = FD / "narration"
        man = narrator.import_lines(a.voice, dst, ALL)
        for lid, v in man["lines"].items():
            for w_ in v["inspection"]["warnings"]:
                print(f"[voice] {lid}: {w_}")
        out = a.out or B.ROOT / "output" / f"HKstories-ep1-full{'-draft' if a.draft else ''}.mp4"
        build(dst, a.draft, out)


if __name__ == "__main__":
    main()
