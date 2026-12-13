#!/usr/bin/env python3
"""HKstories Ep3 (Savitri, Satyavan, Yama) — audio-first production: plan, sound, animation, full video, 3 parts, QC.

The user's narration (recordings/full-1/source_fixed.wav; same samples as source.wav, header repaired) is the
master timeline. It is never stretched, pitched or re-spoken. Outputs are cut only at measured pauses
(timing.json line boundaries, checked silent), with 20 ms fades inside the silence.

Steps (each resumable):
  plan     scene plan (all 15 fields per scene) -> output/episode3/scene_plan/scene_plan.{json,md}
  narr     narration segments for full + 3 parts (+ silence/clip checks) -> output/episode3/narration/
  cues     cue sheets (music/ambience/SFX keyed to the lines) for the cinematic sound engine
  sound    run the engine on each cue sheet (cinematic worktree, local assets only)
  anim     moving cut-out shots (follow / life force / release / waking) from the approved layered frames
  clips    2.5D parallax clips 16:9 + vertical (focused 4:5 or full picture over blur) + environmental FX
  full     16:9 master  ->  output/episode3/full_video/
  shorts   3 vertical parts -> output/episode3/shorts/
  qc       checks on the exported files -> output/episode3/reports/qc.json + .md
  python3 poc/ep3/production.py plan narr cues sound anim clips full shorts qc
"""
from __future__ import annotations

import hashlib, json, os, re, subprocess, sys
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("HKSTORIES_DATA", str(ROOT / "data")); os.environ.setdefault("HF_HUB_OFFLINE", "1")
WT = Path(os.environ.get("CINEMATIC_WT", ROOT.parent / "cinematic-wt"))
for p in (ROOT / "scripts", ROOT, WT, Path(__file__).parent):   # cinematic worktree first: compositor, sound engine
    sys.path.insert(0, str(p))
from studio import config  # noqa: E402
from lib import studio as LS  # noqa: E402
import scenes_full as SF  # noqa: E402

PD = config.project_dir("ep3-savitri")
SC, LAY = PD / "scenes", PD / "vtest/layers"
NARR = PD / "recordings/full-1/source_fixed.wav"
TIM = json.loads((PD / "timing.json").read_text())
LN = {l["id"]: l for l in TIM["lines"]}
EP = ROOT / "output/episode3"
WK = PD / "build"                       # intermediates (data root)
W, H, FPS, XF = 1920, 1080, 30, 0.5
LEAD = 0.4                               # silence before the first word in every output (the recording has none)
VW, VH, PW, PH, PY = 1080, 1920, 1080, 1350, 300     # vertical frame, picture area (4:5) and its top
TITLE = "సావిత్రి – యమధర్మరాజు"
HL = ["సావిత్రి", "సావిత్రీ", "యముడు", "యముడే", "యముణ్ణి", "యమధర్మరాజు", "సత్యవంతుడు", "సత్యవంతుణ్ణి", "సత్యవంతుడి",
      "సత్యవంతుడికీ", "నారదుడు", "నారద", "అశ్వపతి", "ద్యుమత్సేన", "ద్యుమత్సేనుడికి", "వరం", "వరమైనా", "తథాస్తు", "పాశం",
      "పాశంతో", "ఒక్కసారే", "విధినే", "ప్రాణాన్ని", "ప్రాణం", "నాలుగు", "వంద", "కళ్లు"]

# ---- parts (the approved script's 3-part design; outros L51-L55 recorded by the user) ----
PARTS = {1: {"lines": ("L01", "L18"), "outro": ("L51", "L52"), "head": "పార్ట్ 1 – ఎంపిక"},
         2: {"lines": ("L18", "L36"), "outro": ("L53", "L54"), "head": "పార్ట్ 2 – యముడి వెంట"},
         3: {"lines": ("L36", "L50"), "outro": ("L55", "L55"), "head": "పార్ట్ 3 – నాలుగో వరం"}}

# ---- per-shot direction beyond scenes_full (action, motion technique, FX, sound) ----
ANIM = {"a03": "follow", "a34": "follow", "a44": "follow", "a33": "lifeforce", "a51": "release", "a53": "wake"}
MERGE = {"a35": "a34"}        # a35 (2 s of the same line) is merged into the moving follow shot
FX = {  # environmental animation overlay (screen blend): particles = rising golden motes, mist = drifting haze
    "a01": "motes", "a03": "mist", "a04": "mist", "a08": "motes", "a09": "motes", "a20": "motes", "a23": "motes",
    "a24": "motes", "a25": "mist", "a29": "mist", "a30": "motes", "a33": "mist", "a34": "mist", "a36": "mist",
    "a37": "mist", "a38": "motes", "a39": "motes", "a43": "mist", "a44": "mist", "a45": "motes", "a46": "motes",
    "a48": "motes", "a51": "motes", "a52": "motes", "a53": "motes", "a62": "motes"}
FLASH = {"a30", "a48"}
SUBST = {"a21": "a01 (couple with wedding garlands)", "a22": "a14 (Dyumatsena at the hermitage)",
         "a29": "approved frame v3c (Satyavan lying beside the seated Savitri)", "a55": "a41 (Dyumatsena with his sight and crown restored)"}
MUSIC = [("L01", "violin", "sad", -18), ("L05", "veena", "peaceful", -18), ("L11", "violin", "sad", -18),
         ("L15", "flute", "peaceful", -19), ("L18", "orchestral", "tense", -20), ("L26", "violin", "sad", -18),
         ("L29", "veena", "mystical", -18), ("L41", "flute", "peaceful", -18), ("L45", "violin", "peaceful", -18),
         ("L51", "flute", "peaceful", -17)]
AMB = [("L01", [("fs_amb_gentle_wind", -30)]), ("L05", []), ("L15", [("fs_amb_forest_birds", -30)]),
       ("L18", [("fs_amb_gentle_wind", -29)]), ("L19", [("fs_amb_forest_birds", -30)]),
       ("L23", [("ph_amb_mystic", -30)]), ("L43", [("fs_amb_forest_birds", -31)]), ("L48", []), ("L51", [])]
SFX = {  # line -> [(asset, anchor word, dB, action)]
    "L02": [("fs_footsteps_grass", "నడిచింది", -18, "Savitri walks behind Yama")],
    "L05": [("fs_singing_bowl_soft", "సావిత్రి", -24, "a daughter is born from the goddess's blessing")],
    "L23": [("fs_shimmer", "కనిపించాడు", -20, "Yama appears in a blaze of light")],
    "L25": [("fs_shimmer", "బంధించి", -22, "the life force leaves Satyavan, bound by the noose of light")],
    "L26": [("fs_footsteps_grass", "నడిచింది", -18, "Savitri follows Yama")],
    "L38": [("fs_singing_bowl_soft", "తథాస్తు", -20, "Yama grants the boon")],
    "L41": [("fs_shimmer", "విప్పాడు", -20, "Yama releases the noose; the life returns")],
    "L43": [("fs_singing_bowl_soft", "కళ్లు", -24, "Satyavan opens his eyes")]}
TECH = {"parallax": "2.5D depth parallax of a generated illustration (camera movement; the figures do not move)",
        "follow": "moving cut-out layers: Yama and Savitri travel along the path with a walking bob (2D cut-out motion, no limb animation)",
        "lifeforce": "moving cut-out layers + drawn light: the life force rises from Satyavan, bound by a rope of light to Yama, who turns to leave",
        "release": "moving cut-out layers + drawn light: the rope of light dissolves and the life force returns to Satyavan",
        "wake": "cut-out layers + light: dawn light returns, Satyavan's figure stirs; dissolves into the waking illustration"}


def ffprobe(p) -> dict:
    return json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(p)],
                                     capture_output=True, text=True, check=True).stdout)


def lines_between(a: str, b: str) -> list[dict]:
    ids = [l["id"] for l in TIM["lines"]]
    return TIM["lines"][ids.index(a):ids.index(b) + 1]


# ---------------- narration analysis ----------------
_ENV = None


def env():
    """10 ms RMS envelope of the narration in dBFS."""
    global _ENV
    if _ENV is None:
        a, sr = sf.read(NARR, dtype="float32"); f = sr // 100; n = len(a) // f
        _ENV = (20 * np.log10(np.sqrt((a[:n * f].reshape(n, f) ** 2).mean(1)) + 1e-9), a, sr)
    return _ENV


def silent(t: float, half: float = 0.03, thr: float = -42.0) -> bool:
    db, _, _ = env(); i0, i1 = max(0, int((t - half) * 100)), int((t + half) * 100) + 1
    return bool(db[i0:i1].max() < thr) if i1 > i0 else True


def snap(t: float, lo: float, hi: float) -> float:
    """Nearest pause (>= 120 ms below -40 dB) to t inside [lo, hi]; else t."""
    db, _, _ = env(); best, i = None, int(lo * 100)
    while i < int(hi * 100):
        if db[i] < -40:
            j = i
            while j < len(db) and db[j] < -40:
                j += 1
            if j - i >= 12:
                c = (i + j) / 200
                if best is None or abs(c - t) < abs(best - t):
                    best = c
            i = j
        i += 1
    return best if best is not None else t


# ---------------- scene plan ----------------
def shots() -> list[dict]:
    out = []
    for sid, line, f0, f1, who, prompt, seed, move, fx in SF.SHOTS:
        if sid in MERGE:
            continue
        L = LN[line]; a, b = L["start"], L["end"]
        f1 = 1 if sid in MERGE.values() else f1
        t0 = a + f0 * (b - a)
        if 0 < f0 < 1:
            t0 = snap(t0, a + .25 * (b - a), b - .25 * (b - a))
        out.append({"id": sid, "line": line, "t0": round(t0, 3), "who": who, "prompt": prompt, "move": move, "fx": fx})
    out[0]["t0"] = 0.0
    for i, s in enumerate(out):
        s["t1"] = out[i + 1]["t0"] if i + 1 < len(out) else LN["L50"]["end"]
        s["dur"] = round(s["t1"] - s["t0"], 3)
    return out


CHARS = {"sav": "Savitri (princess)", "savf": "Savitri", "sat": "Satyavan", "yama": "Yama", "nar": "Narada",
         "ash": "King Ashvapati", "dyu": "King Dyumatsena"}
REFFILE = json.loads((Path(__file__).with_name("refs.json")).read_text())


def present(s) -> list[str]:
    p = s["prompt"].lower(); who = {CHARS[s["who"]]} if s["who"] else set()
    for k, words in {"Yama": ["god of death", "god in black", "yama", "divine king", "glowing figure", "glowing divine"],
                     "Satyavan": ["young man", "satyavan", "husband", "son"], "Savitri": ["young woman", "princess", "bride", "daughter"],
                     "King Dyumatsena": ["blind", "old parents"], "King Ashvapati": ["a king in crimson", "king beside"]}.items():
        if any(w in p for w in words):
            who.add(k)
    if s["id"] in ("a03", "a34", "a44"):
        who |= {"Yama", "Savitri"}
    if s["id"] in ("a33", "a51"):
        who |= {"Yama", "Satyavan"}
    if s["id"] == "a53":
        who |= {"Savitri", "Satyavan"}
    if "no people" in p or "no face" in p:
        who = set()
    if s["id"] in ("a59", "a60"):
        who = {"present-day people (illustration of the moral, not story characters)"}
    return sorted(who)


def vertical_mode(s) -> dict:
    """Focused 4:5 window on the near (foreground) region if it fits, else the full picture over its blur."""
    if s["id"] in ANIM:
        return {"mode": "full-over-blur", "why": "two-character action shot: nothing may be cropped"}
    img = SC / f"{s['id']}.png"
    dp = img.with_name(img.stem + ".depth.npy")
    if not dp.exists():
        return {"mode": "pending", "why": "illustration/depth not generated yet"}
    d = np.load(dp); w = d.shape[1]; near = d > np.quantile(d, .8)
    cols = np.nonzero(near.mean(0) > .15)[0]
    if len(cols) == 0:
        return {"mode": "focus", "cx": .5, "why": "no clear foreground; centre"}
    x0, x1 = np.quantile(cols, [.05, .95]) / w; cx = float(near.mean(0).dot(np.arange(w)) / near.mean(0).sum() / w)
    win = .8 * d.shape[0] / d.shape[1] * (768 / 768) * (1344 / 1344)   # 4:5 window width as a fraction of width
    win = (0.8 * 768) / 1344
    if x1 - x0 <= win * .95:
        cx = min(max((x0 + x1) / 2, win / 2), 1 - win / 2)
        return {"mode": "focus", "cx": round(cx, 3), "why": "subject fits a 4:5 vertical window"}
    return {"mode": "full-over-blur", "why": f"subject spans {x1 - x0:.0%} of the width: a vertical crop would cut it"}


def captions_for(line: dict) -> list[tuple[float, float, str]]:
    """One caption per line; lines longer than 46 characters split once at punctuation near the middle,
    the split time snapped to a real pause."""
    t, a, b = line["text"], line["start"], line["end"]
    if len(t) <= 46:
        return [(a, b, t)]
    cands = [m.end() for m in re.finditer(r"(—|,|…|\.|!|\?)\s", t)]
    if not cands:
        return [(a, b, t)]
    k = min(cands, key=lambda c: abs(c - len(t) / 2))
    tm = snap(a + (b - a) * k / len(t), a + (b - a) * .25, b - (b - a) * .25)
    return [(a, tm, t[:k].strip()), (tm, b, t[k:].strip())]


def highlight(text: str) -> list[str]:
    return [w for w in HL if re.search(rf"(?<!\S){re.escape(w)}", text)]


def at(table, lid):
    ids = [l["id"] for l in TIM["lines"]]; cur = table[0][1:]
    for row in table:
        if ids.index(lid) >= ids.index(row[0]):
            cur = row[1:]
    return cur


def plan() -> list[dict]:
    S = shots(); rows = []
    for i, s in enumerate(S, 1):
        L = LN[s["line"]]
        lines = [l for l in TIM["lines"] if l["start"] < s["t1"] - .05 and l["end"] > s["t0"] + .05]
        tech = ANIM.get(s["id"], "parallax")
        subst = SUBST.get(s["id"])
        gen = EP / "generated_clips" / f"{s['id']}.mp4"
        m = at(MUSIC, s["line"]); amb = at(AMB, s["line"])[0]
        refs = sorted({REFFILE[w][0] for w in ([s["who"]] if s["who"] else [])} |
                      ({REFFILE["yama"][0], REFFILE["savf"][0]} if tech in ("follow",) else set()) |
                      ({REFFILE["yama"][0], REFFILE["sat"][0]} if tech in ("lifeforce", "release") else set()) |
                      ({REFFILE["sat"][0], REFFILE["savf"][0]} if tech == "wake" else set()))
        start = {"follow": "vtest/frames/v1c_lipfix.png (layers)", "lifeforce": "vtest/frames/v2c.png (layers)",
                 "release": "vtest/frames/v2c.png (layers)", "wake": "vtest/frames/v3c_lipfix.png (layers) -> scenes/a53.png"}.get(tech, f"scenes/{s['id']}.png")
        nxt = S[i]["id"] if i < len(S) else None
        rows.append({
            "scene": i, "shot": s["id"], "event": s["prompt"].split(",")[0][:90], "lines": [l["id"] for l in lines],
            "narration_te": [l["text"] for l in lines], "start": s["t0"], "end": s["t1"], "duration": s["dur"],
            "characters": present(s), "references": refs, "starting_frame": start,
            "action": {"parallax": f"{s['prompt']}", **{k: TECH[k] for k in TECH if k != "parallax"}}.get(tech),
            "technique": (f"[picture reused: {subst}] " if subst else "") + TECH[tech] + (" + environmental animation: " + FX[s["id"]] if s["id"] in FX else "")
                         + (" | REPLACED by AI video clip" if gen.exists() else ""),
            "camera": {"push-in": "slow depth push-in", "pull-out": "slow depth pull-out", "drift-left": "lateral drift left (parallax)",
                       "drift-right": "lateral drift right (parallax)", "rise": "vertical rise (parallax)"}.get(s["move"], s["move"])
                      if tech == "parallax" else "locked wide shot, the figures move",
            "background_lighting": "from the illustration: " + ", ".join(x for x in s["prompt"].split(", ")[-2:]),
            "music": f"{m[0]} ({m[1]}), {m[2]} dB under speech level, ducked while speaking",
            "ambience": [a for a, _ in amb], "sfx": [x[3] + f" ({x[0]})" for l in lines for x in SFX.get(l["id"], [])],
            "captions": [c for l in lines for c in [x[2] for x in captions_for(l)]],
            "highlight": sorted({h for l in lines for h in highlight(l["text"])}),
            "transition_next": None if not nxt else ("white flash" if nxt in FLASH else "0.5 s dissolve"),
            "landscape": "1920x1080 full illustration" + (" (moving layers)" if tech != "parallax" else ""),
            "vertical": vertical_mode(s)})
    EP.joinpath("scene_plan").mkdir(parents=True, exist_ok=True)
    (EP / "scene_plan/scene_plan.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    md = ["# HKstories Ep3 — scene plan (audio-first)", "",
          f"Narration master: `{NARR.name}` ({TIM['duration']} s). Full video = L01–L50 (0–{LN['L50']['end']} s). "
          "Times are measured line boundaries of the recording (timing.json); splits inside a line are snapped to real pauses.", ""]
    for r in rows:
        md += [f"## {r['scene']}. {r['shot']} · {r['start']:.2f}–{r['end']:.2f} s ({r['duration']:.2f} s) · {', '.join(r['lines'])}",
               *[f"> {t}" for t in r["narration_te"]], "",
               f"- **Characters:** {', '.join(r['characters']) or 'none'} · **References:** {', '.join(r['references']) or '—'}",
               f"- **Starting frame:** {r['starting_frame']}", f"- **Action / technique:** {r['technique']}",
               f"- **Camera:** {r['camera']} · **Background/light:** {r['background_lighting']}",
               f"- **Music:** {r['music']} · **Ambience:** {', '.join(r['ambience']) or '—'} · **SFX:** {'; '.join(r['sfx']) or '—'}",
               f"- **Highlighted words:** {' '.join(r['highlight']) or '—'} · **Transition:** {r['transition_next'] or 'end'}",
               f"- **16:9:** {r['landscape']} · **9:16:** {r['vertical']['mode']} ({r['vertical']['why']})", ""]
    (EP / "scene_plan/scene_plan.md").write_text("\n".join(md), encoding="utf-8")
    print(f"[plan] {len(rows)} scenes, 0–{rows[-1]['end']} s")
    return rows


# ---------------- narration segments ----------------
def segment(spans: list[tuple[float, float]], out: Path) -> dict:
    """Concatenate spans of the original narration (cut points must be silent; 20 ms fades inside the silence)."""
    _, a, sr = env(); parts, checks = [np.zeros(int(LEAD * sr), "float32")], []
    for t0, t1 in spans:
        checks.append({"cut": [t0, t1], "silent": [silent(t0) or t0 == 0, silent(t1) or abs(t1 - len(a) / sr) < .01]})
        x = a[int(t0 * sr):int(t1 * sr)].copy(); f = int(.02 * sr)
        if t0 > 0:                       # the recording's first word starts at sample 0: never fade it
            x[:f] *= np.linspace(0, 1, f)
        if t1 < len(a) / sr - .01:
            x[-f:] *= np.linspace(1, 0, f)
        parts.append(x)
        parts.append(np.zeros(int(.35 * sr), "float32"))
    y = np.concatenate(parts[:-1] + [np.zeros(int(1.5 * sr), "float32")])
    out.parent.mkdir(parents=True, exist_ok=True); sf.write(out, y, sr, subtype="PCM_16")
    return {"file": out.name, "spans": spans, "duration": round(len(y) / sr, 3), "cut_checks": checks}


def narr() -> dict:
    db, a, sr = env(); nd = EP / "narration"; nd.mkdir(parents=True, exist_ok=True)
    peak = float(np.abs(a).max()); clipped = int((np.abs(a) > .999).sum())
    lead = next(i for i, v in enumerate(db) if v > -40) / 100; trail = (len(db) - next(i for i, v in enumerate(db[::-1]) if v > -40)) / 100
    gaps = []; i = 0
    while i < len(db):
        if db[i] < -40:
            j = i
            while j < len(db) and db[j] < -40:
                j += 1
            if (j - i) / 100 > 1.2:
                gaps.append([i / 100, j / 100])
            i = j
        i += 1
    rep = {"master": str(NARR.relative_to(PD)), "sha256": hashlib.sha256(NARR.read_bytes()).hexdigest(),
           "format": f"PCM 16-bit, {sr} Hz, mono", "duration": round(len(a) / sr, 3), "peak_dbfs": round(20 * np.log10(peak), 2),
           "clipped_samples": clipped, "leading_silence_s": lead, "trailing_silence_s": round(len(a) / sr - trail, 2),
           "long_silences_over_1_2s": gaps,
           "lines": len(TIM["lines"]), "boundary_silent": {l["id"]: silent(l["start"]) for l in TIM["lines"]},
           "conversion": "segments are sample-exact copies of the original (no resampling, no gain, no stretch); the sound "
                         "engine converts to 48 kHz stereo only at the final mix"}
    full_end = LN["L50"]["end"]
    rep["segments"] = {"full": segment([(min(lead, .0), full_end)], nd / "full.wav")}
    for n, P in PARTS.items():
        A, B = lines_between(*P["lines"]), lines_between(*P["outro"])
        rep["segments"][f"part{n}"] = segment([(A[0]["start"], A[-1]["end"]), (B[0]["start"], B[-1]["end"])], nd / f"part{n}.wav")
    (EP / "reports").mkdir(parents=True, exist_ok=True)
    (EP / "reports/narration_check.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False))
    bad = [k for k, v in rep["boundary_silent"].items() if not v]
    print(f"[narr] peak {rep['peak_dbfs']} dBFS, clipped {clipped}, lead {lead}s, non-silent boundaries: {bad}")
    return rep


# ---------------- sound ----------------
def timeline(name: str) -> list[tuple[float, float, float]]:
    """(src_t0, src_t1, out_t0) spans: where each part of the original narration sits in this output."""
    seg = json.loads((EP / "reports/narration_check.json").read_text())["segments"][name]
    out, o = [], LEAD
    for t0, t1 in seg["spans"]:
        out.append((t0, t1, o)); o += (t1 - t0) + .35
    return out


def remap(name: str, t: float) -> float | None:
    for a, b, o in timeline(name):
        if a - 1e-6 <= t <= b + 1e-6:
            return o + t - a
    return None


def cues() -> None:
    for name in ["full"] + [f"part{n}" for n in PARTS]:
        seg = json.loads((EP / "reports/narration_check.json").read_text())["segments"][name]
        cs = {"version": 1, "title": f"Ep3 Savitri — {name}", "language": "te",
              "notes": "Times = measured line boundaries of the user's recording, remapped into this segment.",
              "narration": {"file": str(EP / "narration" / seg["file"]), "authoritative": True, "source": "ai-voice",
                            "duration_s": seg["duration"]},
              "defaults": {"music": {"style": "violin", "mood": "sad"}, "music_db": -18, "duck_db": 9, "ambience_db": -30,
                           "crossfade_s": 3.0, "sfx_policy": "pause", "sfx_margin_db": 18}, "cues": []}
        last_m = last_a = None
        for l in TIM["lines"]:
            t0 = remap(name, l["start"]); t1 = remap(name, l["end"])
            if t0 is None or t1 is None:
                continue
            c = {"id": l["id"], "t0": round(t0, 3), "t1": round(t1, 3), "text": l["text"], "timing": "measured"}
            m = at(MUSIC, l["id"])
            if m != last_m or not cs["cues"]:
                c["music"] = {"style": m[0], "mood": m[1], "db": m[2]}; last_m = m
            a = at(AMB, l["id"])[0]
            if a != last_a or len(cs["cues"]) == 0:
                c["ambience"] = [{"asset": k, "db": d} for k, d in a]; last_a = a
            for k, w, d, act in SFX.get(l["id"], []):
                c.setdefault("sfx", []).append({"asset": k, "word": w, "db": d, "action": act})
            cs["cues"].append(c)
        p = WK / f"cues_{name}.json"; p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(cs, indent=1, ensure_ascii=False)); print(f"[cues] {p.name} {len(cs['cues'])} cues")


def sound() -> None:
    for name in ["full"] + [f"part{n}" for n in PARTS]:
        mix = WK / f"cues_{name}_sound/master.wav"
        if mix.exists():
            continue
        subprocess.run([sys.executable, "-m", "studio", "sound", str(WK / f"cues_{name}.json"), "--qc"], cwd=WT, check=True,
                       env={**os.environ, "PYTHONPATH": str(WT)})
        print(f"[sound] {name}: {mix}")


# ---------------- moving cut-out shots ----------------
def _ease(p):
    return p * p * (3 - 2 * p)


def _glow(img, xy, r, a=1.0):
    g = Image.new("RGBA", img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(g)
    for k, al in ((4.5, 70), (2.6, 120), (1.5, 200), (0.9, 255)):
        d.ellipse([xy[0] - r * k, xy[1] - r * k, xy[0] + r * k, xy[1] + r * k], fill=(255, 236, 170, int(al * a)))
    return Image.alpha_composite(img.convert("RGBA"), g.filter(ImageFilter.GaussianBlur(float(r) * .8))).convert("RGB")


def _rope(img, p0, p1, a=1.0, sag=60):
    g = Image.new("RGBA", img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(g)
    pts = [(p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t + sag * 4 * t * (1 - t)) for t in np.linspace(0, 1, 40)]
    d.line(pts, fill=(255, 220, 130, int(255 * a)), width=8)
    g = Image.alpha_composite(g.filter(ImageFilter.GaussianBlur(6)), g)
    return Image.alpha_composite(img.convert("RGBA"), g).convert("RGB")


def anim_clip(kind: str, dur: float, out: Path, variant: int = 0) -> Path:
    from studio.production import compositor as C
    n = int(round((dur + XF) * FPS))
    base = {"follow": "v1c_lipfix", "lifeforce": "v2c", "release": "v2c", "wake": "v3c_lipfix"}[kind]
    lay = json.loads((LAY / f"{base}_layout.json").read_text())
    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                           "-i", "-", "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-pix_fmt", "yuv420p", str(out)],
                          stdin=subprocess.PIPE)
    crop = None
    if kind == "wake":
        r = json.loads((LAY / "v3c_report.json").read_text()) if False else None
    for i in range(n):
        p = i / max(n - 1, 1); e = _ease(p); L = json.loads(json.dumps(lay))
        ys, ss = L["layers"][0], L["layers"][1]
        if kind == "follow":
            ph = [0.0, .25, .5][variant % 3]; q = ph + .45 * p          # each use continues the walk further down the path
            ys["anchor"] = [760 - 160 * q, 760 - 120 * q]; ys["height"] = round(470 * (1 - .35 * q))
            ss["anchor"] = [1180 - 330 * q, 960 - 220 * q + 7 * abs(np.sin(2 * np.pi * 1.6 * (dur * p)))]
            ss["height"] = round(620 * (1 - .3 * q))
            ys["anchor"][1] += 4 * abs(np.sin(2 * np.pi * 1.4 * (dur * p) + 1))
        elif kind == "wake":
            sat = L["layers"][1]; sat["anchor"] = [sat["anchor"][0], sat["anchor"][1] - 18 * e]
        img, _ = C.compose(L, LAY)
        if kind in ("lifeforce", "release"):
            sat_w = Image.open(LAY / "sat_lie_r_cut.png"); l2 = round(sat_w.width * 300 / sat_w.height)
            chest = (l2 - 40 - round(l2 * .36), 870); hand = (ys["anchor"][0] - 211, 435)   # Yama's open palm (measured on v2c)
            if kind == "lifeforce":
                k = _ease(min(1, p / .6)); orb = (chest[0] + (hand[0] - 40 - chest[0]) * k, chest[1] + (hand[1] + 15 - chest[1]) * k - 120 * np.sin(np.pi * k))
                if p > .6:                                              # Yama turns to leave (south): figure + orb slide right
                    dx = 260 * _ease((p - .6) / .4)
                    L["layers"][0]["anchor"] = [ys["anchor"][0] + dx, ys["anchor"][1]]; img, _ = C.compose(L, LAY)
                    orb = (orb[0] + dx, orb[1]); hand = (hand[0] + dx, hand[1])
                img = _rope(img, hand, orb, a=min(1, p * 3), sag=40)
                img = _glow(img, (int(orb[0]), int(orb[1])), 34 + 8 * np.sin(p * 12), a=1)
                img = _glow(img, (int(orb[0]), int(orb[1])), 12, a=1)
            else:
                k = _ease(min(1, p / .75)); start = (hand[0] - 40, hand[1] + 15)
                orb = (start[0] + (chest[0] - start[0]) * k, start[1] + (chest[1] - start[1]) * k - 100 * np.sin(np.pi * k))
                img = _rope(img, hand, orb, a=max(0, 1 - p * 2.2), sag=40)
                img = _glow(img, (int(orb[0]), int(orb[1])), 34 if p < .8 else 34 + 90 * (p - .8), a=1 if p < .8 else max(.25, 1 - (p - .8) * 4))
                img = _glow(img, (int(orb[0]), int(orb[1])), 12, a=1 if p < .8 else max(0, 1 - (p - .8) * 5))
        if kind == "wake":                       # the life returns: warm light gathers at Satyavan's head, dawn tint
            hx = L["layers"][1]["anchor"][0] + 120; hy = L["layers"][1]["anchor"][1] - 40
            img = _glow(img, (int(hx), int(hy)), 30 + 20 * e, a=.35 + .5 * e)
            img = Image.blend(img, Image.new("RGB", img.size, (255, 226, 170)), .12 * e)
        ff.stdin.write(np.asarray(img.convert("RGB"), dtype=np.uint8).tobytes())
    ff.stdin.close(); ff.wait()
    return out


def anim() -> None:
    d = WK / "anim"; d.mkdir(parents=True, exist_ok=True)
    var = {"a03": 0, "a34": 1, "a44": 2}
    for s in shots():
        k = ANIM.get(s["id"])
        if not k:
            continue
        out = d / f"{s['id']}.mp4"
        if out.exists():
            continue
        dur = s["dur"] if k != "wake" else min(2.6, s["dur"] * .45)
        anim_clip(k, dur, out, var.get(s["id"], 0)); print(f"[anim] {s['id']} {k} {dur:.1f}s")


# ---------------- clips ----------------
def fx_layer(kind: str, dur: float, w: int, h: int, out: Path) -> Path:
    """Procedural environmental animation, deterministic (seeded): golden motes rising, or slow drifting mist."""
    if out.exists():
        return out
    rng = np.random.default_rng(7 if kind == "motes" else 11); n = int(round(dur * FPS))
    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{h}", "-r", str(FPS),
                           "-i", "-", "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", str(out)], stdin=subprocess.PIPE)
    if kind == "motes":
        k = 70; x = rng.uniform(0, w, k); y = rng.uniform(0, h, k); v = rng.uniform(15, 45, k); r = rng.uniform(1.5, 4, k)
        ph = rng.uniform(0, 6.28, k)
        for i in range(n):
            t = i / FPS; im = Image.new("L", (w, h), 0); d = ImageDraw.Draw(im)
            for j in range(k):
                yy = (y[j] - v[j] * t) % h; xx = x[j] + 12 * np.sin(t * .8 + ph[j]); a = int(140 + 100 * np.sin(t * 2 + ph[j]))
                d.ellipse([xx - r[j], yy - r[j], xx + r[j], yy + r[j]], fill=max(0, a))
            ff.stdin.write(np.asarray(im.filter(ImageFilter.GaussianBlur(1.6))).tobytes())
    else:
        sw, shh = w // 8, h // 8
        base = Image.fromarray((rng.random((shh, sw * 2)) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(18))
        base = np.asarray(base, dtype=np.float32); base = (base - base.min()) / (np.ptp(base) + 1e-6)
        for i in range(n):
            off = int((i / FPS) * 6) % sw
            m = base[:, off:off + sw]; m = np.clip((m - .45) * 2.2, 0, 1) * 90
            grad = np.linspace(.4, 1.0, shh)[:, None]
            im = Image.fromarray((m * grad).astype(np.uint8)).resize((w, h), Image.BICUBIC)
            ff.stdin.write(np.asarray(im).tobytes())
    ff.stdin.close(); ff.wait()
    return out


def _vertical_src(s, mode) -> Path:
    img = Image.open(SC / f"{s['id']}.png").convert("RGB"); w, h = img.size; ww = int(.8 * h)
    x0 = int(mode["cx"] * w - ww / 2); x0 = min(max(0, x0), w - ww)
    p = WK / "vsrc" / f"{s['id']}.png"; p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists():
        img.crop((x0, 0, x0 + ww, h)).save(p)
    return p


def clips() -> None:
    from studio.production import parallax
    d16, dv, dfx = WK / "c16", WK / "cv", WK / "fx"
    for x in (d16, dv, dfx):
        x.mkdir(parents=True, exist_ok=True)
    for k, s in enumerate(shots()):
        dur = s["dur"] + XF + (LEAD if k == 0 else 0); sid = s["id"]; gen = EP / "generated_clips" / f"{sid}.mp4"
        c16 = d16 / f"{sid}.mp4"
        if not c16.exists():
            if gen.exists():
                src = gen
            elif sid in ANIM:
                src = WK / "anim" / f"{sid}.mp4"
                if ANIM[sid] == "wake":       # stirring layers -> dissolve into the waking illustration
                    a = src; b = WK / "tmp_a53.mp4"
                    parallax.render(SC / f"{sid}.png", b, duration=dur, w=W, h=H, move=s["move"], strength=.05)
                    la = float(ffprobe(a)["format"]["duration"])
                    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(a), "-i", str(b), "-filter_complex",
                                    f"[0:v][1:v]xfade=transition=fade:duration=0.8:offset={la - .8:.3f},trim=0:{dur:.3f}[v]",
                                    "-map", "[v]", "-r", str(FPS), "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", str(WK / "tmp_wake.mp4")], check=True)
                    src = WK / "tmp_wake.mp4"
            else:
                src = WK / "raw16" / f"{sid}.mp4"; src.parent.mkdir(exist_ok=True)
                if not src.exists():
                    parallax.render(SC / f"{sid}.png", src, duration=dur, w=W, h=H, move=s["move"], strength=.05)
            vf = f"[0:v]fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},tpad=stop_mode=clone:stop_duration=5,trim=0:{dur:.3f},setpts=PTS-STARTPTS"
            inputs = ["-i", str(src)]
            if sid in FX and not gen.exists():
                inputs += ["-i", str(fx_layer(FX[sid], 12, W, H, dfx / f"{FX[sid]}_16.mp4"))]
                op = .55 if FX[sid] == "motes" else .35
                vf += f"[b];[1:v]fps={FPS},trim=0:{dur:.3f},setpts=PTS-STARTPTS,format=gbrp[f];[b]format=gbrp[b2];[b2][f]blend=all_mode=screen:all_opacity={op},format=yuv420p"   # RGB blend: no colour cast
            subprocess.run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", vf + "[v]", "-map", "[v]", "-r", str(FPS),
                            "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-pix_fmt", "yuv420p", str(c16)], check=True)
        cv = dv / f"{sid}.mp4"
        if not cv.exists():
            mode = vertical_mode(s)
            if mode["mode"] == "focus" and not gen.exists():
                tmp = WK / "rawv" / f"{sid}.mp4"; tmp.parent.mkdir(exist_ok=True)
                if not tmp.exists():
                    parallax.render(_vertical_src(s, mode), tmp, duration=dur, w=PW, h=PH, move=s["move"], strength=.05)
                vf = f"[0:v]null"
                inputs = ["-i", str(tmp)]
                if sid in FX:
                    inputs += ["-i", str(fx_layer(FX[sid], 12, PW, PH, dfx / f"{FX[sid]}_v.mp4"))]
                    op = .55 if FX[sid] == "motes" else .35
                    vf += f"[b];[1:v]trim=0:{dur:.3f},setpts=PTS-STARTPTS,format=gbrp[f];[b]format=gbrp[b2];[b2][f]blend=all_mode=screen:all_opacity={op},format=yuv420p"
            else:                              # full 16:9 picture over its own blurred, darkened enlargement
                inputs = ["-i", str(c16)]
                vf = (f"[0:v]split[a][b];[a]scale={PW}:{PH}:force_original_aspect_ratio=increase,crop={PW}:{PH},boxblur=24:2,"
                      f"eq=brightness=-0.12[bg];[b]scale={PW}:-2[fg];[bg][fg]overlay=0:(H-h)/2")
            subprocess.run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", vf + "[v]", "-map", "[v]", "-r", str(FPS),
                            "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-pix_fmt", "yuv420p", str(cv)], check=True)
        print(f"[clips] {sid}", flush=True)


# ---------------- assembly ----------------
def tc(x):
    return f"{int(x // 3600)}:{int(x % 3600 // 60):02d}:{x % 60:05.2f}"


def srt_tc(x):
    ms = int(round(x * 1000)); return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def hl(text: str) -> str:
    for w in sorted(highlight(text), key=len, reverse=True):
        text = re.sub(rf"(?<!\S){re.escape(w)}", "{\\\\c&H0066D1FF&}" + w + "{\\\\c&H00FFFFFF&}", text, count=1)
    return text


def caption_events(name: str) -> list[tuple[float, float, str]]:
    ev = []
    for l in TIM["lines"]:
        for a, b, t in captions_for(l):
            oa, ob = remap(name, a), remap(name, b)
            if oa is not None and ob is not None:
                ev.append((oa, ob, t))
    out = []
    for i, (a, b, t) in enumerate(ev):
        e = min(b + .15, ev[i + 1][0] - .02) if i + 1 < len(ev) else b + .3
        out.append((a, e, t))
    return out


def write_srt(name: str, out: Path) -> None:
    ev = caption_events(name)
    out.write_text("\n".join(f"{i}\n{srt_tc(a)} --> {srt_tc(b)}\n{t}\n" for i, (a, b, t) in enumerate(ev, 1)), encoding="utf-8")


ASS_HDR = """[Script Info]\nScriptType: v4.00+\nPlayResX: {w}\nPlayResY: {h}\nWrapStyle: 0\n\n[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Noto Sans Telugu,{cap},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,3,2,{al},{ml},{ml},{mv},1
Style: Title,Noto Serif Telugu,{ts},&H0066D1FF,&H0066D1FF,&H00101010,&H96000000,-1,0,0,0,100,100,0,0,1,5,4,5,60,60,60,1
Style: Sub,Noto Serif Telugu,{ss},&H00FFFFFF,&H00FFFFFF,&H00101010,&H96000000,0,0,0,0,100,100,0,0,1,3,2,5,60,60,60,1
Style: Head,Noto Serif Telugu,64,&H0066D1FF,&H0066D1FF,&H00101010,&H96000000,-1,0,0,0,100,100,0,0,1,4,3,8,40,40,120,1
Style: Brand,Noto Sans,34,&H0066D1FF,&H0066D1FF,&H00000000,&H8C000000,-1,0,0,0,100,100,0,0,3,8,0,9,40,40,40,1
Style: Tag,Noto Sans,24,&H40FFFFFF,&H40FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,1,1,1,40,40,30,1

[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"""


def chain(ids: list[str], durs: list[float], folder: Path, out: Path, length: float) -> Path:
    fc, prev, off = [], "0:v", 0.0
    for i in range(1, len(ids)):
        off += durs[i - 1]
        tr = "fadewhite" if ids[i] in FLASH else "fade"
        fc.append(f"[{prev}][{i}:v]xfade=transition={tr}:duration={XF}:offset={off - XF / 2:.3f}[x{i}]"); prev = f"x{i}"
    fc.append(f"[{prev}]null[v]")
    g = out.with_suffix(".graph.txt"); g.write_text(";".join(fc))
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for i in ids:
        cmd += ["-i", str(folder / f"{i}.mp4")]
    cmd += ["-filter_complex_script", str(g), "-map", "[v]", "-t", f"{length:.3f}", "-r", str(FPS), "-c:v", "libx264",
            "-preset", "medium", "-crf", "15", "-pix_fmt", "yuv420p", str(out)]
    subprocess.run(cmd, check=True)
    return out


def full() -> Path:
    S = shots(); end = LN["L50"]["end"]
    mix = WK / "cues_full_sound/master.wav"; mlen = float(ffprobe(mix)["format"]["duration"])
    length = round(end + LEAD + 1.5, 3)
    pic = chain([s["id"] for s in S], [s["dur"] + (LEAD if k == 0 else 0) for k, s in enumerate(S)], WK / "c16", WK / "full_pic.mp4", end + LEAD)
    ass = WK / "full.ass"; title_t = {k: LN["L04"][k] + LEAD for k in ("start", "end")}
    ev = [f"Dialogue: 0,{tc(0.0)},{tc(length)},Brand,,0,0,0,,HKstories",
          f"Dialogue: 0,{tc(0.3)},{tc(7.0)},Tag,,0,0,0,,{{\\fad(400,400)}}Illustrations: AI-generated artwork (not real footage) · Narration: AI voice",
          f"Dialogue: 2,{tc(title_t['start'])},{tc(title_t['end'] + .3)},Title,,0,0,0,,{{\\fad(500,500)\\pos({W // 2},{H // 2 - 70})}}{TITLE}",
          f"Dialogue: 2,{tc(title_t['start'] + .4)},{tc(title_t['end'] + .3)},Sub,,0,0,0,,{{\\fad(500,500)\\pos({W // 2},{H // 2 + 70})}}మహాభారతం – అరణ్య పర్వం"]
    ev += [f"Dialogue: 1,{tc(a)},{tc(b)},Cap,,0,0,0,,{hl(t)}" for a, b, t in caption_events("full") if not (title_t['start'] - .01 <= a < title_t['end'])]
    ass.write_text(ASS_HDR.format(w=W, h=H, cap=50, al=2, ml=170, mv=64, ts=130, ss=54) + "\n".join(ev) + "\n", encoding="utf-8")
    od = EP / "full_video"; od.mkdir(parents=True, exist_ok=True); out = od / "HKstories-ep3-savitri-full.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(pic), "-i", str(mix), "-filter_complex",
                    f"[0:v]tpad=stop_mode=clone:stop_duration=2,trim=0:{length},vignette=PI/5,{LS.subs_filter(ass)},"
                    f"fade=t=in:st=0:d=0.6,fade=t=out:st={length - 1.4:.2f}:d=1.4,format=yuv420p[v]",
                    "-map", "[v]", "-map", "1:a", "-af", f"apad,atrim=0:{length},afade=t=out:st={length - 1.4:.2f}:d=1.4",
                    "-t", f"{length}", "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-profile:v", "high",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", str(out)], check=True)
    sd = EP / "subtitles"; sd.mkdir(parents=True, exist_ok=True)
    write_srt("full", sd / "HKstories-ep3-savitri-full.te.srt")
    print(f"[full] {out} (mix {mlen:.1f}s)")
    return out


def shorts() -> None:
    S = shots(); od = EP / "shorts"; od.mkdir(parents=True, exist_ok=True)
    for n, P in PARTS.items():
        A = lines_between(*P["lines"]); a0, a1 = A[0]["start"], A[-1]["end"]
        tl = timeline(f"part{n}"); outro_o = tl[1][2]; length = round(json.loads((EP / "reports/narration_check.json").read_text())["segments"][f"part{n}"]["duration"], 3)
        sel = [s for s in S if s["t1"] > a0 + .05 and s["t0"] < a1 - .05]
        ids = [s["id"] for s in sel]; durs = [min(s["t1"], a1) - max(s["t0"], a0) for s in sel]; durs[0] += LEAD
        # trim the first clip's head when the part starts inside it
        dv = WK / f"cv_part{n}"; dv.mkdir(exist_ok=True)
        for k, (s, d) in enumerate(zip(sel, durs)):
            src = WK / "cv" / f"{s['id']}.mp4"; skip = max(0.0, a0 - s["t0"] - (LEAD if k == 0 else 0))
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{skip:.3f}", "-i", str(src), "-t", f"{d + XF:.3f}", "-vf", "tpad=stop_mode=clone:stop_duration=1", "-c:v", "libx264",
                            "-crf", "15", "-pix_fmt", "yuv420p", str(dv / f"{s['id']}.mp4")], check=True)
        pic = chain(ids, durs, dv, WK / f"part{n}_pic.mp4", a1 - a0 + LEAD)
        end_img = SC / ("a62.png" if n == 3 else ("a25.png" if n == 1 else "a46.png"))
        ass = WK / f"part{n}.ass"
        ev = [f"Dialogue: 0,{tc(0)},{tc(length)},Head,,0,0,0,,{TITLE}\\N{{\\fs44\\c&H00FFFFFF&}}{P['head']}",
              f"Dialogue: 0,{tc(0.2)},{tc(5.0)},Tag,,0,0,0,,{{\\fad(300,300)}}AI-generated illustrations · AI voice"]
        ev += [f"Dialogue: 1,{tc(a)},{tc(b)},Cap,,0,0,0,,{hl(t)}" for a, b, t in caption_events(f"part{n}")]
        ass.write_text(ASS_HDR.format(w=VW, h=VH, cap=56, al=8, ml=60, mv=PY + PH + 40, ts=110, ss=50) + "\n".join(ev) + "\n", encoding="utf-8")
        mix = WK / f"cues_part{n}_sound/master.wav"; out = od / f"HKstories-ep3-savitri-part{n}.mp4"
        tail = length - outro_o
        fc = (f"[0:v]tpad=stop_mode=clone:stop_duration=0.6,trim=0:{outro_o:.3f},setpts=PTS-STARTPTS,setsar=1,fps={FPS},settb=1/{FPS}[st];"
              f"[1:v]scale={PW}:{PH}:force_original_aspect_ratio=increase,crop={PW}:{PH},zoompan=z='1+0.0006*on':d={int((tail + 1) * FPS)}:s={PW}x{PH}:fps={FPS},"
              f"eq=brightness=-0.25,trim=0:{tail + 0.5:.3f},setpts=PTS-STARTPTS,setsar=1,format=yuv420p,settb=1/{FPS}[en];[st][en]xfade=transition=fade:duration=0.5:offset={outro_o - .5:.3f}[p];"
              f"color=c=0x0b0b10:s={VW}x{VH}:r={FPS}:d={length}[bg];[bg][p]overlay=0:{PY}:shortest=1,{LS.subs_filter(ass)},"
              f"fade=t=in:st=0:d=0.4,fade=t=out:st={length - 1:.2f}:d=1,format=yuv420p[v]")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(pic), "-i", str(end_img), "-i", str(mix),
                        "-filter_complex", fc, "-map", "[v]", "-map", "2:a", "-af", f"apad,atrim=0:{length},afade=t=out:st={length - 1:.2f}:d=1",
                        "-t", f"{length}", "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-profile:v", "high",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", str(out)], check=True)
        write_srt(f"part{n}", EP / "subtitles" / f"HKstories-ep3-savitri-part{n}.te.srt")
        print(f"[shorts] {out} {length}s")


# ---------------- QC on the exported files ----------------
def qc_file(p: Path, w: int, h: int, expect: float) -> dict:
    pr = ffprobe(p); v = next(s for s in pr["streams"] if s["codec_type"] == "video"); a = next(s for s in pr["streams"] if s["codec_type"] == "audio")
    dur = float(pr["format"]["duration"])
    r = {"file": str(p.relative_to(EP)), "size_mb": round(p.stat().st_size / 1e6, 1), "video": f"{v['codec_name']} {v.get('profile')} {v['width']}x{v['height']} {v['r_frame_rate']} {v['pix_fmt']}",
         "audio": f"{a['codec_name']} {a['sample_rate']} Hz {a['channels']} ch", "duration": round(dur, 3),
         "v_dur": round(float(v.get("duration", dur)), 3), "a_dur": round(float(a.get("duration", dur)), 3)}
    r["av_diff_s"] = round(abs(r["v_dur"] - r["a_dur"]), 3)
    dec = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-f", "null", "-"], capture_output=True, text=True)
    r["decode_errors"] = dec.stderr.strip()[:300]
    bd = subprocess.run(["ffmpeg", "-i", str(p), "-vf", "blackdetect=d=0.5:pix_th=0.06", "-an", "-f", "null", "-"], capture_output=True, text=True).stderr
    r["black_over_0_5s"] = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", bd)
    fz = subprocess.run(["ffmpeg", "-i", str(p), "-vf", "freezedetect=n=0.0008:d=2.5", "-an", "-f", "null", "-"], capture_output=True, text=True).stderr
    r["frozen_over_2_5s"] = re.findall(r"freeze_start: ([\d.]+)", fz)
    ln = subprocess.run(["ffmpeg", "-i", str(p), "-af", "loudnorm=print_format=json", "-vn", "-f", "null", "-"], capture_output=True, text=True).stderr
    j = json.loads(ln[ln.rfind("{"):ln.rfind("}") + 1]); r["lufs"] = float(j["input_i"]); r["true_peak_dbtp"] = float(j["input_tp"])
    r["pass"] = (v["width"], v["height"]) == (w, h) and not r["decode_errors"] and r["av_diff_s"] < .1 and abs(dur - expect) < .2 \
        and r["true_peak_dbtp"] <= -0.5 and not [b for b in r["black_over_0_5s"] if float(b[0]) > 1 and float(b[1]) < dur - 1.6]
    return r


def qc() -> None:
    seg = json.loads((EP / "reports/narration_check.json").read_text())["segments"]
    res = [qc_file(EP / "full_video/HKstories-ep3-savitri-full.mp4", W, H, LN["L50"]["end"] + LEAD + 1.5)]
    res += [qc_file(EP / f"shorts/HKstories-ep3-savitri-part{n}.mp4", VW, VH, seg[f"part{n}"]["duration"]) for n in PARTS]
    cov = {"story_lines": [l["id"] for l in lines_between("L01", "L50")],
           "lines_without_shot": [l["id"] for l in lines_between("L01", "L50") if not any(s["t0"] < l["end"] and s["t1"] > l["start"] for s in shots())],
           "lines_without_caption": [l["id"] for l in TIM["lines"] if not any(abs(a - l["start"]) < .5 or (a <= l["start"] + .5 and b >= l["start"]) for a, b, _ in
                                                                              [(x, y, t) for x, y, t in sum([captions_for(l2) for l2 in TIM["lines"]], [])])],
           "missing_clips": [s["id"] for s in shots() if not (WK / "c16" / f"{s['id']}.mp4").exists()]}
    (EP / "reports/qc.json").write_text(json.dumps({"files": res, "coverage": cov}, indent=1, ensure_ascii=False))
    for r in res:
        print(("PASS " if r["pass"] else "FAIL ") + json.dumps(r, ensure_ascii=False))
    print("[qc] coverage", cov)


STEPS = {"plan": plan, "narr": narr, "cues": cues, "sound": sound, "anim": anim, "clips": clips, "full": full, "shorts": shorts, "qc": qc}

if __name__ == "__main__":
    for st in sys.argv[1:] or ["plan"]:
        STEPS[st]()
