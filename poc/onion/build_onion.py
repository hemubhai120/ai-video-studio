#!/usr/bin/env python3
"""HKstories Short: why onions make you cry — one continuous 3D animation (templates/hyperframes/onion3d)
timed word-by-word to the user's voiceover.

  python3 poc/onion/build_onion.py --project <data>/projects/onion-tears-short --voice recordings/full-1/source.wav
          [--spans spans.json] [--snapshot 2,10,20] [--draft] [--out output/HKstories-onion-tears.mp4]

Steps: line spans (spans.json: [[start, end], ...] per script line, from Whisper chunk review)
-> word cues (characters spread over the voiced parts of each line) -> HyperFrames render (Three.js)
-> audio (voice + soft pad ducked + small SFX on the actions) -> captions (exact script text, ASS, complex
shaping) -> HKstories brand -> master (-14 LUFS, -1 dBTP) -> SRT, thumbnail, report.
Nothing here is uploaded or published.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from lib.studio import subs_filter, srt_time  # noqa: E402
from studio.production import loudness, music  # noqa: E402

SR = 48000
LINES = [
    "ఆగండి ఆగండి! స్క్రోల్ చేయకండి… ఈరోజు మీ వంటింట్లోనే దాక్కున్న ఒక మిస్టరీతో వచ్చేశాను!",
    "ఉల్లిపాయ కోస్తుంటే కళ్ళలో నీళ్ళు ఎందుకు వస్తాయి? మీరు బాధపడి కాదు… ఉల్లిపాయ ఒక గ్యాస్ వదులుతుంది!",
    "ఉల్లిపాయ కణాల్లో కొన్ని రసాయనాలు, ఎంజైమ్‌లు విడివిడిగా ఉంటాయి.",
    "కత్తి తగలగానే కణాలు పగిలి, అవన్నీ కలిసిపోతాయి.",
    "అప్పుడు ఒక ప్రత్యేక ఎంజైమ్ ఒక ఘాటైన గ్యాస్‌ను తయారు చేస్తుంది — ప్రొపేన్‌థియల్ ఎస్-ఆక్సైడ్.",
    "ఆ గ్యాస్ గాల్లో తేలి మీ కళ్ళకు చేరుతుంది. కంటిలోని నరాలు దాన్ని ప్రమాదం అని గుర్తిస్తాయి.",
    "వెంటనే కన్నీటి గ్రంథులకు సిగ్నల్ వెళ్తుంది — \"కడిగేయండి!\" అందుకే కన్నీళ్ళు.",
    "ఈ ఎంజైమ్‌ను 2002లో జపాన్ శాస్త్రవేత్తలు కనిపెట్టారు. దానికి 2013లో \"ఇగ్ నోబెల్\" అనే సరదా బహుమతి కూడా వచ్చింది!",
    "ఇప్పుడు ఒక ట్విస్ట్! ఫ్రిజ్‌లో పెట్టిన ఉల్లిపాయ కోస్తే కన్నీళ్ళు రావు అని చాలామంది అంటారు కదా?",
    "2025లో అమెరికాలోని కార్నెల్ యూనివర్సిటీ శాస్త్రవేత్తలు హై-స్పీడ్ కెమెరాలతో చూశారు — చల్లని ఉల్లిపాయ నుండి తుంపర్లు ఇంకా ఎక్కువే ఎగిరాయి!",
    "అసలు చిట్కా ఇదే — మొద్దు కత్తి ఉల్లిపాయను నొక్కి రసాన్ని బలంగా చిమ్మిస్తుంది. పదునైన కత్తితో, నెమ్మదిగా కోయండి.",
    "మన దేశంలో అత్యధికంగా ఉల్లి పండించే రాష్ట్రం మహారాష్ట్ర. నాసిక్ దగ్గరి లాసల్‌గావ్‌ను ఆసియాలోనే అతిపెద్ద ఉల్లి మార్కెట్ అంటారు.",
    "మీరు ఉల్లిపాయ కోసేటప్పుడు ఏ ట్రిక్ వాడతారు? కామెంట్‌లో చెప్పండి. ఇలాంటి ఫ్యాక్ట్స్ కోసం HKstories ని ఫాలో అవ్వండి!",
]
CLAIMS = [[], ["C1"], ["C1"], ["C1"], ["C1"], ["C2"], ["C2"], ["C3"], ["C4"], ["C4"], ["C4"], ["C5", "C6"], []]
# cue name -> (line index 1-based, word prefix in that line); the action starts on that word
CUES = {
    "stop": (1, "ఆగండి"), "mystery": (1, "మిస్టరీతో"),
    "cut2": (2, "కోస్తుంటే"), "eyes2": (2, "కళ్ళలో"), "tears2": (2, "నీళ్ళు"), "sad": (2, "బాధపడి"), "gas2": (2, "గ్యాస్"),
    "chem": (3, "రసాయనాలు"), "enz": (3, "ఎంజైమ్‌లు"), "sep": (3, "విడివిడిగా"),
    "knife4": (4, "కత్తి"), "burst": (4, "పగిలి"), "mix": (4, "కలిసిపోతాయి"),
    "special": (5, "ప్రత్యేక"), "gas5": (5, "గ్యాస్‌ను"), "name": (5, "ప్రొపేన్‌థియల్"),
    "eye": (6, "కళ్ళకు"), "nerve": (6, "నరాలు"), "danger": (6, "ప్రమాదం"),
    "signal": (7, "సిగ్నల్"), "wash": (7, "\"కడిగేయండి"), "tears": (7, "కన్నీళ్ళు"),
    "y2002": (8, "2002లో"), "japan": (8, "జపాన్"), "y2013": (8, "2013లో"), "ig": (8, "\"ఇగ్"),
    "twist": (9, "ట్విస్ట్"), "fridge": (9, "ఫ్రిజ్‌లో"), "many": (9, "చాలామంది"),
    "cornell": (10, "కార్నెల్"), "camera": (10, "హై-స్పీడ్"), "cold": (10, "చల్లని"), "more": (10, "ఎక్కువే"),
    "tip": (11, "చిట్కా"), "blunt": (11, "మొద్దు"), "press": (11, "నొక్కి"), "spray": (11, "చిమ్మిస్తుంది"),
    "sharp": (11, "పదునైన"), "slow": (11, "నెమ్మదిగా"),
    "india": (12, "దేశంలో"), "mh": (12, "మహారాష్ట్ర"), "lasal": (12, "లాసల్‌గావ్‌ను"), "asia": (12, "ఆసియాలోనే"),
    "comment": (13, "కామెంట్‌లో"), "follow": (13, "HKstories"),
}
# SFX on actions: cue -> (kind, gain)
SFX = {"cut2": ("chop", .5), "burst": ("pop", .35), "knife4": ("swish", .35), "special": ("ding", .25), "danger": ("alert", .22),
       "signal": ("zip", .22), "tears": ("drip", .3), "ig": ("ding", .3), "fridge": ("swish", .25), "camera": ("click", .3),
       "press": ("squish", .4), "spray": ("pop", .4), "slow": ("chop", .3), "mh": ("ding", .2), "lasal": ("pop", .25), "mystery": ("ding", .2)}


def voiced(wav: Path, a: float, b: float) -> list[tuple[float, float]]:
    """Voiced intervals in [a, b] (silences >= 0.12 s at -38 dB removed)."""
    r = subprocess.run(["ffmpeg", "-nostdin", "-i", str(wav), "-af", "silencedetect=n=-38dB:d=0.12", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    sil, s0 = [], None
    for l in r.splitlines():
        if "silence_start" in l: s0 = float(l.split("silence_start:")[1])
        if "silence_end" in l and s0 is not None: sil.append((s0, float(l.split("silence_end:")[1].split("|")[0]))); s0 = None
    out, cur = [], a
    for s, e in sil:
        if e <= a or s >= b: continue
        if s > cur: out.append((cur, min(s, b)))
        cur = max(cur, e)
    if cur < b: out.append((cur, b))
    return [x for x in out if x[1] - x[0] > .05] or [(a, b)]


def weight(w: str) -> float:
    w = re.sub(r"[^\wఀ-౿]", "", w)
    return max(1.0, len(re.sub(r"[ా-్ౕౖ‌]", "", w)) + .35 * len(w)) if w else .5


def word_times(text: str, spans: list[tuple[float, float]]) -> list[tuple[str, float]]:
    words = text.split(); ws = np.array([weight(w) for w in words]); tot = sum(e - s for s, e in spans)
    pos = np.concatenate([[0], np.cumsum(ws)[:-1]]) / ws.sum() * tot
    def at(x):
        for s, e in spans:
            if x <= e - s: return s + x
            x -= e - s
        return spans[-1][1]
    return [(w, round(float(at(p)), 3)) for w, p in zip(words, pos)]


def synth(kind: str) -> np.ndarray:
    n = int(SR * .5); t = np.arange(n) / SR; rng = np.random.default_rng(abs(hash(kind)) % 2**32)
    lp = lambda x, k: np.convolve(x, np.ones(k) / k, "same")
    if kind == "chop": y = lp(rng.standard_normal(n), 6) * np.exp(-t * 60) + np.sin(2 * np.pi * 120 * t) * np.exp(-t * 25) * .8
    elif kind == "pop": y = np.sin(2 * np.pi * (500 - 300 * t) * t) * np.exp(-t * 30) + lp(rng.standard_normal(n), 3) * np.exp(-t * 80) * .4
    elif kind == "swish": y = lp(rng.standard_normal(n), 12) * np.sin(np.pi * np.clip(t / .35, 0, 1)) * .8
    elif kind == "ding": y = (np.sin(2 * np.pi * 1320 * t) + .5 * np.sin(2 * np.pi * 1980 * t)) * np.exp(-t * 7) * .5
    elif kind == "alert": y = np.sign(np.sin(2 * np.pi * 660 * t)) * .25 * (t < .12) + np.sign(np.sin(2 * np.pi * 660 * t)) * .25 * ((t > .18) & (t < .3))
    elif kind == "zip": y = np.sin(2 * np.pi * (400 + 2400 * t) * t) * np.exp(-t * 5) * .4
    elif kind == "drip": y = np.sin(2 * np.pi * (900 + 1800 * t) * t) * np.exp(-t * 25)
    elif kind == "click": y = lp(rng.standard_normal(n), 2) * np.exp(-t * 200) + lp(rng.standard_normal(n), 2) * np.exp(-np.clip(t - .08, 0, 9) * 200) * (t > .08)
    else: y = lp(rng.standard_normal(n), 30) * np.exp(-t * 12)  # squish
    y = lp(y, 2); return (y / (np.abs(y).max() + 1e-9)).astype(np.float64)


def read_wav48(path: Path) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)


def build_audio(voice: np.ndarray, dur: float, cues: dict, line_spans, out: Path) -> dict:
    n = int(dur * SR); v = np.zeros(n); v[:min(n, len(voice))] = voice[:n]
    bed = music.ambient(dur, "ocean", seed=11, wash=False)[:n].mean(axis=1) * .55
    fx = np.zeros(n)
    for k, (kind, g) in SFX.items():
        if k in cues:
            s = synth(kind) * g; i = int(cues[k] * SR); j = min(n, i + len(s)); fx[i:j] += s[:j - i]
    # duck bed under speech (envelope), keep background >= 22 dB under the voice
    env = np.sqrt(np.convolve(v ** 2, np.ones(4800) / 4800, "same")) + 1e-6
    sp = np.zeros(n)
    for a, b in line_spans: sp[int(a * SR):int(b * SR)] = 1
    sp = np.convolve(sp, np.ones(9600) / 9600, "same")
    back = bed * (1 - .82 * sp) + fx * (1 - .45 * sp)
    benv = np.sqrt(np.convolve(back ** 2, np.ones(4800) / 4800, "same")) + 1e-6
    g = np.where(sp > .5, np.minimum(1, 10 ** (-22 / 20) * env / benv), 1)
    g = np.convolve(g, np.ones(2400) / 2400, "same")
    mix = v + back * g
    fade = np.clip((dur - np.arange(n) / SR) / 1.2, 0, 1); mix *= fade
    st = np.stack([mix, mix], 1).astype(np.float32)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", str(out)], input=st.tobytes(), check=True)
    vs = np.sqrt(np.mean(v[sp > .9] ** 2)); bs = np.sqrt(np.mean((back * g)[sp > .9] ** 2)) + 1e-9
    return {"voice_to_background_db": round(20 * np.log10(vs / bs), 1)}


def ass(lines_t, out: Path, W=1080, H=1920):
    hdr = f"""[Script Info]\nScriptType: v4.00+\nPlayResX: {W}\nPlayResY: {H}\nWrapStyle: 0\n\n[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Noto Sans Telugu,58,&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,3,4,0,2,70,70,300,1
Style: Brand,Noto Sans,40,&H0066D1FF,&H0066D1FF,&H00000000,&H8C000000,-1,0,0,0,100,100,0,0,3,10,0,9,40,40,56,1

[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"""
    t = lambda x: f"{int(x // 3600)}:{int(x % 3600 // 60):02d}:{x % 60:05.2f}"
    ev = [f"Dialogue: 0,{t(0)},{t(lines_t[-1][1] + 5)},Brand,,0,0,0,,HKstories"]
    for a, b, text in lines_t:
        ev.append(f"Dialogue: 1,{t(a)},{t(b)},Cap,,0,0,0,,{text}")
    out.write_text(hdr + "\n".join(ev) + "\n", encoding="utf-8")


def caption_chunks(words: list[tuple[str, float]], end: float, maxc=34):
    """Split a line into caption pieces of <= maxc characters (2 rows max at 58 px), timed by the word cues."""
    out, cur, st = [], [], None
    for i, (w, ti) in enumerate(words):
        if cur and len(" ".join(cur + [w])) > maxc:
            out.append([st, ti, " ".join(cur)]); cur, st = [], None
        if st is None: st = ti
        cur.append(w)
    if cur: out.append([st, end, " ".join(cur)])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True); ap.add_argument("--voice", required=True); ap.add_argument("--spans", required=True)
    ap.add_argument("--snapshot"); ap.add_argument("--draft", action="store_true"); ap.add_argument("--out", default="output/HKstories-onion-tears.mp4")
    a = ap.parse_args()
    P = Path(a.project); wav = P / a.voice; out = ROOT / a.out; work = out.parent / (out.stem + "_work"); work.mkdir(parents=True, exist_ok=True)
    spans = json.loads((P / a.spans).read_text())
    assert len(spans) == len(LINES)
    vdur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(wav)], capture_output=True, text=True).stdout)
    D = round(vdur + 2.2, 2)
    cues, wt = {}, []
    for i, ((s, e), text) in enumerate(zip(spans, LINES), 1):
        cues[f"l{i}"] = s; cues[f"e{i}"] = e
        wt.append(word_times(text, voiced(wav, s, e)))
    for k, (li, pref) in CUES.items():
        hit = [t for w, t in wt[li - 1] if w.startswith(pref)]
        if not hit: raise SystemExit(f"cue {k}: word {pref!r} not in line {li}")
        cues[k] = hit[0]
    caps = []
    for i, (s, e) in enumerate(spans):
        nxt = spans[i + 1][0] - .05 if i + 1 < len(spans) else e + 1.5
        caps += caption_chunks(wt[i], min(e + .35, nxt))
    for i in range(len(caps) - 1): caps[i][1] = min(caps[i][1], caps[i + 1][0])
    (work / "cues.json").write_text(json.dumps({"cues": cues, "words": wt}, ensure_ascii=False, indent=1), encoding="utf-8")
    vars_ = {"cues": json.dumps(cues), "labels": (P / "labels.json").read_text(encoding="utf-8"),
             "india": str(P / "maps/india_light.svg"), "state": str(P / "maps/mh_orange.svg"), "geo": (P / "maps/india/india.json").read_text()}
    vf = work / "vars.json"; vf.write_text(json.dumps(vars_, ensure_ascii=False), encoding="utf-8")
    hf = ["node", str(ROOT / "scripts/hf_render.mjs"), "onion3d", "--format", "shorts", "--duration", str(D), "--vars", str(vf)]
    if a.snapshot:
        subprocess.run(hf + ["--snapshot", a.snapshot], check=True); return
    anim = work / "anim.mp4"
    subprocess.run(hf + ["-o", str(anim), "--quality", "draft" if a.draft else "delivery"], check=True)
    mixw = work / "mix.wav"
    stats = build_audio(read_wav48(wav), D, cues, spans, mixw)
    sub = work / "caps.ass"; ass(caps, sub)
    burned = work / "burned.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(anim), "-vf", subs_filter(sub) + ",format=yuv420p", "-c:v", "libx264", "-preset", "medium",
                    "-crf", "18", "-profile:v", "high", "-r", "30", "-an", str(burned)], check=True)
    m = loudness.master(burned, mixw, out)
    srt = out.with_suffix(".srt")
    srt.write_text("\n".join(f"{i}\n{srt_time(s)} --> {srt_time(e)}\n{t}\n" for i, (s, e, t) in enumerate(caps, 1)), encoding="utf-8")
    thumb = out.with_name(out.stem + "_thumbnail.jpg")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(cues["tears"] + 1.0), "-i", str(anim), "-frames:v", "1", "-q:v", "3", str(thumb)], check=True)
    rep = {"video": str(out), "duration": D, "loudness": m, **stats, "lines": [{"text": t, "start": s, "end": e, "claims": c} for t, (s, e), c in zip(LINES, spans, CLAIMS)],
           "cues": cues, "visuals": "procedural 3D animation (Three.js, templates/hyperframes/onion3d); illustrative, not real footage",
           "voice": "user-supplied voiceover file", "map_data": "Natural Earth v5.1.2 (public domain)"}
    out.with_suffix(".json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"out": str(out), "lufs": m.get("lufs"), "tp": m.get("true_peak"), **stats}))


if __name__ == "__main__":
    main()
