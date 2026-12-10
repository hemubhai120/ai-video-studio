"""Chilli Short — 18 s animation sample (lines s14 + s15): rigged 2D presenter with Rhubarb lip-sync.

Input: the user's full ElevenLabs narration (WAV). The two lines are cut by decoding (atrim), not by
seeking: that file's header has a wrong byte rate, which makes seeking tools land in the wrong place.
Everything is written to <data root>/poc/chilli-sample/; produce.py makes the final master
(narration + ducked music + effects + burned Telugu subtitles + HKstories badge, -14 LUFS).

  python3 poc/chilli_sample_build.py <full narration.wav>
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
from studio.production import branding, music, subtitles  # noqa: E402
import lipsync  # noqa: E402

SR = 48000
T0 = 0.3                       # narration starts 0.3 s into the clip (produce.py narration_delay)
CUT = (71.10, 87.70)           # s14 + s15 in the full recording (between the pauses at 70.7-71.5 and 87.3-88.0)
SPLIT = 8.05                   # s14 | s15 boundary inside the cut (pause 7.73-8.38)
LINES = {
    "s14": "ఇప్పుడు ఆ చిట్కా. కారం ఎక్కువైతే నీళ్ళు తాగకండి — క్యాప్సైసిన్ నీటిలో కలవదు, అందుకే నీళ్ళు మంటను పెద్దగా తగ్గించవు.",
    "s15": "బదులుగా పాలు తాగండి. పరిశోధనల్లో నీళ్ళ కంటే పాలు మంటను బాగా తగ్గించాయి — పాలలోని ప్రోటీన్లు సహాయపడొచ్చని శాస్త్రవేత్తలు అనుకుంటున్నారు.",
}
# action times (clip seconds) at the phrases found from the pauses of this recording
ACTIONS = [(0.66, "tip"), (0.7, "label:tip"), (1.75, "unlabel:tip"), (2.05, "bite"), (2.25, "burn"), (2.7, "grabWater"),
           (3.0, "label:water"), (3.05, "drinkW"), (4.1, "unlabel:water"), (4.16, "bubbleOn"), (4.3, "wash"), (4.35, "label:nomix"),
           (5.85, "unlabel:nomix"), (5.9, "sweat"), (5.93, "stillHot"), (6.05, "fan"), (6.15, "label:still"), (8.45, "unlabel:still"),
           (8.6, "grabMilk"), (8.75, "label:milk"), (8.95, "drinkM"), (10.4, "unlabel:milk"), (10.5, "carry"), (10.6, "calm"),
           (10.9, "label:better"), (13.75, "unlabel:better"), (14.0, "thumb"), (14.1, "label:protein")]
LABELS = {"tip": {"text": "చిట్కా 💡", "color": "#f29e1f"}, "water": {"text": "నీళ్ళు? ✗", "color": "#c0392b"},
          "nomix": {"text": "క్యాప్సైసిన్ నీటిలో కలవదు", "color": "#2f80ed"}, "still": {"text": "మంట తగ్గలేదు ✗", "color": "#c0392b"},
          "milk": {"text": "పాలు తాగండి ✓", "color": "#1f8a5b"}, "better": {"text": "నీళ్ళ కంటే పాలు మేలు ✓", "color": "#1f8a5b"},
          "protein": {"text": "ప్రోటీన్లు సహాయపడొచ్చు (పరిశోధన)", "color": "#7b2cbf"}}
SFX = [("crunch", 2.07, .6), ("fire", 2.25, .45), ("gulp", 3.45, .5), ("gulp", 3.85, .5), ("buzz", 6.15, .3),
       ("gulp", 9.35, .5), ("gulp", 9.75, .5), ("sparkle", 10.9, .35), ("pop", 14.1, .35)]


def tone(f0, f1, sec, decay=8.0, vol=.5):
    t = np.arange(int(sec * SR)) / SR
    return vol * np.sin(2 * np.pi * np.cumsum(np.linspace(f0, f1, t.size)) / SR) * np.exp(-decay * t)


def sfx_bank() -> dict:
    rng = np.random.default_rng(11)
    crunch = np.zeros(int(.35 * SR))
    for i in range(6):                                   # short noise bursts = crispy bite
        s = int(i * .045 * SR); n = rng.standard_normal(int(.03 * SR)) * np.exp(-np.linspace(0, 6, int(.03 * SR)))
        crunch[s:s + n.size] += n * .5
    gulp = tone(320, 140, .22, 14, .7) + tone(160, 90, .22, 18, .4)
    buzz = 0.25 * np.sign(np.sin(2 * np.pi * 110 * np.arange(int(.35 * SR)) / SR)) * np.exp(-np.linspace(0, 3, int(.35 * SR)))
    sparkle = sum(tone(f, f, .5, 7, .18) * 1 for f in (1568, 2093, 2637))
    pop = tone(800, 300, .18, 20, .5)
    return {"crunch": crunch, "fire": music.whoosh(1.0), "gulp": gulp, "buzz": buzz, "sparkle": sparkle, "pop": pop}


def playful_loop(seconds: float) -> np.ndarray:
    """Light pizzicato-style loop (I-V-vi-IV in C, 112 bpm) — generated, no third-party music."""
    beat = 60 / 112
    chords = [[261.6, 329.6, 392.0], [196.0, 246.9, 293.7], [220.0, 261.6, 329.6], [174.6, 220.0, 261.6]]
    n = int(seconds * SR); out = np.zeros((n, 2))
    k = 0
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
    src = Path(sys.argv[1])
    out = config.data_root() / "poc" / "chilli-sample"
    for d in ("audio", "clips", "sfx", "music", "subs", "branding"):
        (out / d).mkdir(parents=True, exist_ok=True)
    cut = lambda a, b, dst: subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-af",
                                            f"atrim={a}:{b},asetpts=PTS-STARTPTS", "-ar", "48000", str(dst)], check=True)
    cut(*CUT, out / "audio/line.wav")
    cut(CUT[0], CUT[0] + SPLIT, out / "audio/s14.wav"); cut(CUT[0] + SPLIT, CUT[1], out / "audio/s15.wav")
    speech = CUT[1] - CUT[0]
    dur = round(T0 + speech + 1.2, 2)

    t = time.time()
    mouth = lipsync.mouth_cues(out / "audio/line.wav", offset=T0)
    lip_s = time.time() - t
    (out / "mouth.json").write_text(json.dumps(mouth), encoding="utf-8")
    (out / "vars.json").write_text(json.dumps({"mouth": json.dumps(mouth), "actions": json.dumps([{"t": a, "do": d} for a, d in ACTIONS]),
                                               "labels": json.dumps(LABELS, ensure_ascii=False)}, ensure_ascii=False), encoding="utf-8")
    t = time.time()
    subprocess.run(["node", str(REPO / "scripts/hf_render.mjs"), "presenter2d", "--format", "shorts", "--duration", str(dur),
                    "--vars", str(out / "vars.json"), "-o", str(out / "clips/sample.mp4")], check=True, cwd=REPO)
    render_s = time.time() - t

    for name, x in sfx_bank().items():
        music.write(out / "sfx" / f"{name}.wav", np.asarray(x, dtype=np.float32), "sfx")
    music.write(out / "music/loop.wav", playful_loop(dur + 2), "music", mood="playful", seconds=dur + 2)
    cues = (subtitles.scene_cues(LINES["s14"], ["నీళ్ళు తాగకండి", "కలవదు"], T0, SPLIT, out / "audio/s14.wav", T0 + SPLIT)
            + subtitles.scene_cues(LINES["s15"], ["పాలు తాగండి", "ప్రోటీన్లు"], T0 + SPLIT, speech - SPLIT, out / "audio/s15.wav", dur))
    subs = subtitles.write_all(cues, out / "subs" / "sample.te")
    branding.badge("HKstories", out / "branding/logo.png")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "11.5", "-i", str(out / "clips/sample.mp4"), "-frames:v", "1",
                    str(out / "clips/thumb.png")], check=True)
    project = {"title": "Chilli — animation sample (s14+s15)", "slug": "chilli-animation-sample", "type": "facts-short",
               "format": "shorts", "language": "te", "style": "shorts", "fit": "cover", "output_dir": str(out / "render"),
               "intro": {"enabled": False}, "outro": {"enabled": False}, "transition": "fade", "transition_duration": 0.5,
               "scene_padding": 0.35,
               "scenes": [{"video": "clips/sample.mp4", "narration": "audio/line.wav", "duration": dur, "narration_delay": T0}],
               "subtitles": {"mode": "srt", "srt": str(Path(subs["burn_srt"]).relative_to(out)), "language": "te", "burn": True, "style": "shorts"},
               "music": {"file": "music/loop.wav", "volume": 0.14, "duck": True, "fade_in": 0.8, "fade_out": 1.2},
               "sfx": [f"sfx/{n}.wav@{at:.2f}:{vol}" for n, at, vol in SFX], "fade": 0.3,
               "logo": "branding/logo.png", "logo_pos": "tl", "logo_width": 0.24,
               "thumbnail": {"title": "పాలు vs నీళ్ళు", "subtitle": "కారం మంట", "image": "clips/thumb.png"}}
    (out / "project.json").write_text(json.dumps(project, ensure_ascii=False, indent=2), encoding="utf-8")
    t = time.time()
    subprocess.run([sys.executable, str(REPO / "scripts/produce.py"), str(out / "project.json")], check=True, cwd=REPO)
    print(json.dumps({"clip_s": dur, "mouth_cues": len(mouth), "lipsync_s": round(lip_s, 1), "animation_render_s": round(render_s, 1),
                      "produce_s": round(time.time() - t, 1)}))


if __name__ == "__main__":
    main()
