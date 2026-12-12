#!/usr/bin/env python3
"""Locally synthesised PLACEHOLDER music beds, ambience and sound effects (numpy only).

These sounds are original and generated on this machine, so they carry no third-party
rights (licence `generated-local`). They exist so the cue sheet, sound design and audio QC
can be built and tested end to end before real recordings are imported. They are
simple synthesis, not performances: replace them with licensed recordings (YouTube Audio
Library, Pixabay, CC0) through `python -m studio assets import` before a final mix.
Every placeholder is recorded with `"placeholder": true`, and audio QC warns when one is
used.

Music styles: violin, flute, veena (Karplus-Strong plucks over a tanpura-like drone),
orchestral (string and horn pads with soft timpani), ambient (pad). Music beds are made
loopable: the tail is crossfaded onto the head, so a bed can repeat without a click.
"""
from __future__ import annotations

import numpy as np

SR = 48000

# Mohanam-like pentatonic scale degrees (semitones from Sa) and a Hindolam-like one
SCALES = {"major-penta": [0, 2, 4, 7, 9], "minor-penta": [0, 3, 5, 8, 10], "minor": [0, 2, 3, 5, 7, 8, 10]}


# ---------------------------------------------------------------------- helpers
def _t(n: int) -> np.ndarray:
    return np.arange(n) / SR


def _filter(x: np.ndarray, lo: float | None = None, hi: float | None = None, order: int = 2) -> np.ndarray:
    """Smooth band filter in the frequency domain (whole signal at once)."""
    n = x.shape[0]
    spec = np.fft.rfft(x, axis=0)
    f = np.fft.rfftfreq(n, 1 / SR)
    g = np.ones_like(f)
    if hi:
        g = g / (1 + (f / hi) ** (2 * order))
    if lo:
        g = g * ((f / lo) ** (2 * order) / (1 + (f / lo) ** (2 * order)))
    spec *= g[:, None] if x.ndim == 2 else g
    return np.fft.irfft(spec, n=n, axis=0)


def _reverb(x: np.ndarray, seconds: float = 1.8, mix: float = 0.3, seed: int = 11) -> np.ndarray:
    """Hall-like reverb: FFT convolution with decaying, low-passed stereo noise."""
    rng = np.random.default_rng(seed)
    n_ir = int(seconds * SR)
    t = _t(n_ir)
    ir = rng.standard_normal((n_ir, 2)) * np.exp(-t * 6.9 / seconds)[:, None]
    ir = _filter(ir, hi=5000, order=1)
    ir[: int(0.012 * SR)] = 0                                  # pre-delay
    ir /= np.sqrt((ir ** 2).sum(axis=0, keepdims=True)) + 1e-12
    if x.ndim == 1:
        x = np.stack([x, x], axis=1)
    n = x.shape[0] + n_ir
    size = 1 << int(np.ceil(np.log2(n)))
    wet = np.fft.irfft(np.fft.rfft(x, size, axis=0) * np.fft.rfft(ir, size, axis=0), size, axis=0)[: x.shape[0]]
    return x * (1 - mix) + wet * mix * 1.6


def _env(n: int, attack: float, release: float) -> np.ndarray:
    e = np.ones(n)
    a, r = min(int(attack * SR), n), min(int(release * SR), n)
    if a:
        e[:a] = np.sin(np.linspace(0, np.pi / 2, a)) ** 2
    if r:
        e[n - r:] *= np.cos(np.linspace(0, np.pi / 2, r)) ** 2
    return e


def _add(out: np.ndarray, sig: np.ndarray, at: float, pan: float = 0.5) -> None:
    i0 = int(at * SR)
    if i0 >= len(out):
        return
    s = sig[: len(out) - i0]
    if s.ndim == 1:
        out[i0:i0 + len(s), 0] += s * np.cos(pan * np.pi / 2)
        out[i0:i0 + len(s), 1] += s * np.sin(pan * np.pi / 2)
    else:
        out[i0:i0 + len(s)] += s


def _hz(root: float, semis: float) -> float:
    return root * 2 ** (semis / 12)


def _normalise(x: np.ndarray, peak: float = 0.7) -> np.ndarray:
    return (x / max(np.abs(x).max(), 1e-9) * peak).astype(np.float32)


def make_loop(x: np.ndarray, length: float, xf: float = 3.0) -> np.ndarray:
    """Cut `x` (longer than length+xf) to a seamless loop: its tail is crossfaded onto its head."""
    n, k = int(length * SR), int(xf * SR)
    y = x[:n].copy()
    w = np.linspace(0, np.pi / 2, k)[:, None]
    y[:k] = x[:k] * np.sin(w) + x[n:n + k] * np.cos(w)
    return y


def _melody(rng, seconds: float, durs: tuple[float, float], scale: list[int], span: int = 7,
            rest: float = 0.2) -> list[tuple[float, float, int]]:
    """Deterministic stepwise melody: (start, duration, scale index)."""
    notes, t, idx = [], 0.5, span // 2
    while t < seconds:
        d = float(rng.uniform(*durs))
        if rng.random() > rest:
            notes.append((t, d, idx))
        idx = int(np.clip(idx + rng.choice([-2, -1, -1, 1, 1, 2, 0]), 0, span))
        t += d
    return notes


def _degree(scale: list[int], idx: int) -> int:
    return scale[idx % len(scale)] + 12 * (idx // len(scale))


# ------------------------------------------------------------------- instruments
def bowed(f: float, dur: float, vib: float = 0.004, bright: float = 1.0, seed: int = 0) -> np.ndarray:
    """Violin-like tone: additive saw harmonics, delayed vibrato, bow noise."""
    n = int(dur * SR)
    t = _t(n)
    vibrato = 1 + vib * np.sin(2 * np.pi * 5.4 * t) * np.clip((t - 0.25) / 0.4, 0, 1)
    phase = 2 * np.pi * f * np.cumsum(vibrato) / SR
    y = sum(np.sin(k * phase) / k ** (1.1 / bright) for k in range(1, 13) if k * f < 9000)
    noise = np.random.default_rng(seed).standard_normal(n) * 0.02
    return (y + noise) * _env(n, min(0.35, dur / 3), min(0.5, dur / 3))


def blown(f: float, dur: float, seed: int = 0) -> np.ndarray:
    """Bansuri-like tone: near-sine with breath noise and vibrato."""
    n = int(dur * SR)
    t = _t(n)
    vib = 1 + 0.006 * np.sin(2 * np.pi * 4.8 * t) * np.clip((t - 0.2) / 0.3, 0, 1)
    ph = 2 * np.pi * f * np.cumsum(vib) / SR
    y = np.sin(ph) + 0.18 * np.sin(2 * ph) + 0.05 * np.sin(3 * ph)
    breath = _filter(np.random.default_rng(seed).standard_normal(n), lo=1500, hi=6000) * 0.12
    return (y + breath * (0.5 + 0.5 * np.exp(-t * 4))) * _env(n, min(0.12, dur / 4), min(0.3, dur / 3))


def plucked(f: float, dur: float, decay: float = 0.996, bright: float = 0.5, seed: int = 0) -> np.ndarray:
    """Karplus-Strong plucked string (veena / tanpura). Vectorised one period at a time."""
    n = int(dur * SR)
    p = max(2, int(round(SR / f)))
    rng = np.random.default_rng(seed)
    y = np.zeros(n + p + 1)
    burst = rng.uniform(-1, 1, p)
    burst = np.convolve(burst, np.ones(3) / 3, mode="same") * (1 - bright) + burst * bright
    y[:p] = burst
    for s in range(p, n + p, p):          # each block depends only on the previous period
        e = min(s + p, n + p)
        prev = y[s - p:e - p]
        prev1 = y[s - p - 1:e - p - 1] if s - p - 1 >= 0 else np.concatenate([[0], y[s - p:e - p - 1]])
        y[s:e] = decay * 0.5 * (prev + prev1[: len(prev)])
    out = y[:n]
    return out * _env(n, 0.002, min(0.3, dur / 4))


def drone(seconds: float, sa: float, seed: int = 0) -> np.ndarray:
    """Tanpura-like drone: Pa(low) Sa Sa Sa(low) plucks, cycling."""
    out = np.zeros((int(seconds * SR), 2))
    pattern = [_hz(sa / 2, 7), sa, sa, sa / 2]
    t, k = 0.0, 0
    while t < seconds:
        f = pattern[k % 4]
        _add(out, plucked(f, 3.2, decay=0.9985, bright=0.8, seed=seed + k) * 0.35, t, pan=0.35 + 0.1 * (k % 2))
        t += 1.15
        k += 1
    return out


def pad(seconds: float, chords: list[list[float]], bar: float, voices: int = 3, harmonics: int = 14,
        trem: float = 0.0, seed: int = 0) -> np.ndarray:
    """String-section pad: detuned saw voices per chord tone, slow crossfaded chords."""
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    out = np.zeros((n, 2))
    k = 0
    while k * bar < seconds:
        chord = chords[k % len(chords)]
        start = k * bar - 1.5
        ln = int((bar + 3.0) * SR)
        t = _t(ln)
        env = _env(ln, 2.0, 2.5)
        if trem:
            env = env * (0.75 + 0.25 * np.sin(2 * np.pi * trem * t))
        for i, f in enumerate(chord):
            for v in range(voices):
                det = f * (1 + (v - (voices - 1) / 2) * 0.004)
                ph = rng.uniform(0, 2 * np.pi)
                y = sum(np.sin(h * 2 * np.pi * det * t + ph * h) / h ** 1.3 for h in range(1, harmonics) if h * det < 8000)
                _add(out, y * env * 0.06 / (1 + i * 0.2), max(start, 0) if start >= 0 else 0, pan=0.2 + 0.6 * (v / max(voices - 1, 1)))
        k += 1
    return out


def timpani(f: float = 55.0, dur: float = 2.5, seed: int = 0) -> np.ndarray:
    n = int(dur * SR)
    t = _t(n)
    y = np.sin(2 * np.pi * f * t * (1 + 0.02 * np.exp(-t * 8))) * np.exp(-t * 2.2)
    hit = _filter(np.random.default_rng(seed).standard_normal(n), hi=400) * np.exp(-t * 25) * 0.6
    return (y + hit) * _env(n, 0.003, 0.4)


# ------------------------------------------------------------------- music beds
def music(style: str, mood: str, seconds: float = 48.0, seed: int = 1) -> np.ndarray:
    """A loopable placeholder music bed `seconds` long (stereo float32)."""
    rng = np.random.default_rng(seed)
    total = seconds + 4.0
    out = np.zeros((int(total * SR), 2))
    sa = 146.83                                              # D3
    minor = mood in ("tense", "sad", "mystical", "grief")
    scale = SCALES["minor-penta" if minor else "major-penta"]
    if style == "violin":
        out += pad(total, [[sa / 2, sa * 1.5], [sa / 2, sa * 1.335]], bar=8.0, voices=2, harmonics=8, seed=seed) * 0.6
        for st, d, idx in _melody(rng, total - 3, (1.4, 3.2), scale, rest=0.25):
            _add(out, bowed(_hz(sa * 2, _degree(scale, idx)), d + 0.4, seed=seed + int(st * 10)) * 0.22, st, pan=0.45)
        out = _reverb(out, 2.4, 0.35, seed)
    elif style == "flute":
        out += drone(total, sa, seed) * 0.7
        for st, d, idx in _melody(rng, total - 3, (0.6, 1.8), scale, rest=0.3):
            _add(out, blown(_hz(sa * 2, _degree(scale, idx)), d + 0.2, seed=seed + int(st * 10)) * 0.25, st, pan=0.55)
        out = _reverb(out, 2.0, 0.3, seed)
    elif style == "veena":
        out += drone(total, sa, seed) * 0.6
        for st, d, idx in _melody(rng, total - 3, (0.35, 1.1), scale, rest=0.15):
            f = _hz(sa, _degree(scale, idx))
            _add(out, plucked(f, d + 1.5, decay=0.9975, bright=0.35, seed=seed + int(st * 10)) * 0.5, st, pan=0.5)
        out = _reverb(out, 1.4, 0.22, seed)
    elif style == "orchestral":
        d, f_, bb, c, a = sa / 2, _hz(sa / 2, 3), _hz(sa / 2, -4), _hz(sa / 2, -2), _hz(sa / 2, 7)
        chords = ([[d, a, d * 2, f_ * 2], [bb, f_, bb * 2, d * 2], [_hz(d, -2), _hz(d, 5), c * 2, _hz(d, 10) * 2],
                   [a / 2, _hz(a, 4) / 2 * 2, a, _hz(a, 7)]] if minor else
                  [[d, a, d * 2, _hz(d, 4) * 2], [_hz(d, 5), _hz(d, 12), _hz(d, 9) * 2, _hz(d, 5) * 2],
                   [_hz(d, 7), _hz(d, 14), _hz(d, 11) * 2, _hz(d, 7) * 2], [d, a, d * 2, _hz(d, 4) * 2]])
        out += pad(total, chords, bar=6.0, voices=3, harmonics=16, trem=8.0 if mood == "tense" else 0.0, seed=seed)
        horns = pad(total, [[c[0] * 2] for c in chords], bar=12.0, voices=2, harmonics=6, seed=seed + 5)
        out += horns * 0.5
        for k in range(int(total / 12)):
            _add(out, timpani(d, 3.0, seed=seed + k) * (0.35 if mood == "tense" else 0.2), k * 12 + 0.2)
        out = _reverb(out, 2.8, 0.38, seed)
    elif style == "ambient":
        from studio.production.music import ambient
        bed = ambient(total, "mystery" if minor else "devotional", seed=seed)
        return make_loop(_normalise(bed.astype(np.float64)), seconds)
    else:
        raise ValueError(f"unknown music style {style!r}")
    return make_loop(_normalise(out), seconds)


# --------------------------------------------------------------------- ambience
def ambience(kind: str, seconds: float = 30.0, seed: int = 2) -> np.ndarray:
    rng = np.random.default_rng(seed)
    total = seconds + 4.0
    n = int(total * SR)
    t = _t(n)
    if kind == "forest":
        out = _filter(rng.standard_normal((n, 2)), lo=200, hi=2500) * 0.05
        out *= (0.7 + 0.3 * np.sin(2 * np.pi * t / 9.0))[:, None]
        for _ in range(int(total * 0.8)):                      # bird chirps (FM sweeps)
            at, ln = rng.uniform(0, total - 1), rng.uniform(0.06, 0.18)
            m = int(ln * SR)
            tt = _t(m)
            f0 = rng.uniform(2500, 4800)
            chirp = np.sin(2 * np.pi * (f0 * tt + rng.uniform(-3000, 3000) * tt ** 2)) * np.sin(np.pi * tt / ln) ** 2
            for r in range(int(rng.integers(1, 4))):
                _add(out, chirp * 0.08, at + r * ln * 1.3, pan=rng.uniform(0.1, 0.9))
    elif kind == "lake":
        base = _filter(rng.standard_normal((n, 2)), lo=150, hi=1100)
        mod = _filter(rng.standard_normal(n), hi=1.2)
        mod = 0.5 + 0.5 * mod / (np.abs(mod).max() + 1e-9)
        out = base * mod[:, None] * 0.25
        for _ in range(int(total * 1.5)):                      # small drips/laps
            at = rng.uniform(0, total - 0.3)
            m = int(0.09 * SR)
            tt = _t(m)
            f0 = rng.uniform(600, 1400)
            _add(out, np.sin(2 * np.pi * (f0 + 1800 * tt) * tt) * np.exp(-tt * 45) * 0.05, at, rng.uniform(0.2, 0.8))
    elif kind == "wind":
        out = _filter(rng.standard_normal((n, 2)), lo=80, hi=900)
        gust = _filter(rng.standard_normal(n), hi=0.25)
        gust = 0.35 + 0.65 * (gust - gust.min()) / (np.ptp(gust) + 1e-9)
        out *= gust[:, None] * 0.3
    elif kind == "mystic":
        out = np.zeros((n, 2))
        for f, a in ((55.0, 0.3), (82.4, 0.2), (110.0, 0.12), (164.8, 0.05)):
            ph = rng.uniform(0, 6.28)
            lfo = 0.7 + 0.3 * np.sin(2 * np.pi * rng.uniform(0.03, 0.08) * t + ph)
            out[:, 0] += np.sin(2 * np.pi * f * t + ph) * a * lfo
            out[:, 1] += np.sin(2 * np.pi * (f * 1.002) * t + ph) * a * lfo
        out += _filter(rng.standard_normal((n, 2)), lo=300, hi=3000) * 0.02
        out = _reverb(out, 3.0, 0.3, seed)
    else:
        raise ValueError(f"unknown ambience {kind!r}")
    return make_loop(_normalise(out, 0.5), seconds)


# ------------------------------------------------------------------ sound effects
def sfx(kind: str, seed: int = 3) -> np.ndarray:
    rng = np.random.default_rng(seed)

    def noise(sec, lo=None, hi=None):
        return _filter(rng.standard_normal(int(sec * SR)), lo=lo, hi=hi)

    if kind == "footsteps-grass":
        out = np.zeros((int(2.6 * SR), 2))
        for k in range(4):
            m = int(0.22 * SR)
            tt = _t(m)
            step = noise(0.22, 300, 3500) * np.exp(-tt * 22) * 0.5 + np.sin(2 * np.pi * 80 * tt) * np.exp(-tt * 30) * 0.4
            _add(out, step, k * 0.55 + rng.uniform(0, 0.05), pan=0.4 + 0.2 * (k % 2))
        return _normalise(out)
    if kind == "water-scoop":
        n = int(1.4 * SR)
        tt = _t(n)
        y = noise(1.4, 400, 3000) * np.exp(-((tt - 0.25) / 0.18) ** 2) * 0.6
        out = np.stack([y, y], 1)
        for _ in range(9):
            at, m = rng.uniform(0.25, 1.1), int(0.07 * SR)
            u = _t(m)
            _add(out, np.sin(2 * np.pi * (rng.uniform(700, 1500) + 2500 * u) * u) * np.exp(-u * 50) * 0.25, at, rng.uniform(0.3, 0.7))
        return _normalise(_reverb(out, 0.6, 0.15, seed))
    if kind == "water-splash":
        n = int(1.6 * SR)
        tt = _t(n)
        y = noise(1.6, 250, 5000) * (np.exp(-tt * 5) * np.clip(tt / 0.01, 0, 1))
        return _normalise(_reverb(np.stack([y, y * 0.9], 1), 0.8, 0.2, seed))
    if kind == "body-fall":
        n = int(1.5 * SR)
        tt = _t(n)
        y = np.sin(2 * np.pi * 52 * tt * (1 + 0.3 * np.exp(-tt * 20))) * np.exp(-tt * 7)
        y += noise(1.5, 60, 700) * np.exp(-tt * 14) * 0.8
        y += noise(1.5, 800, 5000) * np.exp(-((tt - 0.12) / 0.08) ** 2) * 0.15      # grass rustle
        return _normalise(np.stack([y, y], 1))
    if kind == "bow-twang":
        y = plucked(98.0, 1.2, decay=0.993, bright=0.9, seed=seed)
        y[: int(0.6 * SR)] += plucked(196.5, 0.6, decay=0.99, bright=1.0, seed=seed + 1) * 0.3
        return _normalise(_reverb(np.stack([y, y], 1), 0.7, 0.18, seed))
    if kind == "arrows":
        from studio.production.music import whoosh
        out = np.zeros((int(2.0 * SR), 2))
        for k in range(3):
            w = whoosh(0.45, seed=seed + k)
            _add(out, _filter(w, lo=900, hi=9000) * 0.8, 0.05 + k * 0.33)
        return _normalise(out)
    if kind == "thunder":
        n = int(5.0 * SR)
        tt = _t(n)
        y = noise(5.0, 25, 350) * np.exp(-tt * 0.9) * (0.6 + 0.4 * np.abs(np.sin(2 * np.pi * 1.3 * tt)))
        y += noise(5.0, 500, 4000) * np.exp(-tt * 9) * 0.3
        return _normalise(_reverb(np.stack([y, y * 0.95], 1), 2.5, 0.3, seed))
    if kind == "divine-shimmer":
        n = int(4.0 * SR)
        tt = _t(n)
        out = np.zeros((n, 2))
        for i, f in enumerate((1318.5, 1760.0, 1975.5, 2637.0, 3520.0)):
            y = np.sin(2 * np.pi * f * tt) * (0.5 + 0.5 * np.sin(2 * np.pi * (3 + i) * tt)) * _env(n, 0.8, 2.0) / (1 + i)
            _add(out, y * 0.3, 0.0, pan=0.2 + 0.15 * i)
        return _normalise(_reverb(out, 3.0, 0.45, seed))
    if kind == "voice-echo-boom":
        n = int(3.5 * SR)
        tt = _t(n)
        y = np.sin(2 * np.pi * 41 * tt) * np.exp(-tt * 1.6) + noise(3.5, 30, 200) * np.exp(-tt * 3) * 0.5
        return _normalise(_reverb(np.stack([y, y], 1), 3.0, 0.5, seed))
    if kind == "whoosh":
        from studio.production.music import whoosh
        return _normalise(whoosh(0.9, seed=seed))
    if kind == "riser":
        n = int(3.0 * SR)
        tt = _t(n)
        p = tt / 3.0
        y = noise(3.0, 400, 6000) * p ** 2 * 0.5 + np.sin(2 * np.pi * (200 * tt + 300 * tt ** 2)) * p ** 2 * 0.3
        return _normalise(np.stack([y, y], 1) * _env(n, 0.01, 0.08)[:, None])
    if kind == "soft-impact":
        n = int(2.5 * SR)
        tt = _t(n)
        y = np.sin(2 * np.pi * 45 * tt) * np.exp(-tt * 2.5) + noise(2.5, 40, 300) * np.exp(-tt * 10) * 0.6
        return _normalise(_reverb(np.stack([y, y], 1), 2.0, 0.35, seed))
    raise ValueError(f"unknown sfx {kind!r}")


# id, kind, folder, generator args, tags/moods, description
PLACEHOLDERS: list[dict] = [
    {"id": "ph_violin_peaceful", "kind": "music", "style": "violin", "moods": ["peaceful", "devotional"], "gen": ("music", "violin", "peaceful")},
    {"id": "ph_violin_sad", "kind": "music", "style": "violin", "moods": ["sad", "grief"], "gen": ("music", "violin", "sad")},
    {"id": "ph_flute_peaceful", "kind": "music", "style": "flute", "moods": ["peaceful", "pastoral"], "gen": ("music", "flute", "peaceful")},
    {"id": "ph_veena_mystical", "kind": "music", "style": "veena", "moods": ["mystical", "devotional"], "gen": ("music", "veena", "mystical")},
    {"id": "ph_veena_peaceful", "kind": "music", "style": "veena", "moods": ["peaceful"], "gen": ("music", "veena", "peaceful")},
    {"id": "ph_orchestral_tense", "kind": "music", "style": "orchestral", "moods": ["tense", "mystical"], "gen": ("music", "orchestral", "tense")},
    {"id": "ph_orchestral_heroic", "kind": "music", "style": "orchestral", "moods": ["heroic", "epic"], "gen": ("music", "orchestral", "heroic")},
    {"id": "ph_orchestral_sad", "kind": "music", "style": "orchestral", "moods": ["sad", "grief"], "gen": ("music", "orchestral", "sad")},
    {"id": "ph_ambient_peaceful", "kind": "music", "style": "ambient", "moods": ["peaceful", "calm"], "gen": ("music", "ambient", "peaceful")},
    {"id": "ph_amb_forest", "kind": "ambience", "tags": ["forest", "birds", "day"], "gen": ("ambience", "forest")},
    {"id": "ph_amb_lake", "kind": "ambience", "tags": ["lake", "water", "shore"], "gen": ("ambience", "lake")},
    {"id": "ph_amb_wind", "kind": "ambience", "tags": ["wind", "storm", "gust"], "gen": ("ambience", "wind")},
    {"id": "ph_amb_mystic", "kind": "ambience", "tags": ["mystic", "drone", "supernatural"], "gen": ("ambience", "mystic")},
    {"id": "ph_sfx_footsteps_grass", "kind": "action", "tags": ["footsteps", "walk", "grass"], "gen": ("sfx", "footsteps-grass")},
    {"id": "ph_sfx_water_scoop", "kind": "action", "tags": ["water", "drink", "scoop"], "gen": ("sfx", "water-scoop")},
    {"id": "ph_sfx_water_splash", "kind": "action", "tags": ["water", "splash"], "gen": ("sfx", "water-splash")},
    {"id": "ph_sfx_body_fall", "kind": "action", "tags": ["fall", "thud", "collapse"], "gen": ("sfx", "body-fall")},
    {"id": "ph_sfx_bow_twang", "kind": "action", "tags": ["bow", "twang", "release"], "gen": ("sfx", "bow-twang")},
    {"id": "ph_sfx_arrows", "kind": "action", "tags": ["arrows", "whoosh", "volley"], "gen": ("sfx", "arrows")},
    {"id": "ph_sfx_thunder", "kind": "action", "tags": ["thunder", "storm", "sky"], "gen": ("sfx", "thunder")},
    {"id": "ph_sfx_divine_shimmer", "kind": "action", "tags": ["divine", "shimmer", "magic", "reveal"], "gen": ("sfx", "divine-shimmer")},
    {"id": "ph_sfx_voice_echo_boom", "kind": "action", "tags": ["voice", "echo", "boom", "supernatural"], "gen": ("sfx", "voice-echo-boom")},
    {"id": "ph_tr_whoosh", "kind": "transition", "tags": ["whoosh", "swish"], "gen": ("sfx", "whoosh")},
    {"id": "ph_tr_riser", "kind": "transition", "tags": ["riser", "build"], "gen": ("sfx", "riser")},
    {"id": "ph_tr_soft_impact", "kind": "transition", "tags": ["impact", "boom", "hit"], "gen": ("sfx", "soft-impact")},
]


def render_placeholder(spec: dict, music_s: float = 48.0, ambience_s: float = 30.0) -> np.ndarray:
    g = spec["gen"]
    seed = 1 + PLACEHOLDERS.index(spec)
    if g[0] == "music":
        return music(g[1], g[2], music_s, seed=seed)
    if g[0] == "ambience":
        return ambience(g[1], ambience_s, seed=seed)
    return sfx(g[1], seed=seed)
