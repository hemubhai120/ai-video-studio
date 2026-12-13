#!/usr/bin/env python3
"""Ep3: per-line times of the user's recording -> <data>/projects/ep3-savitri/timing.json.

Method (the AI voice is hard for Whisper, so it is only a GUIDE):
1. Whisper medium transcribed pause-delimited chunks (prompted with the expected lines); reading those
   transcripts (recordings/full-1/chunks_medium_prompted.json) gave ANCHORS: chunk edges that are also line
   edges (listed below, line index -> time).
2. Between two anchors the lines are placed at real pauses (>= 0.15 s at -40 dB), choosing per boundary the
   pause closest to the character-proportional estimate (dynamic programming, order kept).
The audio itself is never changed.
"""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from studio import config
from studio.production import fullvoice as fv

PD = config.project_dir("ep3-savitri")
SRC = PD / "recordings/full-1/source_fixed.wav"
lines = [l.strip() for l in (ROOT / "output/HKstories-ep3-savitri-voiceover.txt").read_text().splitlines() if l.strip()]
# anchor: boundary BEFORE line n (1-based) at time t (chunk edges confirmed from the transcript)
ANCHORS = {2: 7.2, 3: 13.4, 4: 20.8, 6: 32.5, 8: 40.4, 10: 51.8, 13: 67.2, 16: 84.6, 18: 95.1, 20: 105.0,
           23: 121.9, 24: 128.9, 27: 142.4, 29: 152.5, 30: 158.9, 33: 170.1, 35: 177.7, 38: 191.0, 40: 198.8,
           44: 217.2, 45: 224.2, 47: 233.8, 52: 262.6, 53: 270.6, 54: 276.8, 55: 284.2}
# boundaries with NO pause in the audio (speech runs on): set from the transcript, not snapped
MANUAL = {14: 74.1}   # 'నేను ఒక్కసారి ఎంచుకున్నాను' runs on from L13 (no pause 72.05-76.11)
tot = fv.duration(SRC)
sil = [s for s in fv.silences(SRC, db=-40, min_s=0.15) if 0.1 < s[0] < tot - 0.1]


def snap(t):
    return min(((a + b) / 2 for a, b in sil), key=lambda m: abs(m - t))


chars = [max(len(fv._norm(l)), 1) for l in lines]
bound = {1: 0.0, len(lines) + 1: tot}
for n, t in ANCHORS.items():
    bound[n] = round(snap(t), 3)
keys = sorted(bound)
for k0, k1 in zip(keys, keys[1:]):
    inner = list(range(k0 + 1, k1))            # boundaries before lines k0+1 .. k1-1
    if not inner:
        continue
    t0, t1 = bound[k0], bound[k1]
    span = sum(chars[k0 - 1:k1 - 1]); est, acc = [], 0
    for n in inner:
        acc += chars[n - 2]; est.append(t0 + (t1 - t0) * acc / span)
    cand = [((a + b) / 2, b - a) for a, b in sil if t0 + 0.4 < (a + b) / 2 < t1 - 0.4]
    m, J = len(cand), len(inner)
    sc = lambda j, i: 2.5 * min(cand[i][1], 1.0) - ((cand[i][0] - est[j]) / 1.2) ** 2
    NEG = float("-inf"); dp = [[NEG] * m for _ in range(J)]; bk = [[-1] * m for _ in range(J)]
    for i in range(m):
        dp[0][i] = sc(0, i)
    for j in range(1, J):
        best, arg = NEG, -1
        for i in range(m):
            if i and dp[j - 1][i - 1] > best:
                best, arg = dp[j - 1][i - 1], i - 1
            if best > NEG:
                dp[j][i] = best + sc(j, i); bk[j][i] = arg
    i = max(range(m), key=lambda k: dp[J - 1][k]); idx = []
    for j in range(J - 1, -1, -1):
        idx.append(i); i = bk[j][i]
    for n, i, e in zip(inner, reversed(idx), est):
        bound[n] = round(cand[i][0], 3)
bound.update(MANUAL)
res = []
for n, l in enumerate(lines, 1):
    a, b = bound[n], bound[n + 1]
    res.append({"id": f"L{n:02d}", "start": a, "end": b, "text": l, "anchor_start": n in ANCHORS or n == 1,
                "chars_per_s": round(chars[n - 1] / (b - a), 1)})
(PD / "timing.json").write_text(json.dumps({"source": SRC.name, "duration": tot, "method": __doc__, "lines": res},
                                           ensure_ascii=False, indent=1))
if __name__ == "__main__":
    for r in res:
        flag = "" if 7 <= r["chars_per_s"] <= 16 else "  <-- check"
        print(f"{r['id']} {r['start']:7.2f}-{r['end']:7.2f} {'A' if r['anchor_start'] else ' '} {r['chars_per_s']:5.1f}c/s {r['text'][:36]}{flag}")
