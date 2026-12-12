"""Narration cue sheet: the recorded narration is the master timeline.

Each cue is one phrase/sentence of the recording (t0/t1 measured from the audio, text as
recorded) with the shot, camera, transition, music mood, ambience and sound effects that
belong to it. A sound effect is keyed to a word of the cue (`"word": "కూలిపోయాడు"`) or to
an absolute time; word times inside a cue are ESTIMATED from the letter weight of the
Telugu text across the cue span (marked `"timing": "estimated-letter-weight"`), and the
sound design then snaps the effect to the nearest measured pause in the voice.

  python -m studio cues <cuesheet.json> check     schema + timing + asset references
  python -m studio cues <cuesheet.json> md        write <cuesheet>.md (human-readable table)
  python -m studio cues <cuesheet.json> words     estimated word times per cue
"""
from __future__ import annotations

import json
import unicodedata
from functools import lru_cache
from pathlib import Path

SCHEMA = Path(__file__).resolve().parents[1] / "schemas" / "cuesheet.schema.json"
DEFAULTS = {"music": {"style": "ambient", "mood": "peaceful"}, "music_db": -16.0, "duck_db": 8.0,
            "ambience_db": -24.0, "ambience_duck_db": 4.0, "crossfade_s": 2.5, "sfx_db": -6.0,
            "sfx_under_speech_db": -18.0, "sfx_policy": "pause", "sfx_max_shift_s": 0.8, "min_pause_s": 0.2, "sfx_margin_db": 18.0}
VIRAMA = "\u0c4d\u094d"
PUNCT_PAUSE = {",": 0.6, "—": 1.0, "-": 0.4, ".": 1.2, "!": 1.2, "?": 1.2, "…": 1.2, ";": 0.8, ":": 0.8, "।": 1.2}


@lru_cache(maxsize=1)
def schema() -> dict:
    return json.loads(SCHEMA.read_text(encoding="utf-8"))


def load(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def settings(cs: dict) -> dict:
    return {**DEFAULTS, **(cs.get("defaults") or {})}


def letter_weight(word: str) -> float:
    """Speaking-time weight of a word, roughly per syllable (akshara).

    A letter with its inherent vowel = 1, a dead consonant (letter + virama, first part of
    a conjunct) = 0.4, vowel signs/anusvara/visarga = 0.3. Works for Telugu and Devanagari
    (combining marks are Unicode category Mn/Mc); Latin letters count 0.5."""
    w = 0.0
    for i, ch in enumerate(word):
        cat = unicodedata.category(ch)
        nxt = word[i + 1] if i + 1 < len(word) else ""
        if ch in VIRAMA:
            continue
        if cat in ("Mn", "Mc"):
            w += 0.3
        elif cat.startswith("L") or cat == "Nd":
            if ord(ch) <= 0x2ff:
                w += 0.5
            else:
                w += 0.4 if nxt in VIRAMA and nxt else 1.0
    return w


def tokens(text: str) -> list[tuple[str, float, float]]:
    """(word, speaking weight, pause weight after it)."""
    out = []
    for raw in text.split():
        core = raw.strip("\"'“”‘’()[]")
        pause = sum(PUNCT_PAUSE.get(c, 0) for c in raw if c in PUNCT_PAUSE)
        word = core.rstrip("".join(PUNCT_PAUSE)).lstrip("—-")
        if not word:
            if out:
                out[-1] = (out[-1][0], out[-1][1], out[-1][2] + pause)
            continue
        out.append((word, letter_weight(word) + 0.6, pause))      # +0.6: word onset/offset
    return out


def word_times(cue: dict) -> list[dict]:
    """Estimated start/end of each word in the cue span, proportional to letter weight."""
    toks = tokens(cue["text"])
    if not toks:
        return []
    total = sum(w + p for _, w, p in toks[:-1]) + toks[-1][1]
    span = max(cue["t1"] - cue["t0"], 1e-3)
    t, out = cue["t0"], []
    for i, (word, w, p) in enumerate(toks):
        d = span * w / total
        out.append({"word": word, "t0": round(t, 3), "t1": round(t + d, 3), "timing": "estimated-letter-weight"})
        t += d + (span * p / total if i < len(toks) - 1 else 0)
    return out


def _norm(s: str) -> str:
    return unicodedata.normalize("NFC", s).strip("\"'“”‘’.,!?—-;:…")


def find_word(cue: dict, word: str) -> dict | None:
    """First word of the cue that equals / starts with / contains `word`."""
    target = _norm(word)
    ws = word_times(cue)
    for test in (lambda w: w == target, lambda w: w.startswith(target), lambda w: target in w):
        for w in ws:
            if test(_norm(w["word"])):
                return w
    return None


def music_for(cs: dict) -> list[dict]:
    """Effective music setting per cue (a cue without `music` continues the previous one)."""
    st = settings(cs)
    cur = {"db": st["music_db"], "crossfade_s": st["crossfade_s"], **st["music"]}
    out = []
    for c in cs["cues"]:
        if c.get("music"):
            m = dict(c["music"])
            if "asset" in m and ("style" not in m or "mood" not in m):
                cur = {k: v for k, v in cur.items() if k not in ("style", "mood")}
            if ("style" in m or "mood" in m) and "asset" not in m:
                cur.pop("asset", None)
            cur = {**cur, **m}
        out.append(dict(cur))
    return out


def ambience_for(cs: dict) -> list[list[dict]]:
    """Effective ambience list per cue (inherits the previous cue when absent; [] = none)."""
    st = settings(cs)
    cur: list[dict] = []
    out = []
    for c in cs["cues"]:
        if "ambience" in c:
            cur = [{"db": st["ambience_db"], **a} for a in c["ambience"]]
        out.append([dict(a) for a in cur])
    return out


def sfx_events(cs: dict) -> list[dict]:
    """Every SFX with its intended time (before pause snapping)."""
    st = settings(cs)
    ev = []
    for c in cs["cues"]:
        for k, s in enumerate(c.get("sfx") or []):
            if "at_s" in s:
                t, anchor = s["at_s"], f"{s['at_s']:.2f}s"
            elif s.get("word"):
                w = find_word(c, s["word"])
                if not w:
                    raise ValueError(f"cue {c['id']}: SFX word {s['word']!r} not in the text")
                t, anchor = w["t0"], f"word '{w['word']}' ({w['timing']})"
            else:
                t, anchor = c["t0"], "cue start"
            ev.append({"id": f"{c['id']}.sfx{k + 1}", "cue": c["id"], "asset": s["asset"], "action": s["action"],
                       "t_intended": round(t + s.get("offset_s", 0.0), 3), "anchor": anchor,
                       "db": s.get("db", st["sfx_db"]), "policy": s.get("policy", st["sfx_policy"])})
    return ev


def validate(cs: dict, check_assets: bool = True) -> list[dict]:
    """Schema + timeline + reference checks. Returns issues (level fail/warn)."""
    import jsonschema
    issues = []

    def add(level, cue, msg):
        issues.append({"level": level, "cue": cue, "message": msg})

    v = jsonschema.Draft202012Validator(schema())
    for e in sorted(v.iter_errors(cs), key=lambda e: list(e.path)):
        add("fail", "/".join(map(str, e.path)) or "-", e.message)
    if issues:
        return issues
    ids = [c["id"] for c in cs["cues"]]
    for d in {i for i in ids if ids.count(i) > 1}:
        add("fail", d, "duplicate cue id")
    dur = cs["narration"].get("duration_s")
    prev = None
    for c in cs["cues"]:
        if c["t1"] <= c["t0"]:
            add("fail", c["id"], f"t1 {c['t1']} <= t0 {c['t0']}")
        if prev and c["t0"] < prev["t1"] - 0.02:
            add("fail", c["id"], f"overlaps previous cue {prev['id']} ({c['t0']} < {prev['t1']})")
        if dur and c["t1"] > dur + 0.05:
            add("fail", c["id"], f"ends after the narration ({c['t1']} > {dur})")
        for h in c.get("highlight") or []:
            if _norm(h) not in _norm(c["text"]):
                add("warn", c["id"], f"highlight {h!r} not in the text")
        for s in c.get("sfx") or []:
            if s.get("word") and not find_word(c, s["word"]):
                add("fail", c["id"], f"SFX word {s['word']!r} not in the text")
            if "at_s" in s and not (c["t0"] - 5 <= s["at_s"] <= c["t1"] + 5):
                add("warn", c["id"], f"SFX at {s['at_s']} s is far from this cue")
        prev = c
    if check_assets:
        from studio import assets
        for i, (c, m) in enumerate(zip(cs["cues"], music_for(cs))):
            if m.get("style") == "none":
                continue
            try:
                assets.resolve(m.get("asset") or "auto", "music", None if m.get("asset") else m.get("style"),
                               None if m.get("asset") else m.get("mood"))
            except (KeyError, FileNotFoundError, ValueError) as e:
                add("fail", c["id"], f"music: {e}")
        for c, amb in zip(cs["cues"], ambience_for(cs)):
            for a in amb:
                try:
                    assets.resolve(a["asset"], "ambience")
                except (KeyError, FileNotFoundError, ValueError) as e:
                    add("fail", c["id"], f"ambience: {e}")
        for c in cs["cues"]:
            for s in c.get("sfx") or []:
                try:
                    e = assets.resolve(s["asset"], None if not s["asset"].startswith("tag:") else "action")
                    if e["kind"] not in ("action", "transition"):
                        add("warn", c["id"], f"SFX {s['asset']} is a {e['kind']} asset")
                except (KeyError, FileNotFoundError, ValueError) as e:
                    add("fail", c["id"], f"sfx: {e}")
    return issues


def to_markdown(cs: dict) -> str:
    st = settings(cs)
    music = music_for(cs)
    amb = ambience_for(cs)
    ev = {}
    for e in sfx_events(cs):
        ev.setdefault(e["cue"], []).append(e)
    L = [f"# Cue sheet — {cs['title']}", "",
         f"Narration: `{Path(cs['narration']['file']).name}` (authoritative, read-only)"
         + (f", {cs['narration']['duration_s']:.2f} s" if cs['narration'].get('duration_s') else ""),
         f"Levels relative to the speech level: music {st['music_db']} dB in pauses, ducked {st['duck_db']} dB under "
         f"speech; ambience {st['ambience_db']} dB; SFX over speech capped at {st['sfx_under_speech_db']} dB.",
         "Word times are estimated from Telugu letter weight inside the measured sentence span; "
         "SFX are then snapped to measured pauses by the sound design.", "",
         "| cue | time | narration | highlight | visual / shot | camera | transition | music | ambience | SFX (anchor → action) |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for c, m, a in zip(cs["cues"], music, amb):
        mus = "none" if m.get("style") == "none" else (m.get("asset") or f"{m.get('style')}/{m.get('mood')}")
        sfx = "<br>".join(f"{e['asset']} @ {e['anchor']} → {e['action']} ({e['policy']})" for e in ev.get(c["id"], []))
        L.append(f"| {c['id']} | {c['t0']:.2f}–{c['t1']:.2f} | {c['text']} | {', '.join(c.get('highlight') or [])} | "
                 f"{c.get('visual', '')}{(' · ' + c['shot']) if c.get('shot') else ''} | {c.get('camera', '')} | "
                 f"{c.get('transition', '')} | {mus} {m.get('db', st['music_db'])} dB | "
                 f"{', '.join(x['asset'] for x in a) or '—'} | {sfx or '—'} |")
    return "\n".join(L) + "\n"


def main(argv: list[str]) -> None:
    if len(argv) < 2 or argv[1] not in ("check", "md", "words"):
        raise SystemExit(__doc__)
    path = Path(argv[0])
    cs = load(path)
    if argv[1] == "check":
        issues = validate(cs, check_assets="--no-assets" not in argv)
        for i in issues:
            print(f"  {i['level']:4} {i['cue']:8} {i['message']}")
        ok = not any(i["level"] == "fail" for i in issues)
        print(f"[cues] {len(cs.get('cues', []))} cues — {'PASS' if ok else 'FAIL'}")
        raise SystemExit(0 if ok else 1)
    if argv[1] == "md":
        out = path.with_suffix(".md")
        out.write_text(to_markdown(cs), encoding="utf-8")
        print(out)
        return
    for c in cs["cues"]:
        print(f"{c['id']}: " + "  ".join(f"{w['word']}@{w['t0']:.2f}" for w in word_times(c)))
