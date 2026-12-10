"""Proof of concept: real 2D character animation synced to Telugu narration (Octopus s14).

Reads (never modifies) the approved Octopus job: its narration line s14.wav. Writes everything to
<data root>/poc/octo2d/ and renders the final Short with Phase 1 scripts/produce.py
(narration + ducked music + sound effects + -14 LUFS master + burned Telugu subtitles + badge).

  python3 poc/octo2d_build.py [--job <octopus job folder>]
"""
from __future__ import annotations

import argparse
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
from lib.studio import duration as media_duration  # noqa: E402

SR = 48000
NARRATION = "ఇంకా — ఎముకలే లేని దీని శరీరం, తనకంటే చాలా చిన్న సందుల్లోంచి కూడా దూరిపోగలదు."
T0 = 0.3


def tone(f0: float, f1: float, sec: float, decay: float = 8.0, vol: float = .5) -> np.ndarray:
    t = np.arange(int(sec * SR)) / SR
    f = np.linspace(f0, f1, t.size)
    return vol * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-decay * t)


def sfx_bank() -> dict[str, np.ndarray]:
    rng = np.random.default_rng(5)
    bubbles = np.zeros(int(1.2 * SR))
    for i in range(7):                                    # rising "blub" pops
        s = int((.05 + i * .15 + (i % 2) * .04) * SR)
        b = tone(250 + i * 40, 900 + i * 60, .09, 30, .35)
        bubbles[s:s + b.size] += b
    wob = tone(180, 160, .9, 3, .5) * (1 + .6 * np.sin(2 * np.pi * 11 * np.arange(int(.9 * SR)) / SR))
    n = rng.standard_normal(int(1.3 * SR))
    k = np.ones(220) / 220
    squish = np.convolve(n, k, "same") * 3 * np.sin(np.linspace(0, np.pi, n.size)) ** .7
    squish *= 1 + .5 * np.sin(2 * np.pi * 7 * np.arange(n.size) / SR)
    pop = tone(900, 260, .25, 18, .6)
    ding = tone(1320, 1320, .6, 6, .25) + tone(1980, 1980, .6, 8, .12)
    return {"bubbles": bubbles, "wobble": wob, "squish": squish * .5, "pop": pop, "ding": ding}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", default=str(config.data_root() / "jobs/active/20261210-083537-octopus-facts-short-voice"))
    a = ap.parse_args()
    src = Path(a.job) / "project" / "audio" / "s14.wav"
    out = config.data_root() / "poc" / "octo2d"
    for d in ("audio", "clips", "sfx", "music", "subs", "branding"):
        (out / d).mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, out / "audio" / "s14.wav")           # copy: the approved job stays untouched
    speech = media_duration(str(out / "audio" / "s14.wav"))

    # cues from the narration (pause-refined estimates for this line; see report)
    cues = {"bones": 1.05, "gap": 3.85, "squeeze": 4.3}
    dur = round(T0 + speech + 1.3, 2)
    (out / "vars.json").write_text(json.dumps({"cues": json.dumps(cues), "t0": T0, "speech": round(speech, 3)}), encoding="utf-8")
    t = time.time()
    subprocess.run(["node", str(REPO / "scripts/hf_render.mjs"), "octo2d", "--format", "shorts", "--duration", str(dur),
                    "--vars", str(out / "vars.json"), "-o", str(out / "clips/s14.mp4")], check=True, cwd=REPO)
    render_s = time.time() - t

    bank = sfx_bank()
    for name, x in bank.items():
        music.write(out / "sfx" / f"{name}.wav", x.astype(np.float32), "sfx")
    tE = cues["squeeze"] + 1.9
    sfx = [f"sfx/bubbles.wav@0.1:0.5", f"sfx/wobble.wav@{cues['bones']:.2f}:0.45", f"sfx/ding.wav@{cues['gap']:.2f}:0.35",
           f"sfx/squish.wav@{cues['squeeze'] + .1:.2f}:0.55", f"sfx/pop.wav@{tE:.2f}:0.5", f"sfx/bubbles.wav@{tE + .1:.2f}:0.4"]
    music.write(out / "music/ambient.wav", music.ambient(dur + 3, "ocean"), "music", mood="ocean", seconds=dur + 3)

    cs = subtitles.scene_cues(NARRATION, ["ఎముకలే", "చిన్న"], T0, speech, out / "audio/s14.wav", dur)
    subs = subtitles.write_all(cs, out / "subs" / "s14.te")
    branding.badge("HKstories", out / "branding/logo.png")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{tE + 1:.2f}", "-i", str(out / "clips/s14.mp4"), "-frames:v", "1",
                    str(out / "clips/thumb.png")], check=True)

    project = {"title": "Octopus s14 — 2D animation PoC", "slug": "octo2d-poc", "type": "facts-short", "format": "shorts",
               "language": "te", "style": "shorts", "fit": "cover", "output_dir": str(out / "render"),
               "intro": {"enabled": False}, "outro": {"enabled": False}, "transition": "fade", "transition_duration": 0.5,
               "scene_padding": 0.35,
               "scenes": [{"video": "clips/s14.mp4", "narration": "audio/s14.wav", "duration": dur, "transition": "fade",
                           "transition_duration": 0.5}],
               "subtitles": {"mode": "srt", "srt": str(Path(subs["burn_srt"]).relative_to(out)), "language": "te", "burn": True, "style": "shorts"},
               "music": {"file": "music/ambient.wav", "volume": 0.16, "duck": True, "fade_in": 1.0, "fade_out": 1.5},
               "sfx": sfx, "fade": 0.3, "logo": "branding/logo.png", "logo_pos": "tl", "logo_width": 0.24,
               "thumbnail": {"title": "ఎముకలు లేవు!", "subtitle": "ఆక్టోపస్", "image": "clips/thumb.png"}}
    (out / "project.json").write_text(json.dumps(project, ensure_ascii=False, indent=2), encoding="utf-8")
    t = time.time()
    subprocess.run([sys.executable, str(REPO / "scripts/produce.py"), str(out / "project.json")], check=True, cwd=REPO)
    print(json.dumps({"animation_seconds": dur, "animation_render_s": round(render_s, 1),
                      "produce_s": round(time.time() - t, 1), "cues": cues, "sfx": sfx}, ensure_ascii=False))


if __name__ == "__main__":
    main()
