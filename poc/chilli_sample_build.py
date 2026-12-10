"""Chilli Short — animation sample (lines s14 + s15): rigged 2D presenter, narration-first.

The narration already attached to the project is the primary audio (no file argument, no new recording):
  1. find it (accepted takes in audio/, else fullvoice/source.wav + its per-line cut points),
  2. find the spoken phrases (pauses) and align the script's phrases to them,
  3. lengthen three existing pauses (silence inserted; the voice samples are unchanged) so the bite and the
     two drinks happen while nobody speaks — the presenter only lip-syncs while he talks,
  4. anchor every action, label, sound effect and subtitle to the words of the aligned phrases,
  5. Rhubarb mouth shapes on the same narration, closed in the pauses,
  6. produce.py (narration + ducked music + effects + burned subtitles + badge), then a voice-preserving
     master: plain gain to -14 LUFS with true peak <= -1 dBTP.
Read-only towards the project/job. Output: <data root>/poc/chilli-sample/.

  python3 poc/chilli_sample_build.py [project dir]     # default: the active chilli job's project
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))
from studio import config  # noqa: E402
from studio.production import branding, loudness, music, subtitles  # noqa: E402
from studio.production import narration_sync as ns  # noqa: E402
import lipsync  # noqa: E402

SR = 48000
IDS = ["s14", "s15"]
T0, TAIL = 0.3, 0.9                 # narration starts 0.3 s into the clip; 0.9 s ending after the last word
GAPS = {0: 1.45, 1: 1.7, 4: 1.7}    # pause after phrase i -> at least this long (bite, water, milk)
LABELS = {"tip": {"text": "చిట్కా 💡", "color": "#f29e1f"}, "water": {"text": "నీళ్ళు? ✗", "color": "#c0392b"},
          "nomix": {"text": "క్యాప్సైసిన్ నీటిలో కలవదు", "color": "#2f80ed"}, "still": {"text": "మంట తగ్గలేదు ✗", "color": "#c0392b"},
          "milk": {"text": "పాలు తాగండి ✓", "color": "#1f8a5b"}, "better": {"text": "నీళ్ళ కంటే పాలు మేలు ✓", "color": "#1f8a5b"},
          "protein": {"text": "ప్రోటీన్లు సహాయపడొచ్చు (పరిశోధన)", "color": "#7b2cbf"}}


def find_project() -> Path:
    root = config.data_root()
    jobs = sorted((root / "jobs" / "active").glob("*chilli-facts-short*/project"))
    return jobs[-1] if jobs else root / "projects" / "chilli-facts-short"


def plan(c: list[dict]) -> tuple[list[dict], list[tuple[str, float, float]]]:
    """Actions + sound effects from the aligned phrases (clip times)."""
    w = lambda i, word, f=0.0: ns.word_time(c, i, word, f)
    act, sfx = [], []
    A = lambda t, do, **k: act.append({"t": round(t, 3), "do": do, **k})
    X = lambda name, t, vol: sfx.append((name, round(t, 3), vol))
    # P1 "ఇప్పుడు ఆ చిట్కా." — finger up + idea bulb
    A(c[0]["start"] - .1, "tip", dur=1.0); A(w(0, "చిట్కా"), "label:tip"); X("ding", c[0]["start"], .3)
    # pause 1: bite (chomp, chew, swallow) -> burn reaction as he starts P2
    chomp = c[1]["start"] - 1.05
    chew = [round(chomp + .16 * (k + 1), 3) for k in range(4)]
    sw = round(chomp + .8, 3)
    A(chomp, "bite", chew=chew, swallow=sw); A(chomp - .25, "unlabel:tip")
    X("crunch", chomp, 1.0); X("crunch_s", chew[0], .55); X("crunch_s", chew[2], .55); X("swallow", sw, .45)
    A(sw + .05, "burn"); X("fire", sw + .05, .45)
    # P2 "కారం ఎక్కువైతే నీళ్ళు తాగకండి —" — grabs the water anyway
    tg = w(1, "నీళ్ళు") - .3
    A(tg, "grab", which="water"); A(w(1, "నీళ్ళు"), "label:water"); X("tink", tg + .45, .3)
    # pause 2: drinks the water (raise, tilt, 3 gulps, put down)
    td, dd = c[1]["end"] - .05, 1.8
    gl = [round(td + .62 + .3 * k, 3) for k in range(3)]
    A(td, "drink", which="water", dur=dd, gulps=gl); [X("gulp", g, .38) for g in gl]; X("tink", td + dd - .05, .35)
    # P3 "క్యాప్సైసిన్ నీటిలో కలవదు," — tongue close-up: water runs over, capsaicin stays
    A(c[2]["start"] - .2, "unlabel:water"); A(c[2]["start"] - .15, "bubbleOn"); X("whoosh", c[2]["start"] - .15, .2)
    A(c[2]["start"], "wash", dur=c[3]["start"] - c[2]["start"] + .3); A(w(2, "క్యాప్సైసిన్"), "label:nomix")
    A(w(2, "నీటిలో"), "point", dur=.9)
    # P4 "అందుకే నీళ్ళు మంటను పెద్దగా తగ్గించవు." — still burning: sweat, fanning, head shake
    A(c[3]["start"] - .1, "unlabel:nomix"); A(c[3]["start"], "stillHot"); A(c[3]["start"], "sweat"); X("sizzle", c[3]["start"], .3)
    A(w(3, "నీళ్ళు"), "fan", dur=max(.6, w(3, "తగ్గించవు") - w(3, "నీళ్ళు") - .1)); A(w(3, "మంటను"), "label:still")
    A(w(3, "తగ్గించవు"), "no")
    # P5 "బదులుగా పాలు తాగండి." — picks up the milk and shows it
    tm = c[4]["start"] - .25
    A(tm - .1, "unlabel:still"); A(tm, "grab", which="milk"); X("tink", tm + .45, .3)
    A(w(4, "పాలు") - .1, "show"); A(w(4, "పాలు"), "label:milk")
    # pause 3: drinks the milk (milk moustache)
    td2 = c[4]["end"] - .05
    gl2 = [round(td2 + .62 + .3 * k, 3) for k in range(3)]
    A(td2, "drink", which="milk", dur=dd, gulps=gl2); [X("gulp", g, .38) for g in gl2]; X("tink", td2 + dd - .05, .35)
    # P6 "పరిశోధనల్లో నీళ్ళ కంటే పాలు మంటను బాగా తగ్గించాయి —" — proteins carry capsaicin away, calms down
    A(c[5]["start"] - .1, "unlabel:milk"); A(c[5]["start"], "carry", dur=2.2); A(w(5, "పరిశోధనల్లో"), "credit")
    A(c[5]["start"] + .2, "calm", dur=max(1.0, w(5, "తగ్గించాయి") - c[5]["start"] - .2)); X("sparkle", w(5, "తగ్గించాయి"), .3)
    A(w(5, "నీళ్ళ"), "label:better"); A(w(5, "మంటను"), "wipe"); A(w(5, "తగ్గించాయి"), "nod")
    # P7 "పాలలోని ప్రోటీన్లు సహాయపడొచ్చని శాస్త్రవేత్తలు అనుకుంటున్నారు." — points at proteins, thinks, thumbs up
    A(w(6, "ప్రోటీన్లు") - .3, "unlabel:better"); A(w(6, "ప్రోటీన్లు"), "label:protein"); A(w(6, "ప్రోటీన్లు") - .1, "point", dur=1.0)
    A(w(6, "శాస్త్రవేత్తలు"), "think", dur=max(.8, c[6]["end"] - w(6, "శాస్త్రవేత్తలు") - .45)); A(c[6]["end"] - .2, "thumb"); X("pop", c[6]["end"] - .1, .35)
    for a in act:
        if a["do"].startswith("label:"):
            X("pop_s", a["t"], .15)
    return sorted(act, key=lambda a: a["t"]), sorted(sfx, key=lambda s: s[1])


# ---------- generated sound effects and music (no third-party audio) ----------
def tone(f0, f1, sec, decay=8.0, vol=.5):
    t = np.arange(int(sec * SR)) / SR
    return vol * np.sin(2 * np.pi * np.cumsum(np.linspace(f0, f1, t.size)) / SR) * np.exp(-decay * t)


def sfx_bank() -> dict:
    rng = np.random.default_rng(11)

    def crunch(n_burst, vol):
        x = np.zeros(int(.35 * SR))
        for i in range(n_burst):
            s = int(i * .045 * SR); n = rng.standard_normal(int(.03 * SR)) * np.exp(-np.linspace(0, 6, int(.03 * SR)))
            x[s:s + n.size] += n * vol
        return x
    sizzle = rng.standard_normal(int(.8 * SR)) * .12 * np.exp(-np.linspace(0, 3, int(.8 * SR)))
    sizzle = np.convolve(sizzle, [1, -1], "same")                       # brighter noise
    return {"crunch": crunch(6, .5), "crunch_s": crunch(3, .3), "fire": music.whoosh(1.0), "whoosh": music.whoosh(.6),
            "gulp": tone(320, 140, .22, 14, .7) + tone(160, 90, .22, 18, .4), "swallow": tone(260, 120, .25, 12, .5),
            "tink": tone(2600, 2600, .35, 18, .25) + tone(3900, 3900, .35, 22, .1), "ding": tone(1318, 1318, .6, 6, .22),
            "sizzle": sizzle, "sparkle": sum(tone(f, f, .5, 7, .18) for f in (1568, 2093, 2637)),
            "pop": tone(800, 300, .18, 20, .5), "pop_s": tone(900, 500, .12, 25, .35)}


def playful_loop(seconds: float) -> np.ndarray:
    """Light pizzicato-style loop (I-V-vi-IV in C, 112 bpm) — generated, no third-party music."""
    beat = 60 / 112
    chords = [[261.6, 329.6, 392.0], [196.0, 246.9, 293.7], [220.0, 261.6, 329.6], [174.6, 220.0, 261.6]]
    n = int(seconds * SR); out = np.zeros((n, 2)); k = 0
    while k * beat / 2 < seconds:
        ch = chords[(k // 8) % 4]; f = ch[k % 3] * (2 if k % 4 == 3 else 1)
        s = int(k * beat / 2 * SR); note = tone(f, f, .35, 9, .16) + tone(f * 2, f * 2, .35, 14, .04)
        e = min(n, s + note.size); pan = .35 if k % 2 else -.35
        out[s:e, 0] += note[:e - s] * (1 - pan); out[s:e, 1] += note[:e - s] * (1 + pan)
        if k % 4 == 0:
            b = tone(ch[0] / 2, ch[0] / 2, .5, 4, .2); e = min(n, s + b.size); out[s:e] += b[:e - s, None]
        k += 1
    return (out / max(1e-6, np.abs(out).max()) * .7).astype(np.float32)


def main() -> None:
    pdir = Path(sys.argv[1]) if len(sys.argv) > 1 else find_project()
    out = config.data_root() / "poc" / "chilli-sample"
    if out.exists():
        shutil.rmtree(out)
    for d in ("audio", "clips", "sfx", "music", "subs", "branding"):
        (out / d).mkdir(parents=True, exist_ok=True)
    sb = json.loads((pdir / "storyboard.json").read_text(encoding="utf-8"))
    scenes = {s["id"]: s for s in sb["scenes"]}
    narr = ns.project_narration(pdir, IDS)                       # the project's own narration
    x, sr, _ = ns.load_lines(narr, IDS)
    phr = [p for i in IDS for p in ns.phrases(scenes[i]["narration"])]
    segs = ns.speech_segments(x, sr)
    al = ns.align(phr, segs)
    x2, al2, inserted = ns.insert_pauses(x, sr, al, GAPS)
    ns.write_wav(out / "audio/narration.wav", x2, sr)
    c = ns.shift(al2, T0)
    dur = round(c[-1]["end"] + TAIL, 2)

    t = time.time()
    mouth = ns.clean_mouth(lipsync.mouth_cues(out / "audio/narration.wav", offset=T0), c)
    lip_s = time.time() - t
    actions, sfx = plan(c)
    speech = [[p["start"], p["end"]] for p in c]
    credit = scenes["s15"].get("visual", {}).get("vars", {}).get("source", "")
    (out / "timing.json").write_text(json.dumps({"narration": narr, "phrases": c, "inserted_pauses": inserted, "actions": actions,
                                                 "sfx": sfx, "duration": dur}, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "vars.json").write_text(json.dumps({"mouth": json.dumps(mouth), "actions": json.dumps(actions, ensure_ascii=False),
                                               "labels": json.dumps(LABELS, ensure_ascii=False), "speech": json.dumps(speech),
                                               "credit": credit}, ensure_ascii=False), encoding="utf-8")
    t = time.time()
    subprocess.run(["node", str(REPO / "scripts/hf_render.mjs"), "presenter2d", "--format", "shorts", "--duration", str(dur),
                    "--vars", str(out / "vars.json"), "-o", str(out / "clips/sample.mp4")], check=True, cwd=REPO)
    render_s = time.time() - t

    for name, y in sfx_bank().items():
        music.write(out / "sfx" / f"{name}.wav", np.asarray(y, dtype=np.float32), "sfx")
    music.write(out / "music/loop.wav", playful_loop(dur + 2), "music", mood="playful", seconds=dur + 2)
    emph = [e for i in IDS for e in scenes[i].get("emphasis", [])] + ["కలవదు", "ప్రోటీన్లు"]
    subs = subtitles.write_all(ns.subtitle_cues(c, emph), out / "subs" / "sample.te")
    branding.badge("HKstories", out / "branding/logo.png")
    burn_t = next(a["t"] for a in actions if a["do"] == "burn") + .9
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{burn_t:.2f}", "-i", str(out / "clips/sample.mp4"), "-frames:v", "1",
                    str(out / "clips/thumb.png")], check=True)
    project = {"title": "Chilli — animation sample (s14+s15)", "slug": "chilli-animation-sample", "type": "facts-short",
               "format": "shorts", "language": "te", "style": "shorts", "fit": "cover", "output_dir": str(out / "render"),
               "intro": {"enabled": False}, "outro": {"enabled": False}, "transition": "fade", "transition_duration": 0.5,
               "scene_padding": 0.0, "narration_fit": "video", "narration_tail": 0.0,
               "scenes": [{"video": "clips/sample.mp4", "narration": "audio/narration.wav", "duration": dur, "narration_delay": T0}],
               "subtitles": {"mode": "srt", "srt": str(Path(subs["burn_srt"]).relative_to(out)), "language": "te", "burn": True, "style": "shorts"},
               "music": {"file": "music/loop.wav", "volume": 0.24, "duck": True, "fade_in": 0.4, "fade_out": 0.9},
               "sfx": [f"sfx/{n}.wav@{at:.2f}:{vol}" for n, at, vol in sfx], "fade": 0,
               "logo": "branding/logo.png", "logo_pos": "tl", "logo_width": 0.24,
               "thumbnail": {"title": "పాలు vs నీళ్ళు", "subtitle": "కారం మంట", "image": "clips/thumb.png"}}
    (out / "project.json").write_text(json.dumps(project, ensure_ascii=False, indent=2), encoding="utf-8")
    t = time.time()
    subprocess.run([sys.executable, str(REPO / "scripts/produce.py"), str(out / "project.json")], check=True, cwd=REPO)
    produce_s = time.time() - t
    final = out / "render" / "chilli-animation-sample.mp4"
    tmp = final.with_name("mastered.mp4")
    lv = loudness.master(final, out / "render" / "work" / "mixed.mp4", tmp)
    tmp.replace(final)
    print(json.dumps({"project": str(pdir), "narration": narr["kind"], "clip_s": dur, "phrases": len(c), "segments": len(segs),
                      "inserted_pauses_s": round(sum(a for _, a in inserted), 2), "mouth_cues": len(mouth),
                      "lipsync_s": round(lip_s, 1), "animation_render_s": round(render_s, 1), "produce_s": round(produce_s, 1),
                      "loudness": lv}, ensure_ascii=False))


if __name__ == "__main__":
    main()
