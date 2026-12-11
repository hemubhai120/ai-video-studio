#!/usr/bin/env python3
"""Ep2: compare the Whisper chunk transcription of the user's recording with the APPROVED script.

  python3 poc/ep2/align_report.py [--chunks recordings/full-1/chunks_medium.json] [--out plans/alignment]

Whisper is only a guide here: it is NOT the script and its Telugu is often phonetic Devanagari or wrong.
Each pause-delimited chunk (silences >= 0.35 s at -40 dB) is transliterated to Telugu script (Devanagari ->
Telugu Unicode block), then matched monotonically (chunk order = script order) to the 26 approved lines
with a fuzzy partial ratio. Every chunk below the confidence threshold is listed with its timestamps for
MANUAL REVIEW instead of being guessed. Writes <out>.json and <out>.md; never touches the audio.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from rapidfuzz import fuzz

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from studio import config  # noqa: E402

SLUG = "ep2-yaksha-prashna"
GOOD, WEAK = 62.0, 45.0          # partial-ratio thresholds: >= GOOD matched, WEAK..GOOD uncertain, < WEAK unmatched


def to_telugu(s: str) -> str:
    out = []
    for ch in s:
        o = ord(ch)
        if 0x0900 <= o <= 0x097F:
            o += 0x0300
            ch = chr(o) if chr(o).isprintable() else ch
        out.append(ch)
    return "".join(out)


def norm(s: str) -> str:
    s = to_telugu(s)
    s = s.replace("఼", "")                              # nukta has no Telugu use
    return re.sub(r"[^ఀ-౿]", "", s)                # Telugu letters only


def script_lines(md: Path) -> list[str]:
    return [m.group(2).strip() for m in (re.match(r"^(\d+)\.\s+(.*)$", l) for l in md.read_text(encoding="utf-8").splitlines()) if m]


def align(chunks: list[dict], lines: list[str]) -> list[dict]:
    """Monotonic assignment: chunk i -> line j (non-decreasing), maximising the total score (DP)."""
    nl = [norm(l) for l in lines]
    S = [[fuzz.partial_ratio(norm(c["text"]), x) if norm(c["text"]) else 0.0 for x in nl] for c in chunks]
    n, m = len(chunks), len(lines)
    NEG = -1e9
    dp = [[NEG] * m for _ in range(n)]
    bk = [[0] * m for _ in range(n)]
    for j in range(m):
        dp[0][j] = S[0][j] - 4 * j                       # small penalty for skipping lines at the start
    for i in range(1, n):
        best, arg = NEG, 0
        for j in range(m):
            if dp[i - 1][j] > best:
                best, arg = dp[i - 1][j], j
            stay = dp[i - 1][j]
            # either stay on the same line or advance from the best earlier line (skips cost a little)
            adv = max((dp[i - 1][k] - 4 * (j - k - 1), k) for k in range(j)) if j else (NEG, 0)
            if stay >= adv[0]:
                dp[i][j], bk[i][j] = stay + S[i][j], j
            else:
                dp[i][j], bk[i][j] = adv[0] + S[i][j], adv[1]
    j = max(range(m), key=lambda k: dp[n - 1][k])
    path = [0] * n
    for i in range(n - 1, -1, -1):
        path[i] = j
        j = bk[i][j]
    res = []
    for i, c in enumerate(chunks):
        sc = S[i][path[i]]
        res.append({**c, "telugu": to_telugu(c["text"]), "line": path[i] + 1, "score": round(sc, 1),
                    "status": "match" if sc >= GOOD else ("uncertain" if sc >= WEAK else "unmatched")})
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    pd = config.data_root() / "projects" / SLUG
    ap.add_argument("--chunks", default=str(pd / "recordings/full-1/chunks_medium.json"))
    ap.add_argument("--script", default=str(pd / "script.md"))
    ap.add_argument("--out", default=str(pd / "plans/alignment"))
    a = ap.parse_args()
    chunks = [c for c in json.loads(Path(a.chunks).read_text(encoding="utf-8"))]
    lines = script_lines(Path(a.script))
    res = align(chunks, lines)
    per = []
    for k, txt in enumerate(lines, 1):
        cs = [r for r in res if r["line"] == k]
        per.append({"line": k, "text": txt, "start": cs[0]["a"] if cs else None, "end": cs[-1]["b"] if cs else None,
                    "chunks": len(cs), "best": max((r["score"] for r in cs), default=0.0),
                    "status": "missing?" if not cs else ("ok" if max(r["score"] for r in cs) >= GOOD else "review")})
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix(".json").write_text(json.dumps({"chunks": res, "lines": per}, ensure_ascii=False, indent=1), encoding="utf-8")
    md = ["# Ep2 script-to-audio alignment (Whisper medium = guide only, NOT the script)", "",
          f"thresholds: match >= {GOOD}, uncertain {WEAK}-{GOOD}, unmatched < {WEAK} (rapidfuzz partial ratio after Devanagari->Telugu)", "",
          "## Per approved line", "", "| # | start | end | chunks | best | status | approved text |", "|---|---|---|---|---|---|---|"]
    for p in per:
        f = lambda v: "—" if v is None else f"{v:.2f}"  # noqa: E731
        md.append(f"| {p['line']} | {f(p['start'])} | {f(p['end'])} | {p['chunks']} | {p['best']:.0f} | {p['status']} | {p['text'][:60]} |")
    md += ["", "## Every chunk (timestamps for manual review)", "", "| start | end | line | score | status | Whisper heard (Telugu script) |", "|---|---|---|---|---|---|"]
    for r in res:
        md.append(f"| {r['a']:.2f} | {r['b']:.2f} | {r['line']} | {r['score']:.0f} | {r['status']} | {r['telugu']} |")
    out.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(out.with_suffix(".md"))


if __name__ == "__main__":
    main()
