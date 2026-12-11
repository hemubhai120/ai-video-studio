#!/usr/bin/env python3
"""Ep1 scenes 6-7 test, v2: Blender bone-rigged characters + PLACEHOLDER Telugu voice + SFX + music.

Differences from test67_build.py (kept unchanged for reproducibility):
  * timing comes from the real audio: espeak-ng Telugu placeholder lines L12-L16 (lead 0.4 s, gaps 0.7 s);
    word cues = speech segments of each line (studio.production.narration_sync) + letter position;
  * characters move with Blender bone rigs (blender_rig.py / rig_anim.py) built on the approved sheets:
    6a Krishna walks in (silhouette), 6b Jambavan charges then roars, 6c Krishna raises a hand calmly
    (ARTISTIC - not stated in the text) while Jambavan growls, 7a both fight (punch / block / counter);
  * synthesized SFX + an ambient "mystery" bed + battle drums, mixed and mastered to -14 LUFS, <= -1 dBTP.
The voice is a robot placeholder: the video is watermarked PLACEHOLDER VOICE - NOT FOR UPLOAD.

  python3 poc/ep1/test67_rig_build.py [--draft] [--rerender] [--voice DIR]   # DIR: the user's L12..L16 recordings
Output: output/HKstories-ep1-test-scenes6-7-rig.mp4 (+ .json)
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).parent))

import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import make_docs as MD  # noqa: E402
import rig_anim as RA  # noqa: E402
import test67_build as B  # noqa: E402
from studio import runtime  # noqa: E402
from studio.production import loudness, music  # noqa: E402
from studio.production import narration_sync as NS  # noqa: E402
from studio.production import narrator  # noqa: E402

FPS, W, H = B.FPS, B.W, B.H
SR = 48000
TD, PD = B.TD, B.PD
AUD = TD / "audio"
SEQ = TD / "rig" / "seq"
LINES = B.LINES
LEAD, GAP, TAIL = 0.4, 0.7, 1.0
CUT_PRE = 0.35                 # a shot starts this long before its line
VOICE = {"dir": None}          # set by --voice: the user's narration recordings (L12..L16.*)
RECORDINGS = PD / "recordings" / "voice-test-1"   # where the user's L12..L16 go


def import_voice(src: Path) -> Path:
    """The user's L12..L16 recordings -> <test67>/narration/ via studio.production.narrator (format checks,
    48 kHz mono, edge-silence trim only; manifest with SHA-256; approved=False until the user approves)."""
    placeholder = {narrator.sha256(q) for q in AUD.glob("*.wav")}          # espeak test lines
    for lid in LINES:
        q = narrator.find_take(src, lid)
        if q is not None and narrator.sha256(q) in placeholder:
            raise SystemExit(f"[voice] {q.name} is the espeak placeholder, not a narrator recording")
    dst = TD / "narration"
    man = narrator.import_lines(src, dst, LINES, narrator=VOICE.get("narrator"))
    VOICE["manifest"] = man
    for lid, v in man["lines"].items():
        for w_ in v["inspection"]["warnings"]:
            print(f"[voice] {lid}: {w_}")
    for w_ in man["consistency"]:
        print(f"[voice] consistency: {w_}")
    return dst


# ------------------------------------------------------------------ timing from the placeholder audio
def read_wav(p: Path) -> np.ndarray:
    with wave.open(str(p)) as w:
        assert w.getframerate() == SR and w.getnchannels() == 1
        return np.frombuffer(w.readframes(w.getnframes()), np.int16)


def timeline() -> dict:
    text = {lid: txt for lid, _sc, _opt, txt in MD.P.LINES}
    L, t = {}, LEAD
    for lid in LINES:
        x = read_wav((VOICE["dir"] or AUD) / f"{lid}.wav")
        d = x.size / SR
        segs = NS.speech_segments(x, SR)
        al = NS.shift(NS.align(NS.phrases(text[lid]), segs), t)
        L[lid] = {"text": text[lid], "start": float(t), "end": float(t + d), "al": al, "pcm": x}
        t += d + GAP

    def wt(lid: str, word: str) -> float:
        for i, ph in enumerate(L[lid]["al"]):
            if word in ph["text"]:
                return float(NS.word_time(L[lid]["al"], i, word))
        raise KeyError(word)
    for a_, b_ in zip(LINES, LINES[1:]):
        L[a_]["cap_end"] = min(L[a_]["end"] + .25, L[b_]["start"] - .07)
    cut = lambda lid: L[lid]["start"] - CUT_PRE  # noqa: E731
    shots = [("6a", 0.0, cut("L13")), ("6b", cut("L13"), cut("L14")), ("6c", cut("L14"), cut("L15")),
             ("7a", cut("L15"), cut("L16")), ("7b", cut("L16"), L["L16"]["end"] + TAIL)]
    return {"lines": L, "wt": wt, "shots": shots, "end": shots[-1][2]}


# ------------------------------------------------------------------ rig sequences (Blender)
_BRAND: dict = {}


def brand(f: np.ndarray, sc: float) -> None:
    """Channel bug 'HKstories', top-right, the whole video (final renders)."""
    if sc not in _BRAND:
        from PIL import ImageDraw
        fnt = B.font("NotoSans-Bold.ttf", int(38 * sc))
        d = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
        bb = d.textbbox((0, 0), "HKstories", font=fnt)
        pad = int(14 * sc)
        im = Image.new("RGBA", (bb[2] - bb[0] + 2 * pad, bb[3] - bb[1] + 2 * pad), (0, 0, 0, 0))
        g = ImageDraw.Draw(im)
        g.rounded_rectangle((0, 0, im.width - 1, im.height - 1), radius=int(12 * sc), fill=(15, 10, 8, 150))
        g.text((pad - bb[0], pad - bb[1]), "HKstories", font=fnt, fill=(255, 214, 120, 255))
        _BRAND[sc] = np.asarray(im, np.float32) / 255
    im = _BRAND[sc]
    B.overlay(f, im, f.shape[1] - im.shape[1] - 28 * sc, 40 * sc, .85)


def punch(f: np.ndarray, z: float) -> np.ndarray:
    """Whole-frame camera punch-in by z (0.03 = 3 %), centred."""
    if z < .002:
        return f
    h, w = f.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2, h * .55), 0, 1 + z)
    return cv2.warpAffine(f, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def hitpulse(t: float, hits, k: float = .05, d: float = 7.0) -> float:
    return sum(k * math.exp(-(t - x) * d) for x in hits if 0 <= t - x < 1)


class Calendar:
    """Day counter: a sun/moon clock dial that turns once per day + a flip-calendar page with the day number."""

    def __init__(self, size: int):
        self.S = S = size
        self.num = B.font("NotoSerifTelugu-Bold.ttf", int(S * .5))
        self.hdr = B.font("NotoSansTelugu-Bold.ttf", int(S * .16))
        self.cache: dict = {}

    def _page(self, day: int, squash: float):
        from PIL import Image, ImageDraw
        key = (day, round(squash, 2))
        if key in self.cache:
            return self.cache[key]
        S = self.S
        im = Image.new("RGBA", (int(S * .9), int(S * 1.0)), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((4, S * .08, im.width - 4, im.height - 4), radius=int(S * .08), fill=(250, 244, 228, 255),
                            outline=(40, 30, 20, 255), width=max(2, S // 60))
        d.rounded_rectangle((4, S * .08, im.width - 4, S * .34), radius=int(S * .08), fill=(196, 40, 36, 255))
        d.rectangle((4, S * .24, im.width - 4, S * .34), fill=(196, 40, 36, 255))
        tw = d.textlength("రోజు", font=self.hdr)
        d.text(((im.width - tw) / 2, S * .085), "రోజు", font=self.hdr, fill=(255, 255, 255, 255))
        for rx in (.3, .7):
            d.ellipse((im.width * rx - S * .04, S * .02, im.width * rx + S * .04, S * .14), outline=(60, 60, 60, 255),
                      width=max(2, S // 50))
        n = Image.new("RGBA", (im.width, int(S * .62)), (0, 0, 0, 0))
        dn = ImageDraw.Draw(n)
        tw = dn.textlength(str(day), font=self.num)
        dn.text(((n.width - tw) / 2, -S * .1), str(day), font=self.num, fill=(30, 24, 20, 255))
        nh = max(1, int(n.height * squash))
        n = n.resize((n.width, nh))
        im.alpha_composite(n, (0, int(S * .36 + (S * .62 - nh) / 2)))
        arr = np.asarray(im, np.float32) / 255
        if len(self.cache) > 400:
            self.cache.clear()
        self.cache[key] = arr
        return arr

    def _dial(self, d: float):
        from PIL import Image, ImageDraw
        S = self.S
        im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        g = ImageDraw.Draw(im)
        a = 2 * math.pi * d                                  # sun at the top at each whole day
        up = .5 + .5 * math.cos(a)
        sky = tuple(int(n_ * (1 - up) + d_ * up) for n_, d_ in zip((22, 30, 70), (120, 180, 235))) + (255,)
        r = S * .46
        c = S / 2
        g.ellipse((c - r, c - r, c + r, c + r), fill=sky, outline=(230, 190, 90, 255), width=max(3, S // 30))
        for k in range(12):
            ang = k * math.pi / 6
            r0 = r * (.80 if k % 3 else .72)
            g.line((c + math.sin(ang) * r0, c - math.cos(ang) * r0, c + math.sin(ang) * r * .92, c - math.cos(ang) * r * .92),
                   fill=(255, 240, 200, 255), width=max(2, S // 70))
        sx, sy = c + math.sin(a) * r * .55, c - math.cos(a) * r * .55
        mx, my = c - math.sin(a) * r * .55, c + math.cos(a) * r * .55
        g.line((c, c, sx, sy), fill=(255, 236, 180, 255), width=max(3, S // 45))
        rs = S * .1
        for k in range(8):
            ang = k * math.pi / 4 + a
            g.line((sx + math.cos(ang) * rs * 1.1, sy + math.sin(ang) * rs * 1.1,
                    sx + math.cos(ang) * rs * 1.6, sy + math.sin(ang) * rs * 1.6), fill=(255, 200, 40, 255), width=max(2, S // 70))
        g.ellipse((sx - rs, sy - rs, sx + rs, sy + rs), fill=(255, 205, 50, 255))
        rm = S * .085
        g.ellipse((mx - rm, my - rm, mx + rm, my + rm), fill=(235, 235, 245, 255))
        g.ellipse((mx - rm * .45, my - rm * 1.05, mx + rm * 1.4, my + rm * .8), fill=sky)
        g.ellipse((c - S * .03, c - S * .03, c + S * .03, c + S * .03), fill=(230, 190, 90, 255))
        return np.asarray(im, np.float32) / 255

    def draw(self, f: np.ndarray, cx: float, cy: float, d: float, alpha: float = 1.0, flip: bool = True) -> None:
        day = max(1, int(d))
        fr = d - int(d)
        squash = math.sin(math.pi / 2 * fr / .3) if flip and fr < .3 and d >= 1 else 1.0   # page flips in
        squash = max(squash, .05)
        dial, page = self._dial(d), self._page(day, squash)
        gap = self.S * .12
        tot = dial.shape[1] + gap + page.shape[1]
        x0 = cx - tot / 2
        B.overlay(f, dial, x0, cy - dial.shape[0] / 2, alpha)
        B.overlay(f, page, x0 + dial.shape[1] + gap, cy - page.shape[0] / 2, alpha)


# (figure, x, feet y, height, phase) - Krishna's companions, back row first
CROWD = [(1, .18, .80, .26, .3), (3, .40, .79, .24, 1.1), (0, .62, .80, .27, 2.0), (2, .85, .81, .25, .7),
         (2, .08, .86, .33, 1.6), (0, .30, .87, .34, 2.4), (1, .52, .86, .33, .2), (3, .74, .88, .35, 1.3),
         (0, .95, .87, .33, 2.9), (3, .20, .95, .44, .9), (1, .45, .96, .46, 1.9), (2, .70, .95, .45, 2.6),
         (0, .92, .97, .47, .5)]
FIGHT_P = 1.1          # one exchange pair = Jambavan punch + Krishna counter; hits every 0.55 s


def bump(u: float) -> float:
    """0 -> 1 -> 0 over u in [0,1): quick strike, short hold, recover."""
    u = u % 1.0
    if u < .35:
        return B.ease(u / .35)
    if u < .55:
        return 1.0
    return 1 - B.ease((u - .55) / .45)


def sequences() -> dict:
    S = {}
    S["k_walk"] = ("krishna", [RA.walk(k / FPS, 1.0, .9) for k in range(30)])
    S["j_charge"] = ("jambavan", [{**RA.walk(k / FPS, 16 / FPS, 1.5, "jambavan"),
                                   "armL": -38 + 14 * math.sin(2 * math.pi * k / 16), "foreL": -30,
                                   "armR": 38 + 14 * math.sin(2 * math.pi * k / 16), "foreR": 30} for k in range(16)])
    roar = {"armL": -150, "foreL": -30, "armR": 150, "foreR": 30, "torso": 0}
    S["j_roar"] = ("jambavan", [{k: v * B.back_out(i / 9) for k, v in roar.items()} for i in range(10)])
    S["k_raise"] = ("krishna", [{"armR": 18 * B.ease(i / 30), "foreR": 150 * B.ease((i - 3) / 30), "torso": 1.5 * B.ease(i / 30)}
                                for i in range(36)])
    S["j_idle"] = ("jambavan", [{"armL": -12 - 6 * math.sin(2 * math.pi * k / 45), "foreL": -22,
                                 "armR": 12 + 6 * math.sin(2 * math.pi * k / 45), "foreR": 22,
                                 "torso": 1.5 * math.sin(2 * math.pi * k / 45)} for k in range(45)])
    n = int(round(FIGHT_P * FPS))
    kf, jf = [], []
    for i in range(n):
        u = i / n * 2                       # two halves
        b = bump(u)
        if u < 1:   # Jambavan punches (picture-left arm towards Krishna), Krishna blocks
            jf.append({"armL": -112 * b, "foreL": 8 * b, "torso": 7 * b, "armR": 20, "foreR": 25,
                       "legL": 6 * b, "legR": -4 * b})
            kf.append({"armR": 62 * b, "foreR": 115 * b, "torso": 6 * b, "armL": -10, "foreL": -10})
        else:       # Krishna counters with a straight punch, Jambavan recoils
            jf.append({"armL": -15, "foreL": -30, "armR": 35 * b, "foreR": 60 * b, "torso": -7 * b,
                       "legL": -4 * b, "legR": 6 * b})
            kf.append({"armR": 108 * b, "foreR": -6 * b, "torso": -7 * b, "armL": -18 * b, "foreL": -25 * b,
                       "footL": -6 * b})
    S["k_fight"], S["j_fight"] = ("krishna", kf), ("jambavan", jf)
    return S


SCALE = {"krishna": 1.45, "jambavan": 1.7}


def render_sequences(force: bool) -> dict:
    out = {}
    for name, (rig, frames) in sequences().items():
        d = SEQ / name
        key = json.dumps({"frames": frames, "scale": SCALE[rig], "v": 2}, sort_keys=True)
        stamp = d / "frames.key"
        if force or not stamp.exists() or stamp.read_text() != key:
            print(f"[rig] rendering {name} ({len(frames)} frames)", flush=True)
            RA.render(rig, frames, d, scale=SCALE[rig], samples=16)
            stamp.write_text(key)
        out[name] = (rig, len(frames))
    return out


class RigFrames:
    """Loads rendered RGBA frames (cached, uint8) and places them by the FEET point."""

    def __init__(self, seqs: dict):
        self.seqs, self.cache = seqs, {}
        self.geo = {}
        for rig in ("krishna", "jambavan"):
            sp = RA.spec(rig)
            self.geo[rig] = (sp["size"], sp["margin"])

    def get(self, name: str, k: int, loop: bool = True) -> tuple[str, np.ndarray]:
        rig, n = self.seqs[name]
        k = k % n if loop else min(max(k, 0), n - 1)
        key = (name, k)
        if key not in self.cache:
            self.cache[key] = np.asarray(Image.open(SEQ / name / f"{k + 1:04d}.png"))
        return rig, self.cache[key]

    def place(self, f: np.ndarray, name: str, k: int, fx: float, fy: float, body_h: float, loop: bool = True,
              alpha: float = 1.0, tint=None, flip: bool = False) -> None:
        rig, img = self.get(name, k, loop)
        (w, h), (ml, mr, mt, mb) = self.geo[rig]
        ch, cw = img.shape[:2]
        sp = ch / (h + mt + mb)                       # canvas px per texture px
        k_ = body_h / h / sp                          # frame px per canvas px
        px, py = (w / 2 + ml) * sp, (h + mt) * sp     # feet point in the canvas
        if flip:
            img = img[:, ::-1]
            px = cw - px
        M = np.float32([[k_, 0, fx - px * k_], [0, k_, fy - py * k_]])
        # warp only the bounding box region of the frame
        x0, y0 = int(max(0, fx - px * k_)), int(max(0, fy - py * k_))
        x1, y1 = int(min(f.shape[1], fx + (cw - px) * k_ + 1)), int(min(f.shape[0], fy + (ch - py) * k_ + 1))
        if x1 <= x0 or y1 <= y0:
            return
        M[0, 2] -= x0
        M[1, 2] -= y0
        o = cv2.warpAffine(img, M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT,
                           borderValue=(0, 0, 0, 0)).astype(np.float32) / 255
        a = o[..., 3:4] * alpha
        rgb = o[..., :3] if tint is None else np.broadcast_to(np.array(tint, np.float32), o[..., :3].shape)
        reg = f[y0:y1, x0:x1]
        reg *= 1 - a
        reg += rgb * a


# ------------------------------------------------------------------ audio
def _env(n, a, d):
    t = np.arange(n) / SR
    return np.minimum(t / max(a, 1e-4), 1) * np.exp(-d * t)


def _noise(n, seed, lp=2000):
    """Low-passed noise (no hiss above ~lp Hz: v3 mix fix)."""
    x = np.random.default_rng(seed).standard_normal(n)
    if lp:
        k = max(1, int(SR / lp))
        x = np.convolve(x, np.ones(k) / k, "same") * math.sqrt(k)
    return x


def sfx() -> dict:
    def tone(f0, f1, sec, dec, vol=1.0):
        n = int(sec * SR)
        ph = 2 * np.pi * np.cumsum(np.linspace(f0, f1, n)) / SR
        return vol * np.sin(ph) * _env(n, .004, dec)
    S = {}
    n = int(.25 * SR)
    S["step"] = .5 * (_noise(n, 1, 300) * _env(n, .005, 25) + tone(90, 60, .25, 20))
    n = int(2.2 * SR)
    t = np.arange(n) / SR
    S["shimmer"] = sum(np.sin(2 * np.pi * f * t + i) * np.exp(-1.6 * t) * (.5 + .5 * np.sin(2 * np.pi * (3 + i) * t))
                       for i, f in enumerate([1568, 2093, 2637, 3136])) * .12 * np.minimum(t / .4, 1)
    n = int(1.6 * SR)
    t = np.arange(n) / SR
    saw = lambda f: 2 * ((f * t) % 1) - 1  # noqa: E731  # dissonant string stinger (musical, not a voice)
    S["stinger"] = sum(saw(f * (1 + .004 * np.sin(2 * np.pi * 6 * t))) for f in (277, 293, 415, 554)) * .12 * \
        np.minimum(t / .03, 1) * np.exp(-1.8 * t)
    S["stinger"] = np.convolve(S["stinger"], np.ones(6) / 6, "same")
    n = int(1.5 * SR)
    t = np.arange(n) / SR
    growl = (2 * ((68 * (1 + .06 * np.sin(2 * np.pi * 7 * t)) * t) % 1) - 1) * (.6 + .4 * np.sin(2 * np.pi * 23 * t))
    S["roar"] = .55 * (np.convolve(growl, np.ones(20) / 20, "same") + .6 * _noise(n, 2, 900)) * \
        np.minimum(t / .12, 1) * np.exp(-1.3 * t)
    S["taiko"] = tone(70, 42, .9, 5.5, .9) + .25 * _noise(int(.9 * SR), 3, 2500) * _env(int(.9 * SR), .001, 40)
    S["impact"] = .7 * _noise(int(.4 * SR), 4, 1200) * _env(int(.4 * SR), .001, 18) + tone(110, 45, .4, 10, .8)
    n = int(1.2 * SR)
    t = np.arange(n) / SR
    S["clash"] = sum(np.sin(2 * np.pi * f * t) * np.exp(-d * t) for f, d in ((1210, 3), (1733, 4), (2467, 5), (3311, 7))) * .18 \
        + .3 * _noise(n, 5) * _env(n, .001, 40)
    x = np.zeros(int(.6 * SR))
    for i in range(7):
        s = int(i * .05 * SR)
        m = int(.06 * SR)
        x[s:s + m] += _noise(m, 10 + i, 900) * _env(m, .001, 50) * (1 - i / 9)
    S["rocks"] = .8 * x + tone(80, 40, .6, 6, .6)
    x = np.zeros(int(.7 * SR))
    for i in range(10):
        s = int((i * .035 + (i % 3) * .01) * SR)
        m = int(.02 * SR)
        x[s:s + m] += _noise(m, 30 + i) * _env(m, .0005, 120)
    S["crack"] = .7 * x + tone(200, 90, .7, 5, .3)
    S["tick"] = tone(1800, 1700, .05, 80, .25)
    S["thud"] = tone(95, 42, .6, 7, .9) + .15 * _noise(int(.6 * SR), 50, 350) * _env(int(.6 * SR), .002, 25)
    n = int(6 * SR)
    t = np.arange(n) / SR
    S["wind"] = .18 * _noise(n, 40, 500) * (.6 + .4 * np.sin(2 * np.pi * .3 * t))
    return S


def build_audio(TL: dict, cues: list[tuple[str, float, float]]) -> tuple[Path, list]:
    n = int(math.ceil(TL["end"] * SR)) + SR
    voice = np.zeros(n)
    for lid in LINES:
        L = TL["lines"][lid]
        x = L["pcm"].astype(np.float64) / 32768
        s = int(L["start"] * SR)
        voice[s:s + x.size] += x
    pk = np.max(np.abs(voice)) + 1e-9
    voice *= .5 / pk
    # music: mystery bed (whole) + battle drums during the fight, ducked under the voice
    bed = music.ambient(n / SR, "mystery", seed=17, wash=False)[:n]   # pads only: no noise wash / pings
    if bed.ndim == 2:
        bed = bed.mean(axis=1)
    bed = bed / (np.max(np.abs(bed)) + 1e-9) * .10
    S = sfx()
    drums = np.zeros(n)                                # v4: no continuous drum loop under the voice
    # duck: envelope of the voice (50 ms smoothing)
    env = np.convolve(np.abs(voice), np.ones(int(.05 * SR)) / (.05 * SR), "same")
    # speech present -> music/SFX down to ~15 % (-16 dB); hold 0.4 s so it doesn't pump between words
    sp = (env > .08 * np.percentile(env[env > 1e-4], 90)).astype(float)
    sp = np.convolve(sp, np.ones(int(.4 * SR)), "same") > 0
    for lid in LINES:                                  # whole line (incl. its inner pauses) counts as speech
        sp[int((TL["lines"][lid]["start"] - .1) * SR):int((TL["lines"][lid]["end"] + .2) * SR)] = True
    duck = 1 - .9 * sp                                 # -20 dB under speech
    duck = np.convolve(duck, np.ones(int(.12 * SR)) / (.12 * SR), "same")
    fx = np.zeros(n)
    used = []
    for name, t, vol in cues:
        x = S[name] * vol
        s = int(t * SR)
        if s >= n:
            continue
        m = min(x.size, n - s)
        fx[s:s + m] += x[:m]
        used.append((name, round(t, 2)))
    fx = .32 * np.tanh(fx / .32)                       # soft-saturate transients (less limiting at the master)
    drums = .2 * np.tanh(drums / .2)
    fx = np.convolve(fx, np.ones(6) / 6, "same")       # soften clicks / hiss
    back = (bed + drums + fx) * duck
    # keep-under: while speaking, the background RMS stays >= 22 dB below the voice RMS (0.4 s hold on the voice)
    rms = lambda x, k: np.sqrt(np.convolve(x ** 2, np.ones(k) / k, "same") + 1e-12)  # noqa: E731
    venv = cv2.dilate(rms(voice, int(.1 * SR)).astype(np.float32)[None], np.ones((1, int(.4 * SR)), np.uint8))[0]
    benv = rms(back, int(.05 * SR))
    g = np.where(sp, np.minimum(1, 10 ** (-22 / 20) * venv / benv), 1.0)
    g = np.convolve(g, np.ones(int(.03 * SR)) / (.03 * SR), "same")
    back *= g
    mix = voice + back
    sp_m = sp > 0
    vb = 10 * np.log10(np.mean(voice[sp_m] ** 2) / (np.mean(back[sp_m] ** 2) + 1e-12))
    print(f"[ep1-rig] voice-to-background during speech: {vb:.1f} dB", flush=True)
    for nm, x_ in (("voice", voice), ("background", back)):
        with wave.open(str(TD / "work" / f"stem_{nm}.wav"), "wb") as w_:
            w_.setnchannels(1)
            w_.setsampwidth(2)
            w_.setframerate(SR)
            w_.writeframes((np.clip(x_, -1, 1) * 32767).astype(np.int16).tobytes())
    mix = np.clip(mix / (np.max(np.abs(mix)) + 1e-9) * .89, -1, 1)
    st = np.stack([mix, mix], 1)
    out = TD / "work" / "rig_mix.wav"
    with wave.open(str(out), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((st * 32767).astype(np.int16).tobytes())
    return out, used


# ------------------------------------------------------------------ video
def build(draft: bool, rerender: bool) -> Path:
    sc = .5 if draft else 1.0
    w, h = int(W * sc), int(H * sc)
    TL = timeline()
    L, wt = TL["lines"], TL["wt"]
    seqs = render_sequences(rerender)
    R = RigFrames(seqs)
    sel = json.loads((PD / "characters" / "selection.json").read_text(encoding="utf-8"))
    boy = B.load_rgba(TD / "chars" / "boy.png")
    nurse = B.load_rgba(TD / "chars" / "nurse.png")
    jewel = B.load_rgba(PD / "characters" / "syamantaka" / sel["syamantaka"]["master"])
    boulder = B.load_rgba(TD / "props" / "boulder.png", crop=(0, 0, 1024, 800))
    tree = B.load_rgba(TD / "props" / "tree.png", ink=True)
    arena_img = np.asarray(Image.open(TD / "plates" / "arena.png").convert("RGB"), np.float32) / 255
    # battle panels from the SAME rigged characters (consistent identity/costume), one pose per panel
    def rigpose(name: str, k: int) -> np.ndarray:
        a_ = np.asarray(Image.open(SEQ / name / f"{k:04d}.png")).astype(np.float32) / 255
        ys, xs = np.where(a_[..., 3] > .5)
        return a_[ys.min():ys.max() + 1, xs.min():xs.max() + 1].copy()
    nf = seqs["j_fight"][1]
    poses = [(rigpose("k_fight", nf // 4), rigpose("j_fight", nf // 4)),              # weapons: punch vs block
             (rigpose("k_fight", 1), rigpose("j_roar", seqs["j_roar"][1])),           # rocks: arms raised
             (rigpose("k_fight", 1), rigpose("j_fight", 3 * nf // 4)),                # trees
             (rigpose("k_fight", 3 * nf // 4), rigpose("j_fight", 3 * nf // 4))]      # fists: counter-punch
    panels = [B.battle_tile(k, arena_img, kp, jp, boulder, tree) for k, (kp, jp) in enumerate(poses)]
    plates = {"6a": B.Plate(TD / "plates" / "chamber.png", w, h, "push-in"),
              "6b": B.Plate(TD / "plates" / "tunnel.png", w, h, "push-in", .06),
              "6c": B.Plate(TD / "plates" / "chamber.png", w, h, "drift-left", .05),
              "7a": B.Plate(TD / "plates" / "arena.png", w, h, "push-in"),
              "7b": B.Plate(TD / "plates" / "cavemouth.png", w, h, "pull-out", .05)}
    road = B.Plate(TD / "plates" / "dwaraka_road.png", w, h, "push-in", .05)
    yadava = []
    for k in range(1, 5):                                   # dusk grade so they sit in the plates
        y_ = B.load_rgba(TD / "chars" / f"yadava_{k}.png")
        y_[..., :3] *= np.array([.78, .68, .66], np.float32)
        yadava.append(y_)
    cal = Calendar(int(h * .17))
    dust = B.Particles(70, 7, w, h)
    tx = B.Text(sc)
    k_cry = wt("L12", "కేక")
    t_name = wt("L13", "జాంబవంతుడు")
    t_words = [wt("L15", x) for x in ("ఆయుధాలు", "రాళ్లు", "చెట్లు", "పిడికిళ్లు")]
    t_day, t_28 = wt("L15", "పగలూ"), wt("L15", "రోజులు")
    t_12 = wt("L16", "పన్నెండు")
    t_go = wt("L16", "ఆశ") - .1       # they give up and turn back to Dwaraka
    TL["cues"] = {"cry": k_cry, "name": t_name, "panels": t_words, "day_cycle": t_day, "day28": t_28, "twelve": t_12}
    s6b = TL["shots"][1][1]
    t_in = s6b + .7                    # Jambavan's charge starts (eyes first)
    t_land = t_in + .55                # charge ends, roar
    walk_end = 4.0                     # Krishna stops walking in 6a
    hits = [t_day + FIGHT_P / 4 + k * FIGHT_P / 2 for k in range(int((t_28 - t_day) / (FIGHT_P / 2)) + 1)]
    # SFX cue list (name, time, volume)
    cues = [("shimmer", .1, .8)]
    cues += [("step", s, .3) for s in np.arange(.5, walk_end, .5)]
    cues += [("stinger", k_cry - .02, .9), ("roar", t_in + .05, 1.0), ("impact", t_land, .7), ("roar", t_land, .6)]
    cues += [("thud", t_name - .1, .6)]
    cues += [("thud", tw - .05, .5) for tw in t_words]     # v4: low thuds only (no noise crashes under the voice)
    cues += [("thud", hh, .25) for hh in hits]
    cues += [("taiko", t_12, .5)]                      # v3: no 28 clock ticks, no wind noise
    if VOICE.get("segment"):                           # part of the full episode: video only, cues returned
        mix, used = None, []
    else:
        mix, used = build_audio(TL, cues)

    suffix = "-draft" if draft else ""
    out = VOICE.get("out") or B.ROOT / "output" / f"HKstories-ep1-test-scenes6-7-rig{'-voice' if VOICE['dir'] else ''}{suffix}.mp4"
    tmp = TD / "work" / f"rig_video{suffix}.mp4"
    n = int(round(TL["end"] * FPS))
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                           "-pix_fmt", "yuv420p", "-profile:v", "high", "-an", str(tmp)], stdin=subprocess.PIPE)
    fi = lambda t0: int(round((t - t0) * FPS))  # noqa: E731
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
                B.place(f, boy, bx, by, h * .34)
                pulse = .75 + .25 * math.sin(t * 5.5)
                B.place(f, jewel, bx - w * .005, by + h * .012, h * .045, alpha=.95)
                B.glow(f, bx - w * .005, by + h * .012, h * .05, (1, .62, .2), .9 * pulse)
                q = B.ease(min(t, walk_end) / walk_end)
                fx_, fy_ = w * (.02 + .24 * q), h * (.80 + .04 * q)
                bob = abs(math.sin(math.pi * t / .5)) * h * .006 if t < walk_end else 0
                R.place(f, "k_walk", fi(0) if t < walk_end else 0, fx_, fy_ - bob, h * (.50 + .10 * q),
                        tint=(.02, .02, .05), alpha=B.ease(t / 1.0) * .93)
                B.glow(f, fx_, fy_ - h * .48, h * .05, (.35, .45, 1), .25 * B.ease(t / 1.5))
                dust.draw(f, t, .6)
            else:
                dt = t - k_cry
                f = plates["6a"].frame(.9, B.shake_at(t, [k_cry], 10 * sc), zoom=.12)
                f = cv2.GaussianBlur(f, (0, 0), 6 * sc) * .45
                B.place(f, nurse, w * .55 + (1 - B.ease(dt / .25)) * w * .2, h * .56, h * .62 * (1 + .04 * B.ease(dt / .3)))
                if dt < .1:
                    f = f * .3 + .7
        elif sid == "6b":
            f = plates["6b"].frame(p, B.shake_at(t, [t_land], 14 * sc))
            f *= .35 + .4 * B.ease((t - t_in) / .5)
            if t < t_in:
                k = B.ease((t - s0) / .35)
                for ex in (-.035, .035):
                    B.glow(f, w * (.5 + ex), h * .40, h * .008, (1, .62, .15), 1.6 * k)
            else:
                q = B.ease((t - t_in) / .55)
                body = h * (.30 + .52 * q)
                fy_ = h * (.62 + .34 * q)
                if t < t_land:
                    R.place(f, "j_charge", fi(t_in), w * .5, fy_, body)
                else:
                    R.place(f, "j_roar", fi(t_land), w * .5, fy_, body, loop=False)
                B.burst(f, t, t_land, w * .5, h * .92, 3, sc=sc)
                dust.draw(f, t, 2.5, col=(.55, .45, .35))
            f = punch(f, hitpulse(t, [t_land], .08, 5))
            if t >= t_name - .1:
                q = B.back_out((t - t_name + .1) / .4)
                card = tx.render("name", "జాంబవంతుడు — ఎలుగుబంట్ల రాజు", tx.lab, (255, 214, 120, 255), int(5 * sc), w * .9)
                B.overlay(f, card, (w - card.shape[1]) / 2 + (1 - q) * -w * .6, h * .10, min(1, q))
        elif sid == "6c":
            f = plates["6c"].frame(p) * .6
            R.place(f, "j_idle", fi(s0), w * .76, h * .80, h * .62)
            B.glow(f, w * .24, h * .30, h * .09, (.45, .6, 1.0), .45)
            R.place(f, "k_raise", fi(s0 + .3), w * .24, h * .86, h * .58, loop=False)
            dust.draw(f, t, .5)
            f = punch(f, .06 * B.ease(p))                    # slow push-in on the two of them
        elif sid == "7a":
            if t < t_day - .15:
                f = plates["7a"].frame(p * .4) * .25
                for k, tw in enumerate(t_words):
                    if t >= tw - .08:
                        q = B.back_out((t - tw + .08) / .22)
                        pw = w * .47
                        cx = w * (.26 if k % 2 == 0 else .74)
                        cy = h * (.26 if k < 2 else .74)
                        tile = panels[k]
                        border = np.zeros((tile.shape[0] + 16, tile.shape[1] + 16, 4), np.float32)
                        border[..., 3] = 1
                        border[8:-8, 8:-8] = tile
                        B.place(f, border, cx, cy, pw * q, rot=(k % 2 * 2 - 1) * 1.5)
                        if t - tw < .08:
                            f = f * .5 + .5
                sx, sy = B.shake_at(t, t_words, 12 * sc)
                f = np.roll(f, (int(sy), int(sx)), (0, 1))
            else:
                q = (t - t_day) / max(t_28 - t_day, .1)
                f = plates["7a"].frame(.4 + .6 * min(max(q, 0), 1), B.shake_at(t, hits, 9 * sc))
                R.place(f, "j_fight", fi(t_day), w * .79, h * .90, h * .60)
                R.place(f, "k_fight", fi(t_day), w * .21, h * .91, h * .56)
                for hh in hits:
                    hx = w * (.42 if round((hh - t_day) / (FIGHT_P / 2)) % 2 == 0 else .58)
                    B.burst(f, t, hh, hx, h * .44, int(hh * 100) % 997, n=14, sc=sc * .6, col=(1, .85, .5))
                cyc = .5 + .5 * math.cos(min(max(q, 0), 1) * 3 * 2 * math.pi)
                day = np.array([1.12, 1.0, .82], np.float32)
                f *= (day * cyc + np.array([.55, .65, 1.1], np.float32) * (1 - cyc)) * (.62 + .38 * cyc)
                cal.draw(f, w * .5, h * .15, 1 + 27 * min(max(q, 0), 1) if t < t_28 else 28.0, flip=t < t_28)
        else:   # 7b v3: the companions wait at the cave mouth, then walk back to Dwaraka (Bhagavata 10.56)
            if t < t_go + .5:     # waiting: backs to the camera, facing the cave; days pass
                f = plates["7b"].frame(min(p * 1.6, 1)) * .78
                q = min(max((t - s0) / max(t_go - s0, .1), 0), 1)
                cyc = .5 + .5 * math.cos(q * 12 * 2 * math.pi)            # 12 quick day/night cycles
                f *= np.array([.95, .9, .85], np.float32) * cyc + np.array([.45, .52, .85], np.float32) * (1 - cyc)
                for k, (fi_, x, y, hh, ph) in enumerate(CROWD):
                    sway = math.sin(t * 1.3 + ph) * 1.2
                    B.place(f, yadava[fi_], w * x, h * (y + .09), h * hh, rot=sway)
                if t >= t_12 - .3:
                    cal.draw(f, w * .5, h * .15, 12 * q, alpha=B.ease((t - t_12 + .3) / .3))
                if t > t_go:
                    g = road.frame(0) * np.array([.9, .8, .78], np.float32)
                    f = f * (1 - (t - t_go) / .5) + g * ((t - t_go) / .5)
            if t >= t_go + .5:    # walking away down the road toward the distant city
                f = road.frame(min((t - t_go) / (TL["end"] - t_go), 1)) * np.array([.9, .8, .78], np.float32)
            if t >= t_go:
                lay = []
                for k, (fi_, x, y, hh, ph) in enumerate(CROWD):
                    u = B.ease(min(max((t - t_go - ph * .12) / 4.5, 0), 1))
                    yy = y + .09 - u * (.40 - (1 - y) * .3)
                    sc_ = hh * (1 - .72 * u)
                    xx = x + (.62 - x) * u * .55
                    step = (t - t_go) * 3.2 + ph
                    bob = abs(math.sin(math.pi * step)) * sc_ * .03
                    lay.append((yy, fi_, xx, yy, sc_, bob, math.sin(math.pi * step) * 2.5))
                for _, fi_, xx, yy, sc_, bob, rot in sorted(lay):
                    if t < t_go + .5:
                        al = (t - t_go) / .5
                        B.place(f, yadava[fi_], w * xx, h * yy - h * bob, h * sc_, rot=rot, alpha=al)
                    else:
                        B.place(f, yadava[fi_], w * xx, h * yy - h * bob, h * sc_, rot=rot)
        if lt < .12 and sid != "6a":
            f *= .2 + .8 * lt / .12
        if t > TL["end"] - .5 and not VOICE.get("segment"):
            f *= max(0, (TL["end"] - t) / .5)
        for lid in LINES:
            if L[lid]["start"] - .05 <= t <= L[lid].get("cap_end", L[lid]["end"] + .25):
                cap = tx.render(lid, L[lid]["text"], tx.cap, (255, 255, 255, 255), int(5 * sc), w * .86)
                B.overlay(f, cap, (w - cap.shape[1]) / 2, h * .80, 1)
        if VOICE.get("final"):
            brand(f, sc)
        else:
            wm = tx.render("wm2", (("AI-GENERATED VOICE · TEST PREVIEW · NOT FOR UPLOAD · AI-assisted illustrations"
                                    if VOICE.get("ai") else
                                    "TEST PREVIEW · NARRATION NOT YET APPROVED · NOT FOR UPLOAD · AI-assisted illustrations")
                                   if VOICE["dir"] else
                                   "PLACEHOLDER VOICE (espeak) · TEST PREVIEW · NOT FOR UPLOAD · AI-assisted illustrations"),
                           tx.small, (255, 255, 255, 190), int(2 * sc), w * .95)
            B.overlay(f, wm, (w - wm.shape[1]) / 2, h * .955, .85)
        ff.stdin.write((np.clip(f, 0, 1) * 255).astype(np.uint8).tobytes())
        if i % 150 == 0:
            print(f"[ep1-rig] frame {i}/{n} ({sid})", flush=True)
    ff.stdin.close()
    if ff.wait() != 0:
        raise SystemExit("ffmpeg failed")
    if VOICE.get("segment"):
        return {"video": tmp, "cues": cues, "TL": TL}
    lv = loudness.master(tmp, mix, out, lufs=-14.0, max_tp=-1.0)
    rep = {"video": str(out), "duration_s": round(n / FPS, 2),
           "shots": [(s, round(a, 2), round(b, 2)) for s, a, b in TL["shots"]],
           "lines": {k: (round(v["start"], 2), round(v["end"], 2)) for k, v in L.items()},
           "cues": {k: (round(v, 2) if isinstance(v, float) else [round(x, 2) for x in v]) for k, v in TL["cues"].items()},
           "fight_hits": [round(x, 2) for x in hits], "sfx": used, "loudness": lv,
           "voice": (f"AI-GENERATED voice supplied by the user ({VOICE['ai']}), cut per line at pauses from {VOICE['src']}; "
                     "not a human recording; tool licence not checked by the studio; NOT approved"
                     if VOICE.get("ai") else
                     f"user narration from {VOICE['src']} (resampled + edge silence trimmed only; NOT yet approved)"
                     if VOICE["dir"] else "PLACEHOLDER espeak-ng Telugu (not for publication)"),
           "motion": "Blender 4.0 bone rigs on the approved sheets (hand-keyed poses, no model)",
           "artistic": ["6a Krishna's walk-in", "6c Krishna's raised hand", "7a individual punches/blocks"]}
    out.with_suffix(".srt").write_text(narrator.srt(L), encoding="utf-8")
    if VOICE.get("manifest"):
        m = VOICE["manifest"]
        rep["narration"] = {"approved": m["approved"], "consistency": m["consistency"],
                            "lines": {k: {"duration_s": v["duration_s"], "warnings": v["inspection"]["warnings"],
                                          "snr_db": v["inspection"]["snr_db"], "f0_median_hz": v["inspection"]["f0_median_hz"]}
                                      for k, v in m["lines"].items()},
                            "profile_check": m.get("profile_check")}
    out.with_suffix(".json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: rep[k] for k in ("video", "duration_s", "shots", "lines", "loudness")}, ensure_ascii=False))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--draft", action="store_true")
    ap.add_argument("--rerender", action="store_true", help="re-render the Blender sequences")
    ap.add_argument("--voice", type=Path, help="folder with the user's narration L12..L16 (.wav/.m4a/...)")
    ap.add_argument("--out", type=Path, help="output MP4 path (technical tests)")
    ap.add_argument("--narrator", help="narrator profile id (library/narrators/<id>) for the consistency check")
    ap.add_argument("--ai-voice", metavar="TOOL", help="the narration is AI-generated by TOOL (labels the preview)")
    a = ap.parse_args()
    VOICE["ai"] = a.ai_voice
    with runtime.JobLock("ep1-test67-rig"):
        if a.voice:
            VOICE["src"] = str(a.voice)
            VOICE["narrator"] = a.narrator
            VOICE["dir"] = import_voice(a.voice)
        VOICE["out"] = a.out
        build(a.draft, a.rerender)


if __name__ == "__main__":
    main()
