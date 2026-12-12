"""Sound design from a narration cue sheet: one continuous music bed, ambience, synced SFX.

The recorded narration is the primary track and is never edited: it is only decoded
(and resampled to 48 kHz for the mix); the voice stem's samples are the decoded source.

  * Music: one continuous bed. Consecutive cues with the same music setting form one
    segment; when the mood/style changes, the two beds overlap with an equal-power
    crossfade centred in the pause between the two cues. A track that comes back later
    continues from where its own timeline is (no restart). Loops use a crossfaded seam.
  * Ducking: the music (and lightly the ambience) follows the voice envelope: level
    `music_db` in pauses, `music_db - duck_db` while the narrator speaks (fast attack
    with a small look-ahead, slow release).
  * Ambience: per cue, crossfaded where it changes.
  * SFX: placed at the cue sheet time (word anchor + offset). Policy `pause` moves the
    effect into the nearest measured pause within `sfx_max_shift_s` of the action; if
    there is none, or the policy is `exact`, the effect stays on the action and any part
    that overlaps speech is capped `sfx_under_speech_db` under the speech level.
  * Master: loudness to -14 LUFS, true peak <= -1 dBTP (FFmpeg ebur128 + alimiter).

All levels are dB relative to the narrator's speech RMS level.

  python -m studio sound <cuesheet.json> [--out DIR] [--t0 S --t1 S] [--voice FILE]
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np

from studio.production import cuesheet as cues

SR = 48000
FRAME = 0.01                       # envelope frame (s)


# --------------------------------------------------------------------- audio io
def voice_range(path: str | Path, t0: float | None, t1: float | None) -> np.ndarray:
    """The narration (mono, 48 kHz) between t0 and t1: full decode, then sample slicing (exact, repeatable)."""
    full = decode(path, channels=1)
    a = int((t0 or 0) * SR)
    b = len(full) if t1 is None else min(len(full), int(t1 * SR))
    return full[a:b]


def decode(path: str | Path, channels: int = 2, t0: float | None = None, t1: float | None = None) -> np.ndarray:
    """Decode any audio file to float32 at 48 kHz (FFmpeg). The source file is only read."""
    cmd = ["ffmpeg", "-v", "error", "-nostdin"]
    if t0 is not None:
        cmd += ["-ss", f"{t0:.4f}"]
    if t1 is not None:
        cmd += ["-t", f"{(t1 - (t0 or 0)):.4f}"]
    cmd += ["-i", str(path), "-f", "f32le", "-acodec", "pcm_f32le", "-ac", str(channels), "-ar", str(SR), "-"]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode:
        raise RuntimeError(f"decode {path}: {r.stderr.decode(errors='replace')[-300:]}")
    x = np.frombuffer(r.stdout, dtype=np.float32).copy()
    return x.reshape(-1, channels) if channels > 1 else x


def write_wav(path: Path, x: np.ndarray, subtype: str = "FLOAT") -> None:
    import soundfile as sf
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, x, SR, subtype=subtype)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def db(x: float) -> float:
    return 20 * np.log10(max(x, 1e-9))


def gain(d: float) -> float:
    return 10 ** (d / 20)


# --------------------------------------------------------------- voice analysis
def envelope(voice: np.ndarray) -> np.ndarray:
    """RMS per 10 ms frame (dBFS)."""
    m = voice if voice.ndim == 1 else voice.mean(axis=1)
    n = int(FRAME * SR)
    k = len(m) // n
    fr = m[: k * n].reshape(k, n)
    return 20 * np.log10(np.sqrt((fr ** 2).mean(axis=1)) + 1e-9)


def speech_mask(env: np.ndarray, hang: float = 0.12, min_burst: float = 0.05) -> tuple[np.ndarray, float]:
    """Frames where the narrator speaks; threshold adapts to the recording's noise floor."""
    lo, hi = np.percentile(env, 10), np.percentile(env, 95)
    thr = max(lo + 10.0, hi - 32.0)
    m = env > thr
    m = _close(m, int(hang / FRAME))               # bridge gaps inside words
    m = ~_close(~m, int(min_burst / FRAME))        # drop clicks
    return m, float(thr)


def _close(m: np.ndarray, n: int) -> np.ndarray:
    """Fill False runs shorter than n frames that lie between True frames."""
    m = m.copy()
    idx = np.flatnonzero(np.diff(np.concatenate([[1], m.astype(int), [1]])))
    for a, b in zip(idx[::2], idx[1::2]):           # False runs [a, b)
        if b - a < n and a > 0 and b < len(m):
            m[a:b] = True
    return m


def runs(mask: np.ndarray, value: bool = True) -> list[tuple[float, float]]:
    m = mask if value else ~mask
    d = np.diff(np.concatenate([[0], m.astype(int), [0]]))
    return [(a * FRAME, b * FRAME) for a, b in zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1))]


def speech_level(voice: np.ndarray, mask: np.ndarray) -> float:
    m = voice if voice.ndim == 1 else voice.mean(axis=1)
    n = int(FRAME * SR)
    fr = m[: len(mask) * n].reshape(len(mask), n)
    sel = fr[mask] if mask.any() else fr
    return db(float(np.sqrt((sel ** 2).mean())))


def duck_curve(mask: np.ndarray, n_samples: int, attack: float = 0.08, release: float = 0.5,
               lookahead: float = 0.06) -> np.ndarray:
    """0..1 per sample (1 = speech): look-ahead, fast attack, slow release."""
    la = int(lookahead / FRAME)
    m = np.concatenate([mask[la:], np.zeros(la, bool)]).astype(float) if la else mask.astype(float)
    a, r = np.exp(-FRAME / attack), np.exp(-FRAME / release)
    y = np.empty_like(m)
    s = 0.0
    for i, v in enumerate(m):                       # one-pole follower (frames, cheap)
        c = a if v > s else r
        s = c * s + (1 - c) * v
        y[i] = s
    t = np.arange(n_samples) / SR
    return np.interp(t, (np.arange(len(y)) + 0.5) * FRAME, y)


# ------------------------------------------------------------------- beds
def _norm_rms(x: np.ndarray) -> np.ndarray:
    return x / (np.sqrt((x ** 2).mean()) + 1e-9)


def _norm_sfx(x: np.ndarray) -> np.ndarray:
    """SFX reference = loudest 100 ms RMS."""
    m = x.mean(axis=1)
    n = int(0.1 * SR)
    if len(m) < n:
        return _norm_rms(x)
    c = np.cumsum(np.concatenate([[0], m ** 2]))
    peak = np.sqrt(((c[n:] - c[:-n]) / n).max())
    return x / (peak + 1e-9)


def looped(src: np.ndarray, n: int, seam: float = 2.0) -> np.ndarray:
    """Repeat `src` to n samples with an equal-power crossfade at each seam."""
    if len(src) >= n:
        return src[:n].copy()
    k = min(int(seam * SR), len(src) // 4)
    body = len(src) - k
    out = np.zeros((n + len(src), src.shape[1]), np.float32)
    w = np.linspace(0, np.pi / 2, k)[:, None]
    pos = 0
    first = True
    while pos < n:
        seg = src.copy()
        if not first:
            seg[:k] *= np.sin(w)
        seg[-k:] *= np.cos(w)
        out[pos:pos + len(seg)] += seg
        pos += body
        first = False
    return out[:n]


def segments(values: list, cues_: list[dict], total: float, key) -> list[dict]:
    """Merge consecutive cues with equal key(value) into segments; boundaries in the pauses."""
    segs: list[dict] = []
    for i, (v, c) in enumerate(zip(values, cues_)):
        if segs and key(segs[-1]["value"]) == key(v):
            segs[-1]["cues"].append(c["id"])
            segs[-1]["last"] = i
            continue
        if segs:
            prev = cues_[segs[-1]["last"]]
            b = (prev["t1"] + c["t0"]) / 2 if c["t0"] >= prev["t1"] else c["t0"]
            segs[-1]["t1"] = b
            start = b
        else:
            start = 0.0
        segs.append({"value": v, "t0": start, "t1": total, "cues": [c["id"]], "last": i})
    for s in segs:
        s.pop("last")
    return segs


def _xfade_env(n: int, t0: float, t1: float, xf0: float, xf1: float, total: float) -> np.ndarray:
    """Equal-power gain envelope for a segment [t0, t1] with crossfades centred on its edges."""
    t = np.arange(n) / SR
    g = np.ones(n)
    if t0 > 0:
        a = np.clip((t - (t0 - xf0 / 2)) / max(xf0, 1e-3), 0, 1)
        g *= np.sin(a * np.pi / 2)
    if t1 < total:
        b = np.clip((t - (t1 - xf1 / 2)) / max(xf1, 1e-3), 0, 1)
        g *= np.cos(b * np.pi / 2)
    return g


def music_bed(cs: dict, n: int, offset: float, speech: np.ndarray, level: float, st: dict,
              in_range: list[int]) -> tuple[np.ndarray, list[dict]]:
    from studio import assets
    allc = cs["cues"]
    music = cues.music_for(cs)
    cl = [dict(allc[i], t0=allc[i]["t0"] - offset, t1=allc[i]["t1"] - offset) for i in in_range]
    vals = [music[i] for i in in_range]
    total = n / SR
    key = lambda m: (m.get("style"), m.get("mood"), m.get("asset"), m.get("db"))
    segs = segments(vals, cl, total, key)
    bed = np.zeros((n, 2), np.float32)
    duck = st["duck_db"]
    timeline, cache = [], {}
    for k, s in enumerate(segs):
        m = s["value"]
        xf0 = segs[k - 1]["value"].get("crossfade_s", st["crossfade_s"]) if k else 0
        xf1 = segs[k + 1]["value"].get("crossfade_s", st["crossfade_s"]) if k + 1 < len(segs) else 0
        rec = {"t0": round(s["t0"], 3), "t1": round(s["t1"], 3), "cues": s["cues"], "style": m.get("style"),
               "mood": m.get("mood"), "db": m.get("db", st["music_db"]), "crossfade_in_s": xf0}
        if m.get("style") == "none":
            rec["asset"] = None
            timeline.append(rec)
            continue
        e = assets.resolve(m.get("asset") or "auto", "music", None if m.get("asset") else m.get("style"),
                           None if m.get("asset") else m.get("mood"))
        if e["id"] not in cache:          # each track has its own continuous timeline from 0
            cache[e["id"]] = looped(_norm_rms(decode(e["path"])), n + SR)
        env = _xfade_env(n, s["t0"], s["t1"], xf0, xf1, total)
        a = max(0, int((s["t0"] - xf0 / 2) * SR))
        b = min(n, int((s["t1"] + xf1 / 2) * SR) + 1)
        lvl = rec["db"]
        g = gain(level + lvl) * 10 ** (-(duck * speech[a:b]) / 20)
        bed[a:b] += cache[e["id"]][a:b] * (env[a:b] * g)[:, None]
        rec.update(asset=e["id"], placeholder=bool(e.get("placeholder")), licence=e["licence"])
        timeline.append(rec)
    # fade the whole bed in/out at the ends of the piece
    fi, fo = int(min(1.5, total / 4) * SR), int(min(3.0, total / 4) * SR)
    bed[:fi] *= np.linspace(0, 1, fi)[:, None]
    bed[n - fo:] *= np.linspace(1, 0, fo)[:, None]
    return bed, timeline


def ambience_bed(cs: dict, n: int, offset: float, speech: np.ndarray, level: float, st: dict,
                 in_range: list[int]) -> tuple[np.ndarray, list[dict]]:
    from studio import assets
    allc = cs["cues"]
    amb = cues.ambience_for(cs)
    cl = [dict(allc[i], t0=allc[i]["t0"] - offset, t1=allc[i]["t1"] - offset) for i in in_range]
    vals = [amb[i] for i in in_range]
    total = n / SR
    segs = segments(vals, cl, total, lambda a: json.dumps(a, sort_keys=True))
    bed = np.zeros((n, 2), np.float32)
    xf = min(1.5, st["crossfade_s"])
    timeline, cache = [], {}
    for k, s in enumerate(segs):
        env = _xfade_env(n, s["t0"], s["t1"], xf if k else 0, xf if k + 1 < len(segs) else 0, total)
        a = max(0, int((s["t0"] - xf / 2) * SR))
        b = min(n, int((s["t1"] + xf / 2) * SR) + 1)
        for item in s["value"]:
            e = assets.resolve(item["asset"], "ambience")
            if e["id"] not in cache:
                cache[e["id"]] = looped(_norm_rms(decode(e["path"])), n + SR)
            g = gain(level + item.get("db", st["ambience_db"])) * 10 ** (-(st["ambience_duck_db"] * speech[a:b]) / 20)
            bed[a:b] += cache[e["id"]][a:b] * (env[a:b] * g)[:, None]
            timeline.append({"t0": round(s["t0"], 3), "t1": round(s["t1"], 3), "cues": s["cues"], "asset": e["id"],
                             "db": item.get("db", st["ambience_db"]), "placeholder": bool(e.get("placeholder"))})
    fi = int(min(1.0, total / 4) * SR)
    bed[:fi] *= np.linspace(0, 1, fi)[:, None]
    bed[n - fi:] *= np.linspace(1, 0, fi)[:, None]
    return bed, timeline


def _active_span(x: np.ndarray, rel_db: float = -24.0) -> tuple[float, float]:
    """Start/end (s) of the part of a one-shot that is within rel_db of its loudest 10 ms."""
    env = envelope(x)
    on = np.flatnonzero(env > env.max() + rel_db)
    return (on[0] * FRAME, (on[-1] + 1) * FRAME) if len(on) else (0.0, len(x) / SR)


def place_sfx(ev: dict, clip: np.ndarray, pauses: list[tuple[float, float]], mask: np.ndarray,
              st: dict, total: float) -> dict:
    """Decide time and level of one SFX (times relative to the rendered range)."""
    t = ev["t"]
    a0, a1 = _active_span(clip)
    max_shift = st["sfx_max_shift_s"]
    placed, reason = t, "on the action"
    if ev["policy"] == "pause":
        best = None
        for p0, p1 in pauses:
            # earliest onset inside this pause such that the loud part starts in it
            lo, hi = p0 - a0, p1 - a0 - 0.05
            if hi < lo:
                continue
            cand = min(max(t, lo), hi)
            if abs(cand - t) <= max_shift and (best is None or abs(cand - t) < abs(best - t)):
                best = cand
        if best is not None:
            placed = best
            reason = "in pause" if abs(best - t) < 0.005 else f"moved {best - t:+.2f} s into a pause"
        else:
            reason = f"no pause within {max_shift} s: kept on the action, capped under speech"
    placed = float(np.clip(placed, 0, max(total - 0.05, 0)))
    i0, i1 = int((placed + a0) / FRAME), int((placed + a1) / FRAME)
    seg = mask[max(i0, 0):max(min(i1, len(mask)), 0)]
    overlap = float(seg.mean()) if len(seg) else 0.0
    lvl = ev["db"]
    if overlap > 0:
        lvl = min(lvl, st["sfx_under_speech_db"])
    return {**ev, "t_placed": round(placed, 3), "shift_s": round(placed - t, 3), "reason": reason,
            "overlap_speech": round(overlap, 2), "db_applied": lvl, "duration_s": round(len(clip) / SR, 3)}


def frame_pow(x: np.ndarray) -> np.ndarray:
    """Mean power per 10 ms frame (mono mixdown)."""
    m = x.mean(axis=1) if x.ndim == 2 else x
    n = int(FRAME * SR)
    k = len(m) // n
    return (m[: k * n].reshape(k, n) ** 2).mean(axis=1)


def voiced_mask(env: np.ndarray, mask: np.ndarray, below_db: float = 15.0) -> np.ndarray:
    """Speech frames within `below_db` of the median speech level (syllable gaps excluded)."""
    return mask & (env > np.median(env[mask]) - below_db) if mask.any() else mask


def windows(a: np.ndarray, b: np.ndarray, mask: np.ndarray, per: int, min_frames: int = 10) -> list[tuple[float, float]]:
    """(window start s, 10*log10(sum a / sum b)) over the masked frames of each window."""
    out = []
    for i in range(0, len(mask) - per // 2, per):
        sel = mask[i:i + per]
        if sel.sum() >= min_frames:
            out.append((i * FRAME, float(10 * np.log10((a[i:i + per][sel].sum() + 1e-12) / (b[i:i + per][sel].sum() + 1e-12)))))
    return out


def sfx_margin(vp: np.ndarray, voiced: np.ndarray, clip_pow: np.ndarray, f0: int) -> float | None:
    """Worst 300 ms margin (dB) of the voice over an SFX placed at frame f0; None = no voiced overlap."""
    f1 = min(len(voiced), f0 + len(clip_pow))
    if f1 <= f0:
        return None
    cp = clip_pow[: f1 - f0]
    loud = cp > cp.max() * 1e-3
    w = windows(vp[f0:f1], cp, voiced[f0:f1] & loud, 30, min_frames=8)
    return min(x[1] for x in w) if w else None


# --------------------------------------------------------------------- master
def loudness(path: Path) -> dict:
    from studio.production.qc import loudness as ebu
    return ebu(str(path))


def master(mix_path: Path, out: Path, lufs: float = -14.0, tp: float = -1.0) -> dict:
    """Gain to the target loudness, then a true-peak-safe limiter. Two passes if needed."""
    m = loudness(mix_path)
    g = lufs - (m["lufs"] if m["lufs"] is not None else lufs)
    limit = 10 ** ((tp - 0.6) / 20)
    for _ in range(3):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mix_path), "-af",
                        f"volume={g:.2f}dB,alimiter=limit={limit:.4f}:attack=3:release=60:level=disabled:asc=1",
                        "-ar", str(SR), "-c:a", "pcm_s24le", str(out)], check=True)
        r = loudness(out)
        if r["lufs"] is None:
            break
        ok_l = abs(r["lufs"] - lufs) <= 0.5
        ok_p = r["true_peak"] is None or r["true_peak"] <= tp
        if ok_l and ok_p:
            break
        g += lufs - r["lufs"]
        if not ok_p:
            limit *= 10 ** (-(r["true_peak"] - tp + 0.2) / 20)
    return {"input": m, "output": r, "gain_db": round(g, 2), "limit": round(limit, 4)}


# ------------------------------------------------------------------------ run
def run(cs_path: Path, out_dir: Path, t0: float | None = None, t1: float | None = None,
        voice_file: Path | None = None, do_master: bool = True) -> dict:
    from studio import assets
    cs_path = Path(cs_path)
    cs = cues.load(cs_path)
    issues = [i for i in cues.validate(cs) if i["level"] == "fail"]
    if issues:
        raise SystemExit("[sound] cue sheet has errors:\n" + "\n".join(f"  {i['cue']}: {i['message']}" for i in issues))
    st = cues.settings(cs)
    vf = Path(voice_file or cs["narration"]["file"])
    if not vf.is_absolute():
        vf = (cs_path.parent / vf).resolve()
    src_sha = sha256(vf)
    if cs["narration"].get("sha256") and cs["narration"]["sha256"] != src_sha:
        raise SystemExit(f"[sound] narration {vf.name} does not match the cue sheet SHA-256 (changed file?)")
    full = decode(vf, channels=1)
    dur = len(full) / SR
    t0 = 0.0 if t0 is None else max(0.0, t0)
    t1 = dur if t1 is None else min(dur, t1)
    voice = full[int(t0 * SR):int(t1 * SR)]
    del full
    n = len(voice)
    total = n / SR
    in_range = [i for i, c in enumerate(cs["cues"]) if c["t1"] > t0 and c["t0"] < t1]
    if not in_range:
        raise SystemExit("[sound] no cue in the requested range")

    env = envelope(voice)
    mask, thr = speech_mask(env)
    level = speech_level(voice, mask)
    speech = duck_curve(mask, n)
    voiced = voiced_mask(env, mask)
    vpow = frame_pow(voice)
    pauses = [(a, b) for a, b in runs(mask, False) if b - a >= st.get("min_pause_s", 0.2)]

    out_dir = Path(out_dir)
    stems = out_dir / "stems"
    music, mtl = music_bed(cs, n, t0, speech, level, st, in_range)
    amb, atl = ambience_bed(cs, n, t0, speech, level, st, in_range)

    sfx = np.zeros((n, 2), np.float32)
    placed = []
    for ev in cues.sfx_events(cs):
        if not (t0 - 1 <= ev["t_intended"] < t1):
            continue
        e = assets.resolve(ev["asset"], "action" if ev["asset"].startswith("tag:") else None)
        clip = _norm_sfx(decode(e["path"]))
        p = place_sfx({**ev, "t": ev["t_intended"] - t0}, clip, pauses, mask, st, total)
        # guarantee: where the effect overlaps voiced speech, the voice stays `sfx_margin_db` above it
        # (measured together with the effects already placed there, which it adds to)
        f0 = int(round(p["t_placed"] / FRAME))
        cpow = frame_pow(clip) * gain(level + p["db_applied"]) ** 2
        cpow = cpow[: max(0, len(vpow) - f0)]
        before = frame_pow(sfx[f0 * int(FRAME * SR):(f0 + len(cpow)) * int(FRAME * SR)])
        if len(before) == len(cpow) and before.any():
            # how much the new clip may add so that the sum stays under the margin
            mg_all = sfx_margin(vpow, voiced, cpow + before, f0)
        else:
            mg_all = sfx_margin(vpow, voiced, cpow, f0)
        mg = mg_all
        if mg is not None and mg < st["sfx_margin_db"]:
            alone = sfx_margin(vpow, voiced, cpow, f0)
            need = st["sfx_margin_db"] - mg
            if alone is not None and before.any() and alone > mg:
                need = max(need, st["sfx_margin_db"] + 3 - alone)     # leave room for the effects already there
            p["db_applied"] = round(p["db_applied"] - need, 1)
            p["reason"] += f"; lowered to keep the voice {st['sfx_margin_db']} dB above it"
        p["voice_margin_db"] = None if mg is None else round(max(mg, st["sfx_margin_db"]), 1)
        i = int(p["t_placed"] * SR)
        seg = clip[: n - i] * gain(level + p["db_applied"])
        sfx[i:i + len(seg)] += seg
        p.update(asset_id=e["id"], placeholder=bool(e.get("placeholder")), licence=e["licence"])
        p.pop("t")
        placed.append(p)

    v2 = np.stack([voice, voice], axis=1)
    mix = v2 + music + amb + sfx
    write_wav(stems / "voice.wav", v2)
    write_wav(stems / "music.wav", music)
    write_wav(stems / "ambience.wav", amb)
    write_wav(stems / "sfx.wav", sfx)
    write_wav(out_dir / "mix.wav", mix)
    mres = master(out_dir / "mix.wav", out_dir / "master.wav") if do_master else None

    used = sorted({x.get("asset") for x in mtl + atl if x.get("asset")} | {p["asset_id"] for p in placed})
    tl = {
        "created": dt.datetime.now().isoformat(timespec="seconds"),
        "cuesheet": str(cs_path), "title": cs["title"],
        "narration": {"file": str(vf), "sha256": src_sha, "untouched": True,
                      "note": "decoded and resampled to 48 kHz for the mix; no edit, stretch or pitch change"},
        "range": {"t0": round(t0, 3), "t1": round(t1, 3), "duration_s": round(total, 3)},
        "speech": {"level_dbfs": round(level, 2), "threshold_dbfs": round(thr, 2),
                   "speech_s": round(float(mask.sum()) * FRAME, 2),
                   "pauses": [[round(a, 2), round(b, 2)] for a, b in pauses]},
        "settings": st, "cues": [cs["cues"][i]["id"] for i in in_range],
        "music": mtl, "ambience": atl, "sfx": placed,
        "assets_used": used, "placeholders_used": sorted({x for x in used if assets.load_index()["assets"].get(x, {}).get("placeholder")}),
        "credits": assets.credits(used),
        "stems": {k: str(stems / f"{k}.wav") for k in ("voice", "music", "ambience", "sfx")},
        "mix": str(out_dir / "mix.wav"), "master": str(out_dir / "master.wav") if do_master else None,
        "mastering": mres,
    }
    (out_dir / "timeline.json").write_text(json.dumps(tl, indent=2, ensure_ascii=False), encoding="utf-8")
    (out_dir / "timeline.md").write_text(timeline_md(tl, t0), encoding="utf-8")
    return tl


def timeline_md(tl: dict, t0: float = 0.0) -> str:
    def T(x):
        return f"{x:6.2f}" + (f" ({x + t0:.2f})" if t0 else "")
    L = [f"# Sound-design timeline — {tl['title']}", "",
         f"Range {tl['range']['t0']:.2f}–{tl['range']['t1']:.2f} s of the narration ({tl['range']['duration_s']:.2f} s). "
         f"Times are relative to the range start" + (" (narration time in brackets)." if t0 else "."),
         f"Narration `{Path(tl['narration']['file']).name}` untouched (SHA-256 {tl['narration']['sha256'][:12]}…); "
         f"speech level {tl['speech']['level_dbfs']} dBFS, {tl['speech']['speech_s']} s of speech, "
         f"{len(tl['speech']['pauses'])} pauses ≥ {tl['settings'].get('min_pause_s', 0.2)} s.", "",
         "## Music (one continuous bed)", "", "| from | to | cues | style / mood | asset | level | crossfade in |", "|---|---|---|---|---|---|---|"]
    for m in tl["music"]:
        L.append(f"| {T(m['t0'])} | {T(m['t1'])} | {', '.join(m['cues'])} | {m['style']} / {m.get('mood')} | "
                 f"{m.get('asset') or '—'}{' (placeholder)' if m.get('placeholder') else ''} | {m['db']} dB, ducked under speech | "
                 f"{m['crossfade_in_s']} s |")
    L += ["", "## Ambience", "", "| from | to | cues | asset | level |", "|---|---|---|---|---|"]
    for a in tl["ambience"]:
        L.append(f"| {T(a['t0'])} | {T(a['t1'])} | {', '.join(a['cues'])} | {a['asset']}{' (placeholder)' if a.get('placeholder') else ''} | {a['db']} dB |")
    L += ["", "## Sound effects", "",
          "| id | action | anchor | intended | placed | shift | over speech | level | asset |", "|---|---|---|---|---|---|---|---|---|"]
    for s in tl["sfx"]:
        L.append(f"| {s['id']} | {s['action']} | {s['anchor']} | {T(s['t_intended'] - t0)} | {T(s['t_placed'])} | "
                 f"{s['shift_s']:+.2f} s — {s['reason']} | {int(s['overlap_speech'] * 100)} % | {s['db_applied']} dB | "
                 f"{s['asset_id']}{' (placeholder)' if s.get('placeholder') else ''} |")
    if tl.get("mastering"):
        o = tl["mastering"]["output"]
        L += ["", f"Master: {o['lufs']} LUFS, true peak {o['true_peak']} dBTP (gain {tl['mastering']['gain_db']} dB + limiter)."]
    if tl["placeholders_used"]:
        L += ["", f"**Placeholders used** (generated locally, replace before the final mix): {', '.join(tl['placeholders_used'])}"]
    if tl["credits"]:
        L += ["", "Credits required:", *[f"- {c}" for c in tl["credits"]]]
    return "\n".join(L) + "\n"


def main(argv: list[str]) -> None:
    import argparse
    ap = argparse.ArgumentParser(prog="python -m studio sound", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cuesheet", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--t0", type=float)
    ap.add_argument("--t1", type=float)
    ap.add_argument("--voice", type=Path)
    ap.add_argument("--no-master", action="store_true")
    ap.add_argument("--qc", action="store_true", help="run audio QC on the result")
    a = ap.parse_args(argv)
    out = a.out or a.cuesheet.parent / f"{a.cuesheet.stem}_sound"
    tl = run(a.cuesheet, out, a.t0, a.t1, a.voice, not a.no_master)
    print(f"[sound] {len(tl['music'])} music segment(s), {len(tl['ambience'])} ambience, {len(tl['sfx'])} SFX -> {out}")
    if a.qc:
        from studio.production import audioqc
        r = audioqc.run(out)
        print(f"[audioqc] {r['verdict']} -> {out / 'audio_qc.md'}")
