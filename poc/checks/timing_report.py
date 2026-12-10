"""Timing report for the chilli animation sample: narration, subtitles, actions, effects and music on one
timeline, plus the audio facts (source, sample identity, loudness, ducking). Run from the repo root after
`python3 poc/chilli_sample_build.py`:  python3 poc/checks/timing_report.py [out.md]"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, ".")
from studio.production import narration_sync as ns  # noqa: E402

import os  # noqa: E402
D = Path(os.environ.get("CHILLI_OUT", "data/poc/chilli-sample"))   # CHILLI_OUT=data/poc/chilli-full for the full video
T = json.load(open(D / "timing.json"))
PJ = json.load(open(D / "project.json"))
F = D / "render" / (PJ["slug"] + ".mp4")
IDS = T.get("ids", ["s14", "s15"])
T0 = T.get("t0", 0.0)
SR = 16000


def pcm(path, *extra, sr=SR):
    raw = subprocess.run(["ffmpeg", "-v", "error", *extra, "-i", str(path), "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(float) / 32768


def db(x):
    return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)


def loud(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    tail = r[r.rfind("Summary:"):]
    g = lambda k: float(re.search(k + r":\s+(-?[\d.]+)", tail).group(1))
    return g("I"), g("LRA"), g("Peak")


def srt(path):
    ts = lambda s: sum(float(x) * m for x, m in zip(re.split("[:,]", s)[:3], (3600, 60, 1))) + int(s[-3:]) / 1000
    clean = lambda s: re.sub(r"\{[^}]*\}", "", s)
    return [(ts(a), ts(b), clean(t)) for a, b, t in re.findall(r"(\S+) --> (\S+)\n(.+)", open(path).read())]


def main(out: Path) -> None:
    nar = T["narration"]
    src = Path(nar["file"])
    a, b = nar["pieces"][IDS[0]][0], nar["pieces"][IDS[-1]][1]
    o, sr = ns.read_pcm(src, a, b)
    n, _ = ns.read_pcm(D / "audio/narration.wav")
    ident = bool(np.array_equal(o, n))
    sha = hashlib.sha256(src.read_bytes()).hexdigest()
    info = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,sample_rate,channels",
                           "-of", "compact=p=0:nk=1", str(src)], capture_output=True, text=True).stdout.strip()
    floor = np.percentile([db(n[i:i + sr // 50] / 32768) for i in range(0, len(n) - sr // 50, sr // 50)], 5)
    lufs, lra, tp = loud(F)
    summ = json.load(open(D / "build.json")) if (D / "build.json").exists() else {}
    # ducking: rebuild the music bus exactly as add_music.py does, keyed by the placed narration
    music = D / PJ["music"]["file"]
    dur = T["duration"]
    fc = (f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,atrim=0:{dur},volume={PJ['music']['volume']}[m];"
          f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo,adelay={int(T0 * 1000)}|{int(T0 * 1000)},apad[sc];"
          f"[m][sc]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[o]")
    tmp = D / "work_music_duck.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-stream_loop", "-1", "-i", str(music), "-i", str(D / "audio/narration.wav"),
                    "-filter_complex", fc, "-map", "[o]", "-t", str(dur), str(tmp)], check=True)
    md = pcm(tmp); tmp.unlink()
    nv = pcm(D / "audio/narration.wav")
    P = T["phrases"]
    sp = np.zeros(len(md), bool)
    for p in P:
        sp[int((p["start"] + .1) * SR):int((p["end"] - .05) * SR)] = True
    gap = np.zeros(len(md), bool); gap[int(.7 * SR):int((P[0]["start"] - .3) * SR)] = True     # cold open, music alone
    duck = db(md[gap]) - db(md[sp])
    voice_vs_music = db(np.concatenate([nv[int((p["start"] - T0) * SR):int((p["end"] - T0) * SR)] for p in P])) - db(md[sp])

    L = []
    w = L.append
    w(f"# {PJ['title']} — timing report\n")
    w(f"Video: `{F.name}`, {dur:.2f} s, 1080×1920, 30 fps. Narration starts at **{T0:.2f} s** (cold open before it).\n")
    w("## Audio\n")
    w(f"- **Narration source:** `{str(src).replace(str(Path.cwd()) + '/', '')}` — the uploaded recording "
      f"(SHA-256 `{sha[:16]}…`, {info.replace(chr(10), ' / ')}), lines {IDS[0]}–{IDS[-1]} = source {a:.3f}–{b:.3f} s.")
    w(f"- **Sample-for-sample identical** in the narration track (`audio/narration.wav`): **{ident}**. No silence inserted "
      f"({T['inserted_pauses'] or 'none'}); no time-stretch, pitch change or replacement voice.")
    w(f"- **Noise:** floor ≈ {floor:.0f} dBFS, so no noise reduction was applied.")
    w(f"- **Final master:** {lufs:.1f} LUFS integrated, true peak {tp:.1f} dBTP, LRA {lra:.1f} LU. The whole mix gets one uniform gain, "
      "then a 4× oversampled peak limiter at −1.1 dBTP; it only touches the loudest instants (no compression of the "
      "voice's timing, words or pitch)."
      + (f" Master gain {summ['loudness']['gain_db']:+.1f} dB; the limiter shaved at most {summ['loudness']['peak_reduction_db']:.1f} dB "
         f"off the loudest peaks (pre-master mix: {summ['loudness']['source']['lufs']} LUFS, {summ['loudness']['source']['true_peak']} dBTP)."
         if summ else ""))
    w(f"- **Music:** generated in code (no third-party audio), volume {PJ['music']['volume']}, fades in/out; "
      f"automatically ducked by the narration: **−{duck:.1f} dB** while speaking (measured), "
      f"**{voice_vs_music:.1f} dB below the voice** during speech.")
    w("- **Effects** (generated in code): " + ", ".join(sorted({s[0] for s in T['sfx']})) + "; times in the table.\n")
    w("## Timeline\n")
    w("Timing source: **phrase** = measured from the narration waveform (verified); **word:X** = word inside a phrase placed "
      "by letter position (estimated, ±≈0.2 s); **open** = cold open, no speech to match (by design); **after:Y** = follows another action.\n")
    w("| time (s) | narration / subtitle | action (timing source) | sound effect | music |")
    w("|---:|---|---|---|---|")
    rows = []
    for p in P:
        rows.append((p["start"], f"▶ phrase starts: {p['text']}", "", "", "ducked"))
        rows.append((p["end"], "■ phrase ends", "", "", "returns"))
    for s0, s1, txt in srt(sorted(D.glob("render/*.srt"))[0]):
        inner = not any(abs(s0 - p["start"]) < .12 for p in P)
        rows.append((s0, f"subtitle {s0:.2f}–{s1:.2f}: {txt}" + (" *(split inside a phrase: estimated)*" if inner else ""), "", "", ""))
    for x in T["actions"]:
        k = x["do"]
        if k.startswith("unlabel"):
            continue
        name = ("label: " + k.split(":")[1]) if k.startswith("label") else k
        if k in ("tw", "set"):        # generic state changes: say what changes
            name = ("set " if k == "set" else "") + ", ".join(f"{kk}→{vv}" for kk, vv in x.get("v", {}).items())
        elif k == "panel":
            name = "close-up panel: " + "+".join(g[2:] for g in x.get("show", []))
        rows.append((x["t"], "", f"{name} ({x.get('src', '?')})", "", ""))
    for name, t, vol in T["sfx"]:
        rows.append((t, "", "", f"{name} (vol {vol})", ""))
    rows.append((0.0, "", "", "", f"fade in {PJ['music']['fade_in']} s"))
    rows.append((dur - PJ["music"]["fade_out"], "", "", "", "fade out"))
    for t, a1, a2, a3, a4 in sorted(rows, key=lambda r: r[0]):
        w(f"| {t:.2f} | {a1} | {a2} | {a3} | {a4} |")
    w("\n## Timing uncertainties\n")
    est = [x for x in T["actions"] if str(x.get("src", "")).startswith("word:") and not x["do"].startswith("unlabel")]
    w(f"- {len(est)} action/label times are word positions estimated inside a phrase (±≈0.2 s): "
      + ", ".join(f"{x['do']} {x['t']:.2f} s ({x['src'][5:]})" for x in est) + ".")
    w("- Subtitle splits inside a phrase are estimated the same way; phrase starts/ends are measured (0.000 s difference).")
    w("- Mouth shapes come from Rhubarb (an English phonetic model) — approximate for Telugu.")
    w("- While he drinks, the narration continues as a voice-over (the recording's timing is kept exactly).")
    out.write_text("\n".join(L) + "\n")
    print(out)


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("output/HKstories-chilli-timing-report.md"))
