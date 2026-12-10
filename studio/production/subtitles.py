"""Sentence/phrase subtitles from the EXACT script text (no recognition errors),
timed to each scene's narration clip, with highlighted emphasis words.

Timing: a scene's speech starts at scene_start + narration_delay (the same rule
scripts/produce.py uses to place per-scene narration). Inside a clip, chunk
boundaries are spread by character count and snapped to detected pauses
(ffmpeg silencedetect), so cues change where the speaker actually pauses.

Outputs:
  <slug>.te.srt / .vtt     clean text — upload to YouTube as CC
  <slug>.te.burn.srt       same cues + ASS colour tags for emphasis — fed to
                           produce.py (subtitles.mode "srt"); Phase 1 turns it
                           into ASS and burns it with complex Telugu shaping
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

from studio.config import REPO

sys.path.insert(0, str(REPO / "scripts"))
import make_subtitles as ms  # noqa: E402  (Phase 1, reused unchanged)

HIGHLIGHT = r"{\c&H0AD6FF&}"   # HKstories gold #FFD60A (ASS colours are BGR)
RESET = r"{\c&HFFFFFF&}"   # back to the style colour (white); {\r} would also cancel the fade
BREAKS = "—;,.!?…:"
MAX_CHARS = 30


def chunks(text: str, max_chars: int = MAX_CHARS) -> list[str]:
    """Split narration into readable phrases at punctuation, then by words."""
    parts = [p.strip() for p in re.split(r"(?<=[—;,.!?…:])\s+", text) if p.strip()]
    out: list[str] = []
    for p in parts:
        words, cur = p.split(), ""
        for w in words:
            cand = f"{cur} {w}".strip()
            if len(cand) > max_chars and cur:
                out.append(cur)
                cur = w
            else:
                cur = cand
        if cur:
            out.append(cur)
    # merge very short chunks (e.g. "ఎలా?", "ఇంకా —") into a neighbour so no cue flashes by
    merged: list[str] = []
    carry = ""
    for c in out:
        c = f"{carry} {c}".strip() if carry else c
        carry = ""
        if len(c) < 8:
            if merged and len(merged[-1]) + len(c) + 1 <= max_chars + 8:
                merged[-1] = f"{merged[-1]} {c}"
            else:
                carry = c            # leading short chunk: join the next one
            continue
        merged.append(c)
    if carry:
        merged.append(carry)
    return merged


def pauses(wav: Path, noise_db: int = -35, min_len: float = 0.12) -> list[tuple[float, float]]:
    r = subprocess.run(["ffmpeg", "-i", str(wav), "-af", f"silencedetect=n={noise_db}dB:d={min_len}", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    return list(zip(starts, ends))


def highlight(text: str, emphasis: list[str]) -> str:
    for e in sorted(emphasis, key=len, reverse=True):
        if e and e in text:
            text = text.replace(e, f"{HIGHLIGHT}{e}{RESET}", 1)
    return text


def scene_cues(text: str, emphasis: list[str], speech_start: float, speech_len: float,
               wav: Path | None, scene_end: float) -> list[dict]:
    cs = chunks(text)
    weights = [max(len(c.replace(" ", "")), 1) for c in cs]
    total = sum(weights)
    gaps = pauses(wav) if wav else []
    mids = [(a + b) / 2 for a, b in gaps if 0.05 < a < speech_len - 0.05]
    bounds, acc = [0.0], 0.0
    for w in weights[:-1]:
        acc += w
        est = speech_len * acc / total
        near = [m for m in mids if abs(m - est) < 0.6 and m > bounds[-1] + 0.4]
        bounds.append(min(near, key=lambda m: abs(m - est)) if near else est)
    bounds.append(speech_len)
    cues = []
    for i, c in enumerate(cs):
        st = speech_start + bounds[i]
        en = speech_start + bounds[i + 1] + (0.25 if i == len(cs) - 1 else 0.0)
        cues.append({"start": round(st, 3), "end": round(min(en, scene_end - 0.05), 3),
                     "text": c, "burn": highlight(c, emphasis)})
    return cues


_MARK_STYLE = r"{\an8\fs34\b1\c&H3C3CFF&\bord3\pos(540,150)}"
PREVIEW_MARK = _MARK_STYLE + "TECHNICAL PREVIEW · placeholder voice · NOT FOR PUBLICATION"
UNCONFIRMED_MARK = _MARK_STYLE + "PREVIEW · voice not yet confirmed · NOT FOR PUBLICATION"


def preview_mark(has_test_audio: bool) -> str:
    """Watermark text that says truthfully why the video is only a preview."""
    return PREVIEW_MARK if has_test_audio else UNCONFIRMED_MARK


def write_all(cues: list[dict], base: Path, watermark: str | None = None, total: float | None = None) -> dict:
    """Clean SRT/VTT for upload; burn SRT (highlights + optional preview watermark)."""
    clean = [{"start": c["start"], "end": c["end"], "text": c["text"]} for c in cues]
    burn = [{"start": c["start"], "end": c["end"], "text": c["burn"]} for c in cues]
    if watermark:   # a separate, simultaneous cue for the whole video (top of frame)
        burn.insert(0, {"start": 0.0, "end": float(total or cues[-1]["end"]), "text": watermark})
    srt, vtt, bsrt = ms.ext(base, ".srt"), ms.ext(base, ".vtt"), ms.ext(base, ".burn.srt")
    ms.write_srt(clean, srt)
    ms.write_vtt(clean, vtt)
    ms.write_srt(burn, bsrt)
    return {"srt": str(srt), "vtt": str(vtt), "burn_srt": str(bsrt)}
