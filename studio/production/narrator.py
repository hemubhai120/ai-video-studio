"""Narrator recordings for HKstories episodes: import, checks, timing, subtitles, reusable narrator profile.

The narrator's recording is the master. Nothing here changes the voice: no pitch, speed, EQ, noise
reduction or level change inside the speech. The only processing is
  * decoding + resampling to 48 kHz mono 16-bit (stereo is averaged),
  * trimming silence at the very start and end of each file, keeping PAD seconds of the room tone.
Every step is recorded in the manifest with the SHA-256 of the original and of the result.

Approval is never automatic: `approve` must be run by the person who listened (it refuses without
--i-listened) and a narrator profile records the narrator's own consent statement. The studio cannot
recognise voices; the consistency check only compares simple acoustic statistics between lines and
against the narrator profile, and reports differences as warnings.

  python3 -m studio.production.narrator inspect FILE.wav
  python3 -m studio.production.narrator import SRC_DIR DST_DIR --lines L12,L13 [--narrator ID]
  python3 -m studio.production.narrator profile-new ID --name "..." --own-voice-statement "..."
  python3 -m studio.production.narrator approve DST_DIR --narrator ID --i-listened
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

SR = 48000
PAD = 0.15                     # room tone kept before/after the speech (s)
AUDIO_EXT = (".wav", ".flac", ".m4a", ".mp3", ".ogg", ".aac")
LOSSLESS = (".wav", ".flac")


# ---------------------------------------------------------------- reading + inspection
def decode(path: Path, sr: int = SR) -> np.ndarray:
    """Any audio file -> float32 mono at `sr` (ffmpeg; resampling only)."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                       capture_output=True, check=False)
    if r.returncode != 0:
        raise ValueError(f"cannot decode {Path(path).name}: {r.stderr.decode(errors='replace').strip()[-200:]}")
    return np.frombuffer(r.stdout, np.float32).copy()


def probe(path: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                        "stream=sample_rate,channels,codec_name,bits_per_sample", "-of", "json", str(path)],
                       capture_output=True, text=True)
    s = (json.loads(r.stdout or "{}").get("streams") or [{}])[0]
    return {"sample_rate": int(s.get("sample_rate", 0) or 0), "channels": int(s.get("channels", 0) or 0),
            "codec": s.get("codec_name"), "bits": int(s.get("bits_per_sample", 0) or 0)}


def _frames_db(x: np.ndarray, sr: int, win: float = .03, hop: float = .01) -> np.ndarray:
    w, h = int(sr * win), int(sr * hop)
    n = max(0, (x.size - w) // h)
    if n == 0:
        return np.array([-120.0])
    idx = np.arange(w)[None, :] + h * np.arange(n)[:, None]
    return 20 * np.log10(np.sqrt(np.mean(x[idx] ** 2, axis=1)) + 1e-9)


def speech_bounds(x: np.ndarray, sr: int, rel_db: float = -35.0) -> tuple[float, float]:
    """First/last time the level is within rel_db of the loud parts (s)."""
    db = _frames_db(x, sr)
    ref = np.percentile(db, 95)
    on = np.where(db > max(ref + rel_db, -60))[0]
    if on.size == 0:
        return 0.0, x.size / sr
    return on[0] * .01, min(x.size / sr, on[-1] * .01 + .03)


def f0_median(x: np.ndarray, sr: int, fmin: float = 60, fmax: float = 320) -> float | None:
    """Median pitch of voiced frames (autocorrelation). A statistic for consistency only."""
    w, h = int(sr * .04), int(sr * .01)
    lo, hi = int(sr / fmax), int(sr / fmin)
    db = _frames_db(x, sr, .04, .01)
    thr = np.percentile(db, 95) - 20
    out = []
    for i, d in enumerate(db):
        if d < thr:
            continue
        f = x[i * h:i * h + w]
        if f.size < w:
            break
        f = f - f.mean()
        ac = np.correlate(f, f, "full")[w - 1:]
        if ac[0] <= 0:
            continue
        ac = ac / ac[0]
        k = lo + int(np.argmax(ac[lo:hi]))
        if ac[k] > .5:
            out.append(sr / k)
    return round(float(np.median(out)), 1) if len(out) >= 10 else None


def centroid(x: np.ndarray, sr: int) -> float:
    s = np.abs(np.fft.rfft(x[: sr * 30] * np.hanning(min(x.size, sr * 30))))
    f = np.fft.rfftfreq(min(x.size, sr * 30), 1 / sr)
    return round(float((s * f).sum() / (s.sum() + 1e-9)), 1)


def inspect(path: Path) -> dict:
    """Format + level checks. errors block the import; warnings are shown to the user."""
    path = Path(path)
    info = {"file": path.name, **probe(path)}
    errors, warnings = [], []
    if path.suffix.lower() not in AUDIO_EXT:
        errors.append(f"not an audio file ({path.suffix})")
        return {**info, "errors": errors, "warnings": warnings}
    if path.suffix.lower() not in LOSSLESS:
        warnings.append("compressed format: WAV (or FLAC) is preferred for narration")
    x = decode(path)
    dur = x.size / SR
    peak = float(np.max(np.abs(x))) if x.size else 0.0
    clip = float(np.mean(np.abs(x) > .999)) if x.size else 0.0
    db = _frames_db(x, SR)
    noise = float(np.percentile(db, 10))
    loud = float(np.percentile(db, 95))
    s0, s1 = speech_bounds(x, SR)
    info.update({"duration_s": round(dur, 3), "peak_dbfs": round(20 * np.log10(peak + 1e-9), 1),
                 "clipped_ratio": round(clip, 5), "noise_floor_db": round(noise, 1),
                 "speech_level_db": round(loud, 1), "snr_db": round(loud - noise, 1),
                 "speech_start_s": round(s0, 2), "speech_end_s": round(s1, 2),
                 "f0_median_hz": f0_median(x, SR), "centroid_hz": centroid(x, SR) if x.size else None})
    if dur < .5:
        errors.append("shorter than 0.5 s")
    if peak < .003 or info["snr_db"] < 10:
        errors.append("no speech detected (silent or only background noise)")
    else:
        gaps = _long_pauses(db, loud)
        if gaps:
            warnings.append("long pause(s) inside the line at " + ", ".join(f"{a:.1f}-{b:.1f} s" for a, b in gaps)
                            + ": kept as recorded; re-record if not intended")
    info["long_pauses_s"] = [[round(a, 2), round(b, 2)] for a, b in (_long_pauses(db, loud) if peak >= .003 else [])]
    if clip > .001:
        errors.append(f"clipping on {clip:.2%} of the samples: record again a little further from the microphone")
    elif peak > .99:
        warnings.append("peaks touch 0 dBFS: check for distortion")
    if peak < .05:
        warnings.append("very quiet recording (peak below -26 dBFS)")
    if info["snr_db"] < 25:
        warnings.append(f"noisy: speech only {info['snr_db']} dB above the background")
    if info["sample_rate"] and info["sample_rate"] < 44100:
        warnings.append(f"sample rate {info['sample_rate']} Hz (44.1/48 kHz preferred)")
    if info["channels"] > 1:
        warnings.append("stereo file: the two channels are averaged to mono")
    if s0 < .05:
        warnings.append("speech starts at the very beginning: the first syllable may be cut")
    if dur - s1 < .05:
        warnings.append("speech runs to the very end: the last syllable may be cut")
    return {**info, "errors": errors, "warnings": warnings}


def _long_pauses(db: np.ndarray, loud: float, rel: float = -35.0, longer: float = 2.0) -> list[tuple[float, float]]:
    """Silent stretches longer than `longer` s between speech (10 ms frames)."""
    on = np.where(db > max(loud + rel, -60))[0]
    out = []
    for a, b in zip(on[:-1], on[1:]):
        if (b - a) * .01 > longer:
            out.append((a * .01, b * .01))
    return out


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def write_wav(path: Path, x: np.ndarray, sr: int = SR) -> None:
    import wave
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


# ---------------------------------------------------------------- import
def find_take(src: Path, lid: str) -> Path | None:
    c = [p for p in Path(src).glob(f"{lid}.*") if p.suffix.lower() in AUDIO_EXT and p.is_file()]
    c.sort(key=lambda p: (p.suffix.lower() not in LOSSLESS, p.name))
    return c[0] if c else None


def import_lines(src: Path, dst: Path, line_ids: list[str], narrator: str | None = None,
                 source: str = "human recording") -> dict:
    """Import <src>/<LINE>.wav for every line into <dst>/<LINE>.wav (48 kHz mono) + <dst>/narration.json.
    Raises SystemExit listing every missing/invalid file (nothing is written when one is invalid)."""
    src, dst = Path(src), Path(dst)
    probs, plan = [], []
    for lid in line_ids:
        p = find_take(src, lid)
        if p is None:
            probs.append(f"{lid}: missing ({lid}.wav)")
            continue
        ins = inspect(p)
        if ins["errors"]:
            probs.append(f"{lid}: " + "; ".join(ins["errors"]))
        plan.append((lid, p, ins))
    if probs:
        raise SystemExit("[narration] cannot import:\n  " + "\n  ".join(probs))
    dst.mkdir(parents=True, exist_ok=True)
    lines = {}
    for lid, p, ins in plan:
        x = decode(p)
        s0, s1 = speech_bounds(x, SR)
        a, b = max(0, int((s0 - PAD) * SR)), min(x.size, int((s1 + PAD) * SR))
        y = x[a:b]
        out = dst / f"{lid}.wav"
        write_wav(out, y)
        lines[lid] = {"source_file": p.name, "source_sha256": sha256(p), "file": out.name, "sha256": sha256(out),
                      "processing": ["decode", f"resample {ins['sample_rate']}->{SR} Hz" if ins["sample_rate"] != SR else "no resample",
                                     "mono" if ins["channels"] > 1 else "mono (unchanged)",
                                     f"trim edges to speech +/- {PAD} s (kept {a / SR:.2f}-{b / SR:.2f} s of {x.size / SR:.2f} s)"],
                      "duration_s": round(y.size / SR, 3), "inspection": ins}
    man = {"created": _dt.datetime.now().isoformat(timespec="seconds"), "source": source, "narrator": narrator,
           "lines": lines, "voice_unchanged": "no pitch/speed/EQ/denoise/level change inside the speech",
           "consistency": consistency(lines), "approved": False}
    if narrator:
        man["profile_check"] = compare_profile(narrator, lines)
    (dst / "narration.json").write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding="utf-8")
    return man


def _stats(lines: dict) -> dict:
    keys = ("f0_median_hz", "centroid_hz", "speech_level_db")
    return {k: [v["inspection"][k] for v in lines.values() if v["inspection"].get(k) is not None] for k in keys}


def consistency(lines: dict) -> list[str]:
    """Warnings when one line differs a lot from the others (different day, mic, distance or voice)."""
    st = _stats(lines)
    out = []
    for lid, v in lines.items():
        i = v["inspection"]
        if i.get("f0_median_hz") and len(st["f0_median_hz"]) >= 3:
            m = float(np.median(st["f0_median_hz"]))
            if abs(i["f0_median_hz"] / m - 1) > .15:
                out.append(f"{lid}: pitch {i['f0_median_hz']} Hz vs {m:.0f} Hz typical (emotion is fine; a different voice or setup is not)")
        if len(st["centroid_hz"]) >= 3:
            m = float(np.median(st["centroid_hz"]))
            if abs(i["centroid_hz"] / m - 1) > .25:
                out.append(f"{lid}: tone/brightness differs ({i['centroid_hz']:.0f} vs {m:.0f} Hz): microphone or distance changed?")
        if len(st["speech_level_db"]) >= 3:
            m = float(np.median(st["speech_level_db"]))
            if abs(i["speech_level_db"] - m) > 6:
                out.append(f"{lid}: level {i['speech_level_db']} dB vs {m:.1f} dB typical: distance changed?")
    return out


# ---------------------------------------------------------------- narrator profile (reuse across episodes)
def _library() -> Path:
    from studio import config
    return config.data_root() / "library" / "narrators"


def profile_path(narrator: str) -> Path:
    return _library() / narrator / "profile.json"


def profile_new(narrator: str, name: str, statement: str, voice: str = "human") -> Path:
    """A narrator profile. `statement` is the narrator's own words (consent / own voice); it is stored, not checked."""
    p = profile_path(narrator)
    if p.exists():
        raise SystemExit(f"[narration] profile {narrator} exists: {p}")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"id": narrator, "name": name, "voice": voice, "statement": statement,
                             "created": _dt.date.today().isoformat(), "reference": None, "episodes": []},
                            ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def compare_profile(narrator: str, lines: dict) -> dict:
    p = profile_path(narrator)
    if not p.exists():
        return {"status": "no profile", "warnings": [f"narrator profile '{narrator}' not found"]}
    prof = json.loads(p.read_text(encoding="utf-8"))
    ref = prof.get("reference")
    if not ref:
        return {"status": "first episode (no reference yet)", "warnings": []}
    st = {k: float(np.median(v)) for k, v in _stats(lines).items() if v}
    w = []
    if "f0_median_hz" in st and ref.get("f0_median_hz") and abs(st["f0_median_hz"] / ref["f0_median_hz"] - 1) > .12:
        w.append(f"pitch {st['f0_median_hz']:.0f} Hz vs narrator reference {ref['f0_median_hz']:.0f} Hz")
    if "centroid_hz" in st and ref.get("centroid_hz") and abs(st["centroid_hz"] / ref["centroid_hz"] - 1) > .2:
        w.append(f"tone {st['centroid_hz']:.0f} Hz vs reference {ref['centroid_hz']:.0f} Hz (microphone/room changed?)")
    return {"status": "compared", "episode": st, "reference": ref, "warnings": w}


def approve(dst: Path, narrator: str, listened: bool, by: str = "user") -> dict:
    """Mark an imported narration as approved after the user listened; adds it to the narrator profile."""
    if not listened:
        raise SystemExit("[narration] approval needs --i-listened (listen to every line first)")
    mf = Path(dst) / "narration.json"
    man = json.loads(mf.read_text(encoding="utf-8"))
    for lid, v in man["lines"].items():
        if sha256(Path(dst) / v["file"]) != v["sha256"]:
            raise SystemExit(f"[narration] {lid} changed after import: import again")
    p = profile_path(narrator)
    if not p.exists():
        raise SystemExit(f"[narration] create the narrator profile first (profile-new {narrator})")
    prof = json.loads(p.read_text(encoding="utf-8"))
    man.update(approved=True, approved_by=by, approved_at=_dt.datetime.now().isoformat(timespec="seconds"), narrator=narrator)
    mf.write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding="utf-8")
    st = {k: round(float(np.median(v)), 1) for k, v in _stats(man["lines"]).items() if v}
    prof["episodes"].append({"dir": str(dst), "approved_at": man["approved_at"], "stats": st})
    if not prof.get("reference"):
        prof["reference"] = st
    p.write_text(json.dumps(prof, ensure_ascii=False, indent=2), encoding="utf-8")
    return man


# ---------------------------------------------------------------- timing + subtitles
def place_lines(lines: dict[str, np.ndarray], texts: dict[str, str], lead: float = .4, gap: float = .7,
                gaps: dict[str, float] | None = None, sr: int = SR) -> dict:
    """Line start/end on the episode timeline + phrase alignment (narration_sync). The recordings are laid
    end to end with `gap` (or gaps[line]) seconds between them; nothing inside a recording moves."""
    from studio.production import narration_sync as NS
    out, t = {}, lead
    for lid, x in lines.items():
        pcm = (np.clip(x, -1, 1) * 32767).astype(np.int16) if x.dtype != np.int16 else x
        segs = NS.speech_segments(pcm, sr)
        al = NS.shift(NS.align(NS.phrases(texts[lid]), segs), t)
        d = x.size / sr
        out[lid] = {"text": texts[lid], "start": round(t, 3), "end": round(t + d, 3), "al": al}
        t += d + (gaps or {}).get(lid, gap)
    return out


def word_time(placed: dict, lid: str, word: str, where: float = 0.0) -> float:
    from studio.production import narration_sync as NS
    for i, ph in enumerate(placed[lid]["al"]):
        if word in ph["text"]:
            return float(NS.word_time(placed[lid]["al"], i, word, where))
    raise KeyError(f"'{word}' not in {lid}")


def _ts(t: float) -> str:
    ms = int(round(max(t, 0) * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def srt(placed: dict, tail: float = .25) -> str:
    """One cue per phrase, exact script text, timed by the recording."""
    cues = []
    for lid, L in placed.items():
        al = L["al"] or [{"text": L["text"], "start": L["start"], "end": L["end"]}]
        for k, ph in enumerate(al):
            nxt = al[k + 1]["start"] if k + 1 < len(al) else ph["end"] + tail
            cues.append((ph["start"], min(ph["end"] + tail, max(nxt - .02, ph["end"])), ph["text"]))
    return "\n".join(f"{i}\n{_ts(a)} --> {_ts(b)}\n{txt}\n" for i, (a, b, txt) in enumerate(cues, 1))


# ---------------------------------------------------------------- CLI
def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("inspect")
    a.add_argument("files", nargs="+", type=Path)
    a = sub.add_parser("import")
    a.add_argument("src", type=Path)
    a.add_argument("dst", type=Path)
    a.add_argument("--lines", required=True, help="comma separated line ids, e.g. L12,L13")
    a.add_argument("--narrator")
    a = sub.add_parser("profile-new")
    a.add_argument("id")
    a.add_argument("--name", required=True)
    a.add_argument("--own-voice-statement", required=True)
    a = sub.add_parser("approve")
    a.add_argument("dst", type=Path)
    a.add_argument("--narrator", required=True)
    a.add_argument("--i-listened", action="store_true")
    o = ap.parse_args(argv)
    if o.cmd == "inspect":
        for f in o.files:
            print(json.dumps(inspect(f), ensure_ascii=False, indent=1))
    elif o.cmd == "import":
        m = import_lines(o.src, o.dst, o.lines.split(","), o.narrator)
        print(json.dumps({k: m[k] for k in ("consistency", "approved")} | {"lines": list(m["lines"])}, ensure_ascii=False, indent=1))
    elif o.cmd == "profile-new":
        print(profile_new(o.id, o.name, o.own_voice_statement))
    elif o.cmd == "approve":
        approve(o.dst, o.narrator, o.i_listened)
        print("[narration] approved")


if __name__ == "__main__":
    main(sys.argv[1:])
