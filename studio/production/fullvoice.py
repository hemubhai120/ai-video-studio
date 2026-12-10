#!/usr/bin/env python3
"""ONE full voiceover for the whole script -> one take per scene.

Instead of recording each line separately you can speak (or generate with an AI voice
tool such as ElevenLabs) the WHOLE script in one file. This module

  1. transcribes the file with Whisper (word time stamps; model capped by the hardware
     profile, `small` on the laptop) in a separate, RAM-monitored process,
  2. aligns the transcript with the script letter by letter (difflib) to see which
     words of each scene were spoken (coverage) and where each scene starts and ends,
  3. moves every cut to the nearest pause (ffmpeg silencedetect) and writes one piece
     per scene to fullvoice/pending/<scene>.wav,
  4. after YOU accept (submit) the result: copies each piece to raw/<scene>.wav and
     cleans/registers it like any other take (studio.production.voice.clean_scene,
     provenance kind "full", source own/ai + tool, parent file SHA-256).

Coverage is an ESTIMATE: Whisper's Telugu is imperfect, so a correctly spoken word can
be transcribed differently. A scene is "ok" when most of its letters were recognised in
order, "check" when only part was, "missing" when (almost) nothing was. Always listen to
the pieces; you still verify each line yourself before the final confirmation.
Nothing is sent anywhere; the transcription runs on this computer.

Low memory: the word check needs the profile's free-RAM minimum (2.5 GB on the laptop).
If that is not free, "cut by pauses only" (method "pauses") needs almost no memory: it
places the cuts in the pauses that best match where each line should start (by its share
of the script's letters). It CANNOT tell whether a line is missing — every line is
"not checked" and you must listen to all pieces before submitting.

  python -m studio voice <storyboard.json> script                 # the whole script to copy
  python -m studio voice <storyboard.json> full <file> --source own|ai [--tool ElevenLabs] [--test]
  python -m studio voice <storyboard.json> full <file> ... --pauses-only   # low memory: no word check
  python -m studio voice <storyboard.json> full-again [--pauses-only]       # same file, check again
  python -m studio voice <storyboard.json> full-accept [--force]  # apply the pieces to the scenes
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

from studio import config

OK_COVERAGE = 0.60        # share of a scene's letters recognised in order -> "ok"
CHECK_COVERAGE = 0.25     # below this -> "missing"
MIN_SILENCE = 0.12        # seconds; pauses shorter than this are not used as cut points
SILENCE_DB = -35
SNAP_WINDOW = 1.2         # seconds either side of an estimated cut (when the boundary is uncertain)
FULL_DIR = "fullvoice"


# ----------------------------------------------------------------------------- script text
def full_script(sb: dict) -> str:
    """The whole narration, one paragraph per scene (blank line between scenes): paste it
    into an AI voice tool or read it aloud with a short pause between paragraphs."""
    return "\n\n".join(s["narration"].strip() for s in sb["scenes"]) + "\n"


def script_info(sb: dict) -> dict:
    text = full_script(sb)
    return {"text": text, "characters": len(text.strip()), "scenes": len(sb["scenes"]),
            "characters_no_spaces": len(re.sub(r"\s", "", text))}


def _norm_char(c: str) -> str:
    """Letters and combining marks only (Telugu vowel signs / virama are marks); Latin lower case.
    Indian scripts share one layout in Unicode (Devanagari U+0900, Bengali U+0980, ... Telugu U+0C00,
    Kannada U+0C80, Malayalam U+0D00: same offset = same sound). Whisper often writes Telugu speech
    in Devanagari or Kannada letters, so every such letter is folded onto the Telugu block."""
    if unicodedata.category(c)[0] not in ("L", "M", "N"):
        return ""
    o = ord(c)
    if 0x0900 <= o <= 0x0D7F:
        return chr(0x0C00 + (o & 0x7F))
    return c.lower()


def _norm(text: str) -> str:
    return "".join(_norm_char(c) for c in unicodedata.normalize("NFC", text))


# ----------------------------------------------------------------------------- transcription
def transcribe(media: Path, model_name: str = "small", language: str = "te", prompt: str | None = None) -> list[dict]:
    """Whisper words with times: [{"w", "start", "end"}]. Runs in THIS process (load ≈ 1 GB RAM
    for `small`); the studio calls it via `python -m studio.production.fullvoice transcribe`
    under runtime.run_monitored."""
    import warnings
    warnings.filterwarnings("ignore")
    sys.path.insert(0, str(config.REPO / "scripts"))
    from lib.studio import cap_whisper_model
    import whisper
    model_name = cap_whisper_model(model_name)
    print(f"[fullvoice] whisper '{model_name}' on {media.name} (language {language})", flush=True)
    model = whisper.load_model(model_name, device="cpu")
    r = model.transcribe(str(media), language=language, task="transcribe", fp16=False, word_timestamps=True,
                         initial_prompt=prompt, condition_on_previous_text=False, verbose=None)
    words = []
    for seg in r.get("segments", []):
        for w in seg.get("words", []) or []:
            if w.get("word", "").strip():
                words.append({"w": w["word"].strip(), "start": round(float(w["start"]), 3),
                              "end": round(float(w["end"]), 3)})
    return words


# ----------------------------------------------------------------------------- alignment
def align(sb: dict, words: list[dict]) -> dict:
    """Letter-level alignment of the transcript with the script.
    Returns per scene: coverage (0..1), missing words, and anchor times; plus the
    boundary positions used for cutting."""
    S, s_scene, s_word = [], [], []          # script letters, their scene index, (scene, word index)
    scene_words: list[list[str]] = []
    for si, s in enumerate(sb["scenes"]):
        ws = [w for w in re.split(r"\s+", s["narration"].strip()) if _norm(w)]
        scene_words.append(ws)
        for wi, w in enumerate(ws):
            for c in _norm(w):
                S.append(c)
                s_scene.append(si)
                s_word.append((si, wi))
    T, t_time = [], []                        # transcript letters and their (start, end) time
    for w in words:
        n = _norm(w["w"])
        dur = max(w["end"] - w["start"], 0.0)
        for k, c in enumerate(n):
            T.append(c)
            t_time.append((w["start"] + dur * k / len(n), w["start"] + dur * (k + 1) / len(n)))
    match: dict[int, int] = {}
    if S and T:
        sm = difflib.SequenceMatcher(None, "".join(S), "".join(T), autojunk=False)
        for a, b, size in sm.get_matching_blocks():
            for k in range(size):
                match[a + k] = b + k
    # per word / per scene coverage
    word_hits: dict[tuple, list[int]] = {}
    for i, key in enumerate(s_word):
        h = word_hits.setdefault(key, [0, 0])
        h[1] += 1
        if i in match:
            h[0] += 1
    scenes = []
    for si, s in enumerate(sb["scenes"]):
        idx = [i for i, x in enumerate(s_scene) if x == si]
        hit = [i for i in idx if i in match]
        cov = len(hit) / len(idx) if idx else 1.0
        missing = [w for wi, w in enumerate(scene_words[si]) if word_hits[(si, wi)][0] / word_hits[(si, wi)][1] < 0.5]
        status = "ok" if cov >= OK_COVERAGE else ("check" if cov >= CHECK_COVERAGE else "missing")
        scenes.append({"id": s["id"], "coverage": round(cov, 3), "status": status, "missing_words": missing,
                       "words": len(scene_words[si]),
                       "first": t_time[match[hit[0]]][0] if hit else None,
                       "last": t_time[match[hit[-1]]][1] if hit else None,
                       "start_pos": idx[0] if idx else None})
    return {"scenes": scenes, "match": match, "t_time": t_time, "n_script": len(S),
            "coverage": round(len(match) / len(S), 3) if S else 0.0}


def silences(media: Path, db: int = SILENCE_DB, min_s: float = MIN_SILENCE) -> list[tuple[float, float]]:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(media), "-af",
                        f"silencedetect=n={db}dB:d={min_s}", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    out, start = [], None
    for line in r.stderr.splitlines():
        m = re.search(r"silence_start: (-?[\d.]+)", line)
        if m:
            start = max(float(m.group(1)), 0.0)
        m = re.search(r"silence_end: ([\d.]+)", line)
        if m and start is not None:
            out.append((start, float(m.group(1))))
            start = None
    return out


def duration(media: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                        "default=nw=1:nk=1", str(media)], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        raise SystemExit(f"[fullvoice] cannot read {media.name} — is it an audio file?")


def _cut_near(lo: float, hi: float, sil: list[tuple[float, float]], before: float = 0.5,
              after: float = 1.2) -> tuple[float, bool]:
    """Best cut for a boundary expected in [lo, hi]. Whisper's word times are loose (a word often
    'starts' right where the previous one ended, the pause being inside it), so pauses up to
    `before` s earlier / `after` s later are considered too. Score: pause length minus 0.6 x its
    distance from [lo, hi]. Returns (middle of the best pause, True) or (middle of [lo, hi], False)."""
    best, score = None, None
    for a, b in sil:
        if b < lo - before or a > hi + after:
            continue
        dist = max(0.0, a - hi, lo - b)
        sc = (b - a) - 0.6 * dist
        if score is None or sc > score:
            best, score = (a, b), sc
    if best:
        a, b = max(best[0], lo - before), min(best[1], hi + after)
        return round((a + b) / 2, 3), True
    return round((lo + hi) / 2, 3), False


def cut_points(al: dict, total: float, sil: list[tuple[float, float]]) -> list[dict]:
    """Start/end time of every scene. A boundary lies between the last recognised letter
    before it and the first recognised letter after it; the cut goes into the longest pause
    there (estimated by letter position when the nearby words were not recognised)."""
    match, t_time = al["match"], al["t_time"]
    matched = sorted(match)
    scenes = al["scenes"]
    cuts = [0.0]
    snapped = [True]
    import bisect
    for sc in scenes[1:]:
        p = sc["start_pos"]
        k = bisect.bisect_left(matched, p)
        a = matched[k - 1] if k > 0 else None           # last recognised letter before the boundary
        b = matched[k] if k < len(matched) else None    # first recognised letter after it
        ta = t_time[match[a]][1] if a is not None else 0.0
        tb = t_time[match[b]][0] if b is not None else total
        if tb < ta:
            ta, tb = tb, ta
        if a is not None and b is not None and b - a <= 1:
            lo, hi = ta, tb                               # boundary words recognised on both sides
        else:
            pa = a if a is not None else -1
            pb = b if b is not None else al["n_script"]
            est = ta + (tb - ta) * (p - pa) / max(pb - pa, 1)
            lo, hi = max(ta, est - SNAP_WINDOW), min(tb, est + SNAP_WINDOW)
            lo, hi = min(lo, hi), max(lo, hi)
        t, ok = _cut_near(lo, hi, sil)
        t = min(max(t, cuts[-1] + 0.2), total - 0.2)
        cuts.append(t)
        snapped.append(ok)
    cuts.append(total)
    return [{"id": sc["id"], "start": cuts[i], "end": cuts[i + 1], "at_pause": snapped[i]}
            for i, sc in enumerate(scenes)]


def speech_map(total: float, sil: list[tuple[float, float]]):
    """Convert 'speech time' (the file without its pauses) to file time."""
    segs, t = [], 0.0                     # (file_start, file_end) of every stretch of speech
    for a, b in sorted(sil):
        if a > t:
            segs.append((t, a))
        t = max(t, b)
    if t < total:
        segs.append((t, total))
    speech = sum(b - a for a, b in segs)

    def to_file(x: float) -> float:
        for a, b in segs:
            if x <= b - a:
                return a + x
            x -= b - a
        return total
    return speech, to_file


def pause_cuts(sb: dict, total: float, sil: list[tuple[float, float]], min_pause: float = 0.25) -> list[dict]:
    """Cuts WITHOUT a transcript: line j should start after its share of the script's letters
    (measured in speech time, so pauses do not shift the estimate). Choose one pause per
    boundary, in order, maximising (pause length) minus (distance from the estimate)^2
    (dynamic programming). Every line gets status 'unchecked'."""
    scenes = sb["scenes"]
    n = len(scenes)
    chars = [max(len(_norm(s["narration"])), 1) for s in scenes]
    inner = [(a, b) for a, b in sil if a > 0.05 and b < total - 0.05]     # not the lead-in / tail
    cand = [x for x in inner if x[1] - x[0] >= min_pause]
    if len(cand) < n - 1:
        cand = inner
    speech, to_file = speech_map(total, sil)
    est, acc = [], 0
    for c in chars[:-1]:
        acc += c
        est.append(to_file(speech * acc / sum(chars)))
    sigma = max(2.0, 0.05 * total)
    mids = [(a + b) / 2 for a, b in cand]
    m = len(cand)
    if m < n - 1:                       # not enough pauses: cut at the estimates
        cuts = est
        snapped = [False] * (n - 1)
    else:
        def score(j, i):
            return 3.0 * min(cand[i][1] - cand[i][0], 1.5) - ((mids[i] - est[j]) / sigma) ** 2
        NEG = float("-inf")
        dp = [[NEG] * m for _ in range(n - 1)]
        back = [[-1] * m for _ in range(n - 1)]
        for i in range(m):
            dp[0][i] = score(0, i)
        for j in range(1, n - 1):
            best, arg = NEG, -1
            for i in range(m):
                if i - 1 >= 0 and dp[j - 1][i - 1] > best:
                    best, arg = dp[j - 1][i - 1], i - 1
                if best > NEG:
                    dp[j][i] = best + score(j, i)
                    back[j][i] = arg
        i = max(range(m), key=lambda k: dp[n - 2][k])
        idx = []
        for j in range(n - 2, -1, -1):
            idx.append(i)
            i = back[j][i]
        idx.reverse()
        cuts = [round(mids[i], 3) for i in idx]
        snapped = [True] * (n - 1)
    bounds = [0.0] + [round(c, 3) for c in cuts] + [total]
    return [{"id": s["id"], "start": bounds[k], "end": bounds[k + 1], "at_pause": True if k == 0 else snapped[k - 1]}
            for k, s in enumerate(scenes)]


def split(media: Path, pieces: list[dict], out_dir: Path) -> None:
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    for p in pieces:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{p['start']:.3f}", "-to", f"{p['end']:.3f}",
                        "-i", str(media), "-ac", "1", "-ar", "48000", "-c:a", "pcm_s16le",
                        str(out_dir / f"{p['id']}.wav")], check=True)


# ----------------------------------------------------------------------------- the studio steps
def _dir(pdir: Path) -> Path:
    return pdir / FULL_DIR


def report_path(pdir: Path) -> Path:
    return _dir(pdir) / "report.json"


def load_report(pdir: Path) -> dict | None:
    f = report_path(pdir)
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def _write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def stage(pdir: Path, src: Path, source: str, tool: str | None, test: bool) -> Path:
    """Put the uploaded/given file into <project>/fullvoice/ (replacing an earlier one)."""
    from studio.production import provenance
    if source not in provenance.SOURCES:
        raise SystemExit("[fullvoice] --source must be own or ai")
    if source == "ai" and not (tool or "").strip():
        raise SystemExit("[fullvoice] name the AI voice tool with --tool (e.g. ElevenLabs)")
    d = _dir(pdir)
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    dst = d / f"source{src.suffix.lower()}"
    if src.resolve() != dst.resolve():
        shutil.copyfile(src, dst)
    _write(report_path(pdir), {"status": "queued", "file": src.name, "source": source,
                               "tool": (tool or "").strip()[:60] if source == "ai" else None, "test": bool(test),
                               "sha256": provenance.sha256(dst), "at": time.strftime("%Y-%m-%dT%H:%M:%S")})
    return dst


def _prompt(sb: dict) -> str:
    """At most 4 hard words (names, science terms; storyboard/practise_words.json first) as Whisper's
    initial prompt. Kept SHORT: a long word list makes Whisper skip large parts of the audio
    (measured). Never the script itself, which would make Whisper 'hear' missing lines."""
    from studio.production import voice
    out, n = [], 0
    for w in voice._practise_words(sb):
        if len(out) == 4 or n + len(w) > 60:
            break
        out.append(w)
        n += len(w) + 2
    return ", ".join(out)


class LowMemory(SystemExit):
    def __init__(self, need: float, free: float):
        self.need, self.free = need, free
        super().__init__(f"[fullvoice] only {free:.1f} GB RAM free — the word check (Whisper) needs {need:.1f} GB "
                         "free. Close other programs (browser tabs, apps) and press 'Check again', or use 'Cut by "
                         "pauses only' (needs little memory, but cannot check the words)")


def _transcribe_monitored(pdir: Path, src: Path, out: Path, model: str, prompt: str, language: str) -> dict:
    from studio import runtime
    need = runtime._mem_cfg()["min_available_gb_to_start"]
    ok, av = runtime.wait_for_memory(need, wait_s=30)
    if not ok:
        raise LowMemory(need, av)
    res = runtime.run_monitored([sys.executable, "-m", "studio.production.fullvoice", "transcribe", str(src),
                                 str(out), "--model", model, "--prompt", prompt, "--language", language],
                                _dir(pdir) / "transcribe.log", cwd=config.REPO)
    if res["status"] != "done":
        tail = Path(res["log"]).read_text(encoding="utf-8", errors="replace").splitlines()[-3:]
        raise SystemExit(f"[fullvoice] transcription {res['status']}: " + " | ".join(tail))
    return {k: res[k] for k in ("status", "wall_s", "peak_rss_gb", "min_available_gb")}


def analyse(sb_path: Path, words: list[dict] | None = None, model: str = "small", method: str = "words") -> dict:
    """Transcribe (unless words are given), align, cut at pauses, write the pieces and the report.
    method "pauses": no transcription — cut by pauses only (low memory), every line 'unchecked'."""
    from studio import runtime
    sb = json.loads(sb_path.read_text(encoding="utf-8"))
    pdir = sb_path.parent
    rep = load_report(pdir)
    if not rep:
        raise SystemExit("[fullvoice] no full voiceover staged — upload one first")
    src = next(_dir(pdir).glob("source.*"), None)
    if src is None:
        raise SystemExit("[fullvoice] the full voiceover file is missing")
    total = duration(src)
    for k in ("error", "low_memory", "scenes", "counts", "coverage", "transcribe", "transcribe_retry"):
        rep.pop(k, None)
    rep.update(status="transcribing" if method == "words" else "cutting", method=method, seconds=round(total, 2),
               started=time.strftime("%Y-%m-%dT%H:%M:%S"))
    _write(report_path(pdir), rep)
    try:
        if method == "pauses":
            pieces = pause_cuts(sb, total, silences(src))
            split(src, pieces, _dir(pdir) / "pending")
            rows = [{"id": pc["id"], "coverage": None, "status": "unchecked", "missing_words": [],
                     "words": len(s["narration"].split()), "start": pc["start"], "end": pc["end"],
                     "seconds": round(pc["end"] - pc["start"], 2), "at_pause": pc["at_pause"]}
                    for pc, s in zip(pieces, sb["scenes"])]
            rep.update(status="analysed", scenes=rows, counts={"ok": 0, "check": 0, "missing": 0,
                                                              "unchecked": len(rows)},
                       coverage=None, all_covered=False, finished=time.strftime("%Y-%m-%dT%H:%M:%S"))
            _write(report_path(pdir), rep)
            return rep
        if words is None:
            out = _dir(pdir) / "transcript.json"
            lang, prompt = sb.get("language", "te"), _prompt(sb)
            rep["transcribe"] = _transcribe_monitored(pdir, src, out, model, prompt, lang)
            words = json.loads(out.read_text(encoding="utf-8"))
            if prompt and align(sb, words)["coverage"] < OK_COVERAGE:
                # Whisper sometimes skips audio after a prompt: try once more without it, keep the better
                print("[fullvoice] low coverage — transcribing again without the word prompt", flush=True)
                rep["transcribe_retry"] = _transcribe_monitored(pdir, src, out.with_name("transcript2.json"),
                                                                model, "", lang)
                w2 = json.loads(out.with_name("transcript2.json").read_text(encoding="utf-8"))
                if align(sb, w2)["coverage"] > align(sb, words)["coverage"]:
                    words = w2
                    _write(out, words)
        else:
            _write(_dir(pdir) / "transcript.json", words)
        al = align(sb, words)
        pieces = cut_points(al, total, silences(src))
        split(src, pieces, _dir(pdir) / "pending")
        rows = []
        for sc, pc in zip(al["scenes"], pieces):
            rows.append({**{k: sc[k] for k in ("id", "coverage", "status", "missing_words", "words")},
                         "start": pc["start"], "end": pc["end"], "seconds": round(pc["end"] - pc["start"], 2),
                         "at_pause": pc["at_pause"]})
        counts = {k: sum(1 for r in rows if r["status"] == k) for k in ("ok", "check", "missing")}
        rep.update(status="analysed", scenes=rows, counts=counts, coverage=al["coverage"],
                   transcript_words=len(words), all_covered=counts["ok"] == len(rows),
                   finished=time.strftime("%Y-%m-%dT%H:%M:%S"))
    except BaseException as e:
        rep.update(status="failed", error=str(e.code if isinstance(e, SystemExit) else e))
        if isinstance(e, LowMemory):
            rep["low_memory"] = {"need_gb": e.need, "free_gb": round(e.free, 2)}
        _write(report_path(pdir), rep)
        raise
    _write(report_path(pdir), rep)
    return rep


def accept(sb_path: Path, force: bool = False) -> list[dict]:
    """YOUR submit: every piece becomes raw/<scene>.wav, cleaned and registered as a take of kind
    'full' (source own/ai). Scenes flagged 'check'/'missing' need force=True (you listened and
    the words are there). Each line still has to be verified by you before the confirmation."""
    from studio.production import voice
    sb = json.loads(sb_path.read_text(encoding="utf-8"))
    pdir = sb_path.parent
    rep = load_report(pdir)
    if not rep or rep.get("status") != "analysed":
        raise SystemExit("[fullvoice] nothing to accept — upload and check a full voiceover first")
    if [r["id"] for r in rep["scenes"]] != voice.scene_ids(sb):
        raise SystemExit("[fullvoice] the storyboard changed after the check — upload the voiceover again")
    bad = [r["id"] for r in rep["scenes"] if r["status"] != "ok"]
    if bad and not force and rep.get("method") == "pauses":
        raise SystemExit("[fullvoice] cut by pauses only: no line was checked — listen to every piece, then "
                         "accept (force)")
    if bad and not force:
        raise SystemExit("[fullvoice] not all lines were found in the voiceover: " + ", ".join(bad)
                         + " — listen to them; if the words are there, accept anyway (force), otherwise fix the "
                         "voiceover or record those lines separately")
    src = next(_dir(pdir).glob("source.*"))
    from studio.production import provenance
    if provenance.sha256(src) != rep["sha256"]:
        raise SystemExit("[fullvoice] the voiceover file changed after the check — upload it again")
    sug = voice.suggested_seconds(sb)
    raw = pdir / "raw"
    raw.mkdir(exist_ok=True)
    out = []
    for r in rep["scenes"]:
        piece = _dir(pdir) / "pending" / f"{r['id']}.wav"
        for old in raw.glob(f"{r['id']}.*"):
            old.unlink()
        shutil.copyfile(piece, raw / f"{r['id']}.wav")
        res = voice.clean_scene(pdir, r["id"], sug[r["id"]], kind="full", test=rep.get("test", False),
                                source=rep["source"], tool=rep.get("tool"),
                                split_from={"file": rep["file"], "sha256": rep["sha256"],
                                            "start": r["start"], "end": r["end"], "coverage": r["coverage"]})
        out.append(res)
    rep.update(status="accepted", accepted=time.strftime("%Y-%m-%dT%H:%M:%S"), forced=bool(bad))
    _write(report_path(pdir), rep)
    voice.update_meta(sb_path)
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("transcribe")
    t.add_argument("media", type=Path)
    t.add_argument("out", type=Path)
    t.add_argument("--model", default="small")
    t.add_argument("--language", default="te")
    t.add_argument("--prompt", default="")
    a = sub.add_parser("analyse")
    a.add_argument("storyboard", type=Path)
    a.add_argument("--model", default="small")
    a.add_argument("--pauses-only", action="store_true")
    args = ap.parse_args(argv)
    if args.cmd == "transcribe":
        words = transcribe(args.media, args.model, args.language, args.prompt or None)
        args.out.write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
        print(f"[fullvoice] {len(words)} words", flush=True)
    else:
        from studio import runtime
        with runtime.JobLock(f"full voiceover check {args.storyboard.parent.name}"):
            rep = analyse(args.storyboard.resolve(), model=args.model,
                          method="pauses" if args.pauses_only else "words")
        print_report(rep)


def print_report(rep: dict) -> None:
    cov = rep.get("coverage")
    print(f"[fullvoice] {rep['file']} · {rep.get('seconds')} s · "
          + (f"overall {cov * 100:.0f} % recognised" if cov is not None else "cut by pauses only — NOT checked"))
    for r in rep.get("scenes", []):
        miss = f" · not found: {' '.join(r['missing_words'][:8])}" if r["missing_words"] else ""
        pc = f"{r['coverage'] * 100:5.0f} %" if r["coverage"] is not None else "    — "
        print(f"  {r['id']:<14} {r['status']:<9} {pc}  {r['start']:7.2f}–{r['end']:7.2f} s{miss}")
    c = rep.get("counts", {})
    print(f"[fullvoice] ok {c.get('ok', 0)} · check {c.get('check', 0)} · missing {c.get('missing', 0)}"
          + (f" · not checked {c['unchecked']}" if c.get("unchecked") else "")
          + " — listen to the pieces in fullvoice/pending/, then: studio voice <sb> full-accept [--force]")


if __name__ == "__main__":
    main()
