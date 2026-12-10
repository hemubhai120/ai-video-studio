"""Chilli Short — animation sample (lines s14 + s15): rigged 2D presenter, narration-first.

The narration already attached to the project is the primary audio (no file argument, no new recording):
  1. find it (accepted takes in audio/, else fullvoice/source.wav + its per-line cut points),
  2. find the spoken phrases (pauses) and align the script's phrases to them,
  3. keep the recording's own timing (GAPS can lengthen pauses, off by default); actions that use the mouth
     (bite, drinks) take over the mouth from the lip-sync, the narration continues as voice-over,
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
T0, TAIL = 4.2, 3.7                 # cold open (bite) before the narration; relaxed ending after the last word
GAPS: dict[int, float] = {}         # optional: lengthen the pause after phrase i (off: the recording's own timing)
LABELS = {"tip": {"text": "చిట్కా 💡", "color": "#f29e1f"}, "water": {"text": "నీళ్ళు? ✗", "color": "#c0392b"},
          "nomix": {"text": "క్యాప్సైసిన్ నీటిలో కలవదు", "color": "#2f80ed"}, "still": {"text": "మంట తగ్గలేదు ✗", "color": "#c0392b"},
          "milk": {"text": "పాలు తాగండి ✓", "color": "#1f8a5b"}, "better": {"text": "నీళ్ళ కంటే పాలు మేలు ✓", "color": "#1f8a5b"},
          "protein": {"text": "ప్రోటీన్లు సహాయపడొచ్చు (పరిశోధన)", "color": "#7b2cbf"}}


def find_project() -> Path:
    root = config.data_root()
    jobs = sorted((root / "jobs" / "active").glob("*chilli-facts-short*/project"))
    return jobs[-1] if jobs else root / "projects" / "chilli-facts-short"


def plan(c: list[dict], opening: bool = True, ending: bool = True) -> tuple[list[dict], list[tuple[str, float, float]]]:
    """Actions + sound effects (clip times). Cold open without narration, then everything on the recording's
    own timing. Every action records what its time is based on ("src"):
      open    - cold open before the narration (no speech to match; fixed by design)
      phrase  - a phrase start/end measured from the narration waveform (verified)
      word:X  - a word inside a phrase, placed by letter position (ESTIMATED, about +-0.2 s)
      after:Y - follows the end of another action
    Arms move only for these actions; every effect sits on its action's frame."""
    act, sfx = [], []

    def w(i, word):
        return ns.word_time(c, i, word), f"word:{word}"

    def A(t, do, src="phrase", **k):
        if isinstance(t, tuple):
            t, src = t
        act.append({"t": round(t, 3), "do": do, "src": src, **k})

    X = lambda name, t, vol: sfx.append((name, round(t, 3), vol))
    sh = lambda tw, d: (tw[0] + d, tw[1])
    # cold open (before the narration): pick up a red chilli, hold it up to the viewer, bite, chew, swallow, react
    # (opening=False / ending=False: the same plan used inside the full video, which has its own opening and end)
    if opening:
        cold_open(A, X, pant_until=c[1]["end"] - .6)
    # P1 "ఇప్పుడు ఆ చిట్కా." — still burning; the tip is shown as an icon + label, no hand gesture
    A(c[0]["start"] - .1, "tip", dur=1.0); A(w(0, "చిట్కా"), "label:tip")
    # P2 "కారం ఎక్కువైతే నీళ్ళు తాగకండి —" — reaches for the water anyway (water: quick gulps, clear blue glass)
    tg = max(w(1, "నీళ్ళు")[0] - .2, c[0]["start"] + 1.4)
    A((tg, "word:నీళ్ళు"), "grab", which="water"); A(tg - .1, "unlabel:tip", "word:నీళ్ళు"); A(w(1, "నీళ్ళు"), "label:water")
    td, dd = c[1]["end"] - .25, 1.95
    gl = [round(td + .75 + .28 * k, 3) for k in range(3)]
    # sound only on gulps that stay audible in the final mix (measured: the later gulps and a glass set-down
    # were masked by the voice, so they are silent; every gulp is still visible)
    A(td, "drink", which="water", dur=dd, gulps=gl); X("gulp", gl[0], .5)
    # P3 "క్యాప్సైసిన్ నీటిలో కలవదు," — the close-up opens beside him: water runs past, capsaicin stays
    A(c[2]["start"] - .35, "unlabel:water"); A(c[2]["start"] - .3, "bubbleOn"); A(c[2]["start"] - .1, "zoomBubble", dur=c[2]["end"] - c[2]["start"] + .2)
    A(c[2]["start"] - .1, "wash", dur=c[3]["start"] - c[2]["start"] + .4); A(w(2, "క్యాప్సైసిన్"), "label:nomix")
    # P4 "అందుకే నీళ్ళు మంటను పెద్దగా తగ్గించవు." — still hot: panting, sweat, wipes his forehead, shakes his head
    A(c[3]["start"] - .1, "unlabel:nomix"); A(c[3]["start"], "stillHot")
    A(c[3]["start"] + .1, "pant", dur=c[3]["end"] - c[3]["start"]); A(sh(w(3, "మంటను"), -.2), "brow")
    A(w(3, "మంటను"), "label:still"); A(w(3, "తగ్గించవు"), "no")
    # P5 "బదులుగా పాలు తాగండి." — picks up the milk (lifted into view), drinks slowly (eyes closed, flames shrink), milk moustache
    tm = c[4]["start"] - .1
    A(tm - .1, "unlabel:still"); A(tm, "grab", which="milk"); A(w(4, "పాలు"), "label:milk")
    t_dr = w(4, "తాగండి")
    td2, dd2 = max(tm + .9, t_dr[0]), 2.3
    gl2 = [round(td2 + .9 + .6 * k, 3) for k in range(2)]
    A((td2, t_dr[1] if td2 == t_dr[0] else "after:grab"), "drink", which="milk", dur=dd2, gulps=gl2); X("gulp", gl2[0], .5)
    # P6 "పరిశోధనల్లో ... తగ్గించాయి —" — close-up: proteins latch on to capsaicin, then carry it away; he calms down
    A(c[5]["start"] - .1, "unlabel:milk"); A(c[5]["start"] - .1, "zoomBubble", dur=c[5]["end"] - c[5]["start"] - .2)
    A(c[5]["start"], "bind", dur=1.4); A(c[5]["start"] + 1.35, "carry", dur=1.6)
    A(w(5, "పరిశోధనల్లో"), "credit"); A(w(5, "నీళ్ళ"), "label:better")
    tc = max(c[5]["start"] + .3, td2 + dd2 + .05)        # the milk drink already starts the calming; full calm after it
    A((tc, "after:drink"), "calm", dur=max(1.0, w(5, "తగ్గించాయి")[0] - tc)); A(w(5, "తగ్గించాయి"), "nod")
    # P7 "పాలలోని ప్రోటీన్లు ... అనుకుంటున్నారు." — close-up closes, he relaxes, glances at the empty glass, back to the viewer, thumbs up
    A(c[6]["start"] + .6, "bubbleOff")
    A(c[6]["start"], "relax"); A(c[6]["start"], "look", x=.85, y=.65, dur=.35); A(sh(w(6, "ప్రోటీన్లు"), .2), "look", x=0, y=0, dur=.35)
    A(sh(w(6, "ప్రోటీన్లు"), -.3), "unlabel:better"); A(w(6, "ప్రోటీన్లు"), "label:protein"); A(w(6, "శాస్త్రవేత్తలు"), "nod")
    if ending:
        A(c[6]["end"] - .1, "thumb")
        A(c[6]["end"] + 1.2, "endcard", "after:thumb")      # short HKstories end card after the thumbs-up has been held
    return sorted(act, key=lambda a: a["t"]), sorted(sfx, key=lambda s: s[1])


def cold_open(A, X, pant_until: float) -> float:
    """Pick up a red chilli, hold it up to the viewer, bite, chew, swallow, react. Returns the burn time."""
    A(.35, "pick", "open"); A(1.95, "toward", "open", dur=.7)
    chomp = 3.45
    chew = [round(chomp + .17 * (k + 1), 3) for k in range(4)]
    sw = round(chomp + .85, 3)
    A(chomp, "bite", "open", chew=chew, swallow=sw); X("crunch", chomp, 1.0); X("swallow", sw, .55)
    A(sw + .05, "burn", "open"); X("fire", sw + .05 - .28, .45)        # whoosh swells to its peak on the burn
    A(sw + .3, "pant", "open", dur=max(1.0, pant_until - sw))
    return sw + .05


def duck_sfx(sfx: list, c: list[dict], under: float = 0.6) -> list:
    """Effects that fall inside speech are played lower so they never cover the narration."""
    speaking = lambda t: any(p["start"] - .05 <= t <= p["end"] + .05 for p in c)
    return [(n, t, round(v * under, 3) if speaking(t) else v) for n, t, v in sfx]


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
    # only effects that are used: bite, swallow, burn, gulps
    return {"crunch": crunch(6, .5), "fire": music.whoosh(1.0), "swallow": tone(260, 120, .25, 12, .5),
            "gulp": tone(320, 140, .22, 14, .7) + tone(160, 90, .22, 18, .4)}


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
    sfx = duck_sfx(sfx, c)
    speech = [[p["start"], p["end"]] for p in c]
    credit = scenes["s15"].get("visual", {}).get("vars", {}).get("source", "")
    (out / "timing.json").write_text(json.dumps({"narration": narr, "phrases": c, "inserted_pauses": inserted, "actions": actions, "t0": T0,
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
               "music": {"file": "music/loop.wav", "volume": 0.18, "duck": True, "fade_in": 0.6, "fade_out": 1.2},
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
    summary = {"project": str(pdir), "narration": narr["kind"], "clip_s": dur, "phrases": len(c), "segments": len(segs),
               "inserted_pauses_s": round(sum(a for _, a in inserted), 2), "mouth_cues": len(mouth),
               "lipsync_s": round(lip_s, 1), "animation_render_s": round(render_s, 1), "produce_s": round(produce_s, 1),
               "loudness": lv}
    (out / "build.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
