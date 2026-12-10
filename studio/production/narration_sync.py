"""Narration-first timing for animation: the project's existing narration is the master timeline.

1. `project_narration()` finds the narration already attached to a project (accepted per-line takes in
   `audio/`, else the full voiceover in `fullvoice/` with its per-line cut points). It only asks for a new
   file when none exists or the file is unreadable/silent (`NarrationMissing`).
2. `speech_segments()` finds the spoken phrases (energy + pauses) and `align()` maps the script's phrases
   (split at . , — ? ! …) onto them, so every action, label and subtitle is anchored to real speech.
3. `insert_pauses()` may lengthen chosen pauses (digital silence inserted in the middle of an existing
   pause) so silent actions such as eating/drinking happen while nobody speaks. The voice samples are
   copied unchanged: no resampling, pitch or tempo change.
4. `clean_mouth()` closes the mouth in pauses (Rhubarb sometimes holds a shape through them);
   `subtitle_cues()` makes exact-text subtitles timed to the aligned phrases.
Read-only towards the project: nothing in the project folder is changed.
"""
from __future__ import annotations

import json
import re
import subprocess
import wave
from pathlib import Path

import numpy as np

from studio.production import subtitles

PUNCT = ".,!?…—–-।:;\"'()"
_SPLIT = re.compile(r"(?<=[.,!?…—।;])\s+")


class NarrationMissing(SystemExit):
    pass


# ---------- finding and reading the project's narration ----------
def _probe_rate(path: Path) -> int:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=sample_rate",
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    try:
        return int(out.stdout.strip().splitlines()[0])
    except (ValueError, IndexError):
        raise NarrationMissing(f"[narration] cannot read {path.name} — corrupted or not audio")


def read_pcm(path: Path, start: float | None = None, end: float | None = None, sr: int | None = None):
    """Mono int16 samples at the file's own rate (no resampling). Cuts by decoding (atrim), not by seeking:
    some WAV headers carry a wrong byte rate, which makes seeking land in the wrong place."""
    rate = sr or _probe_rate(path)
    af = [f"atrim={start or 0}:{end}" if end is not None else f"atrim={start or 0}", "asetpts=PTS-STARTPTS"]
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-af", ",".join(af), "-ac", "1", "-ar", str(rate),
                          "-f", "s16le", "-"], capture_output=True)
    if raw.returncode:
        raise NarrationMissing(f"[narration] cannot decode {path.name}: {raw.stderr.decode()[-200:]}")
    return np.frombuffer(raw.stdout, np.int16).copy(), rate


def write_wav(path: Path, x: np.ndarray, sr: int) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(np.asarray(x, np.int16).tobytes())
    return path


def _usable(x: np.ndarray, sr: int) -> bool:
    if x.size < sr * 0.5:
        return False
    rms = np.sqrt(np.mean(x.astype(float) ** 2)) / 32768
    return 20 * np.log10(rms + 1e-12) > -50


def project_narration(pdir: Path, ids: list[str]) -> dict:
    """The narration attached to the project for these line ids: {kind, file(s), pieces {id: (start, end)}}."""
    pdir = Path(pdir)
    takes = {i: pdir / "audio" / f"{i}.wav" for i in ids}
    if all(p.is_file() for p in takes.values()):
        return {"kind": "takes", "files": {i: str(p) for i, p in takes.items()}}
    src, rep = pdir / "fullvoice" / "source.wav", pdir / "fullvoice" / "report.json"
    if src.is_file() and rep.is_file():
        scenes = {s["id"]: s for s in json.loads(rep.read_text(encoding="utf-8")).get("scenes", [])}
        if all(i in scenes and scenes[i].get("end") for i in ids):
            pieces = {i: (float(scenes[i]["start"]), float(scenes[i]["end"])) for i in ids}
            x, sr = read_pcm(src, pieces[ids[0]][0], pieces[ids[-1]][1])
            if not _usable(x, sr):
                raise NarrationMissing(f"[narration] {src} is silent or too short for {ids} — please replace it")
            return {"kind": "fullvoice", "file": str(src), "pieces": pieces}
    raise NarrationMissing(f"[narration] no narration for {ids} in {pdir} — record or upload it once (UI or "
                           "`studio voice <storyboard> full`)")


def load_lines(narr: dict, ids: list[str]):
    """One contiguous array for the lines (in order) + its rate + the line boundaries inside it (s)."""
    if narr["kind"] == "fullvoice":
        a, b = narr["pieces"][ids[0]][0], narr["pieces"][ids[-1]][1]
        x, sr = read_pcm(Path(narr["file"]), a, b)
        return x, sr, [narr["pieces"][i][0] - a for i in ids]
    parts, sr, bounds, t = [], None, [], 0.0
    for i in ids:
        y, r = read_pcm(Path(narr["files"][i]), sr=sr)
        sr = sr or r; bounds.append(t); t += y.size / sr; parts.append(y)
    return np.concatenate(parts), sr, bounds


# ---------- phrases and speech ----------
def phrases(text: str) -> list[str]:
    return [p.strip() for p in _SPLIT.split(text.strip()) if p.strip(" " + PUNCT)]


def letters(s: str) -> int:
    return sum(1 for c in s if not c.isspace() and c not in PUNCT)


def speech_segments(x: np.ndarray, sr: int, thr_db: float = -35.0, min_gap: float = 0.2,
                    min_seg: float = 0.08) -> list[tuple[float, float]]:
    """Spoken stretches (s): 25 ms RMS frames above thr_db (relative to full scale), short gaps merged."""
    hop, win = int(sr * .01), int(sr * .025)
    f = x.astype(float) / 32768
    n = max(0, (f.size - win) // hop)
    if n == 0:
        return []
    idx = np.arange(win)[None, :] + hop * np.arange(n)[:, None]
    db = 20 * np.log10(np.sqrt(np.mean(f[idx] ** 2, axis=1)) + 1e-9)
    on = db > thr_db
    segs, st = [], None
    for i, v in enumerate(on):
        if v and st is None:
            st = i
        if not v and st is not None:
            segs.append([st * .01, i * .01 + win / sr]); st = None
    if st is not None:
        segs.append([st * .01, n * .01 + win / sr])
    merged = []
    for a, b in segs:
        if merged and a - merged[-1][1] < min_gap:
            merged[-1][1] = b
        else:
            merged.append([a, b])
    return [(round(a, 3), round(b, 3)) for a, b in merged if b - a >= min_seg]


def align(phr: list[str], segs: list[tuple[float, float]]) -> list[dict]:
    """Map phrases onto speech segments. Equal counts -> 1:1. More segments -> contiguous groups chosen by
    dynamic programming so each group's share of speech time matches its phrase's share of letters.
    Fewer segments -> phrases spread by letters over the speech span."""
    P, N = len(phr), len(segs)
    if not P or not N:
        return []
    w = np.array([max(letters(p), 1) for p in phr], float); w /= w.sum()
    if N == P:
        groups = [(i, i) for i in range(P)]
    elif N > P:
        dur = np.array([b - a for a, b in segs]); tot = dur.sum()
        INF = 1e18
        cost = np.full((P + 1, N + 1), INF); back = np.zeros((P + 1, N + 1), int); cost[0, 0] = 0
        for i in range(1, P + 1):
            for j in range(i, N - (P - i) + 1):
                for k in range(i - 1, j):
                    c = cost[i - 1, k] + (dur[k:j].sum() / tot - w[i - 1]) ** 2
                    if c < cost[i, j]:
                        cost[i, j], back[i, j] = c, k
        groups, j = [], N
        for i in range(P, 0, -1):
            k = back[i, j]; groups.append((k, j - 1)); j = k
        groups.reverse()
    else:
        a0, b0 = segs[0][0], segs[-1][1]; acc = 0.0; out = []
        for p, wi in zip(phr, w):
            out.append({"text": p, "start": round(a0 + (b0 - a0) * acc, 3), "end": round(a0 + (b0 - a0) * (acc + wi), 3)})
            acc += wi
        return out
    return [{"text": p, "start": segs[g0][0], "end": segs[g1][1]} for p, (g0, g1) in zip(phr, groups)]


def word_time(al: list[dict], i: int, word: str, where: float = 0.0) -> float:
    """Time of `word` inside phrase i (letter position; where=0 start, 1 end of the word)."""
    ph = al[i]; txt = ph["text"]
    k = txt.find(word)
    if k < 0:
        raise KeyError(f"'{word}' not in phrase {i}: {txt}")
    tot = max(letters(txt), 1)
    pos = letters(txt[:k]) + where * letters(word)
    return round(ph["start"] + (ph["end"] - ph["start"]) * pos / tot, 3)


def shift(al: list[dict], dt: float) -> list[dict]:
    return [{**p, "start": round(p["start"] + dt, 3), "end": round(p["end"] + dt, 3)} for p in al]


def insert_pauses(x: np.ndarray, sr: int, al: list[dict], gaps: dict[int, float]):
    """Lengthen the pause after phrase i to gaps[i] seconds (never shortens). Silence goes into the middle of
    the existing pause; voice samples are untouched. Returns (new samples, new alignment, [(t_old, added_s)])."""
    cuts = []
    for i, want in sorted(gaps.items()):
        if i + 1 >= len(al):
            continue
        a, b = al[i]["end"], al[i + 1]["start"]
        add = max(0.0, want - (b - a))
        if add > 0:
            cuts.append(((a + b) / 2, add))
    out, last = [], 0
    for t, add in cuts:
        k = int(round(t * sr)); out += [x[last:k], np.zeros(int(round(add * sr)), np.int16)]; last = k
    out.append(x[last:])
    al2 = []
    for p in al:                     # shift by the silence inserted before each phrase (original times)
        dt = sum(add for t, add in cuts if t < p["start"])
        al2.append({**p, "start": round(p["start"] + dt, 3), "end": round(p["end"] + dt, 3)})
    return np.concatenate(out), al2, cuts


# ---------- mouth and subtitles ----------
def clean_mouth(cues: list[list], al: list[dict], min_gap: float = 0.12, tail: float = 0.06) -> list[list]:
    """Close the mouth (X) outside the aligned speech, keep Rhubarb's shapes inside it."""
    segs = [(p["start"], p["end"]) for p in al]

    def shape_at(t):
        s = "X"
        for ct, cs in cues:
            if ct <= t:
                s = cs
            else:
                break
        return s

    def inside(t):
        return any(a - 0.02 <= t < b + tail for a, b in segs)

    out = [[c[0], c[1]] for c in cues if inside(c[0])]
    for a, b in segs:
        out.append([round(a, 3), shape_at(a) if shape_at(a) != "X" else "B"])
        out.append([round(b + tail, 3), "X"])
    out.sort(key=lambda c: c[0])
    res = [[0.0, "X"]]
    for t, s in out:
        if inside(t) or s == "X":
            if res and abs(res[-1][0] - t) < 1e-3:
                res[-1] = [t, s]
            elif res[-1][1] != s:
                res.append([t, s])
    return res


def subtitle_cues(al: list[dict], emphasis: list[str], tail: float = 0.2, lead: float = 0.05) -> list[dict]:
    """Exact script text, one or more chunks per phrase, timed inside that phrase's speech."""
    cues = []
    for i, ph in enumerate(al):
        nxt = al[i + 1]["start"] if i + 1 < len(al) else ph["end"] + 1.5
        cs = subtitles.chunks(ph["text"])
        ws = [max(letters(c), 1) for c in cs]; tot = sum(ws); acc = 0
        for j, c in enumerate(cs):
            st = ph["start"] + (ph["end"] - ph["start"]) * acc / tot
            acc += ws[j]
            en = ph["start"] + (ph["end"] - ph["start"]) * acc / tot
            if j == 0:
                st -= lead
            if j == len(cs) - 1:
                en = min(en + tail, nxt - 0.04)
            cues.append({"start": round(max(st, 0), 3), "end": round(en, 3), "text": c,
                         "burn": subtitles.highlight(c, emphasis)})
    return cues
