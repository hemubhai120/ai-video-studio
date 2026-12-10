#!/usr/bin/env python3
"""Telugu narration for a storyboard, one WAV per scene (audio/<scene>.wav).

Back-ends (choose with --engine):
  record   (default, recommended) — YOUR OWN recordings. `sheet` writes a
           recording script (script_recording.md) listing each line and the file
           name to save it as; `prep` then cleans every take: high-pass,
           denoise (afftdn), trim silence, -16 LUFS mono 48 kHz.
  indicf5  AI4Bharat IndicF5 voice cloning from a reference clip of YOUR voice
           (+ its transcript). Gated model: accept its terms on Hugging Face.
           Licence/quality must pass the Z0 benchmark before publishing use.
  espeak   espeak-ng robotic voice — PLACEHOLDER/TEST ONLY, never publish.

  python3 -m studio.production.voice sheet  <project>/storyboard.json
  python3 -m studio.production.voice prep   <project>/storyboard.json          # cleans raw/<id>.* takes
  python3 -m studio.production.voice synth  <project>/storyboard.json --engine espeak
  python3 -m studio.production.voice synth  <project>/storyboard.json --engine indicf5 \
          --ref-audio my_voice.wav --ref-text "ఆ క్లిప్‌లో చెప్పిన వాక్యం"
"""
from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path

# Clean-up of a recorded take (also used for every other engine):
#   high-pass 80 Hz (rumble), FFT denoise, trim silence at both ends, shorten pauses
#   inside the line to about 0.75 s (pauses under 0.45 s are kept), gentle presence lift (3.2 kHz) and
#   compression for clarity, then -16 LUFS / -1.5 dBTP.  Output: mono 48 kHz WAV.
CLEAN = ("highpass=f=80,afftdn=nf=-25,"
         "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,"
         "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.08,areverse,"
         "silenceremove=stop_periods=-1:stop_duration=0.45:stop_threshold=-45dB:stop_silence=0.3,"
         "equalizer=f=3200:t=q:w=1.2:g=2.5,"
         "acompressor=threshold=-22dB:ratio=2.5:attack=8:release=160:makeup=1,"
         "loudnorm=I=-16:TP=-1.5:LRA=11")
AUDIO_EXT = (".wav", ".m4a", ".mp3", ".ogg", ".opus", ".webm", ".aac", ".flac", ".mp4")


def _load(sb_path: Path) -> tuple[dict, Path]:
    return json.loads(sb_path.read_text(encoding="utf-8")), sb_path.parent


def clean(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-af", CLEAN,
                    "-ac", "1", "-ar", "48000", str(dst)], check=True)


def suggested_seconds(sb: dict) -> dict[str, float]:
    """Speech time per scene if the whole script fits the target duration.
    Share of the speech budget is proportional to the scene's characters."""
    target = float(sb.get("target_duration_s", 120))
    pads = 0.65 * len(sb["scenes"])                    # narration delay + scene padding (compile.py)
    budget = max(target - pads - 1.0, 10.0)
    chars = {s["id"]: len(s["narration"].replace(" ", "")) for s in sb["scenes"]}
    total = sum(chars.values())
    return {k: round(budget * v / total, 1) for k, v in chars.items()}


def sheet(sb_path: Path) -> Path:
    sb, pdir = _load(sb_path)
    sug = suggested_seconds(sb)
    lines = [f"# Recording sheet — {sb.get('title', sb.get('slug'))}", "",
             f"Target video length: **{sb.get('target_duration_s', 120)} s** (YouTube Short, max 120 s). "
             f"Total suggested speaking time: **{sum(sug.values()):.0f} s**.", "",
             "**How to record**",
             "- One file per scene, saved in the project's `raw/` folder with the exact file name below "
             "(.wav preferred; .m4a/.mp3/.ogg also work).",
             "- Quiet room, phone 15–20 cm from your mouth, same place and distance for every line.",
             "- Leave ~1 second of silence before and after each line (it is trimmed automatically).",
             "- Speak naturally; the suggested duration is a guide (±20 % is fine). Words in **bold** are "
             "highlighted in the subtitles — stress them slightly.",
             "- Then run: `python3 -m studio voice <project>/storyboard.json prep` → cleaned files in `audio/`.", "",
             "| # | Scene | File name | Suggested duration | Beat |", "|---|---|---|---|---|"]
    for n, s in enumerate(sb["scenes"], 1):
        lines.append(f"| {n} | {s['id']} | `raw/{s['id']}.wav` | ≈ {sug[s['id']]} s | {s.get('beat', '')} |")
    lines.append("")
    for n, s in enumerate(sb["scenes"], 1):
        text = s["narration"]
        for e in sorted(s.get("emphasis", []), key=len, reverse=True):
            if e and e in text and f"**{e}" not in text:
                text = text.replace(e, f"**{e}**", 1)
        lines += [f"## {n}. Scene {s['id']} — `raw/{s['id']}.wav` — ≈ {sug[s['id']]} s", "", f"> {text}", ""]
    out = pdir / "script_recording.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    csv = pdir / "script_recording.csv"
    import csv as _csv
    with open(csv, "w", encoding="utf-8-sig", newline="") as f:
        w = _csv.writer(f)
        w.writerow(["scene_no", "scene_id", "file_name", "suggested_seconds", "telugu_text"])
        for n, s in enumerate(sb["scenes"], 1):
            w.writerow([n, s["id"], f"raw/{s['id']}.wav", sug[s["id"]], s["narration"]])
    return out


def raw_take(pdir: Path, sid: str) -> Path | None:
    """The newest recording raw/<sid>.<audio ext> (None if there is none)."""
    takes = [t for t in (pdir / "raw").glob(f"{sid}.*") if t.suffix.lower() in AUDIO_EXT and t.is_file()]
    return max(takes, key=lambda t: t.stat().st_mtime) if takes else None


def _probe(path: Path) -> dict:
    """Duration and levels of an audio file (volumedetect)."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "volumedetect",
                        "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = {"duration": 0.0, "max_db": None, "mean_db": None}
    for line in r.stderr.splitlines():
        if "Duration:" in line and "N/A" not in line:
            h, m, sec = line.split("Duration:")[1].split(",")[0].strip().split(":")
            out["duration"] = round(int(h) * 3600 + int(m) * 60 + float(sec), 2)
        elif "max_volume:" in line:
            out["max_db"] = float(line.split("max_volume:")[1].split()[0])
        elif "mean_volume:" in line:
            out["mean_db"] = float(line.split("mean_volume:")[1].split()[0])
    if r.returncode != 0:
        raise SystemExit(f"[voice] cannot read {path.name}: " + (r.stderr.strip().splitlines() or ["?"])[-1])
    return out


def clean_scene(pdir: Path, sid: str, suggested: float | None = None) -> dict:
    """Clean raw/<sid>.* into audio/<sid>.wav and report duration + warnings for the UI."""
    take = raw_take(pdir, sid)
    if take is None:
        raise SystemExit(f"[voice] no recording for scene {sid} in {pdir / 'raw'}")
    raw = _probe(take)
    out = pdir / "audio" / f"{sid}.wav"
    clean(take, out)
    cleaned = _probe(out)
    warn = []
    if raw["max_db"] is not None and raw["max_db"] >= -0.2:
        warn.append("the recording is clipping (too loud) — record a little further from the microphone")
    if raw["mean_db"] is not None and raw["mean_db"] < -42:
        warn.append("the recording is very quiet — speak closer to the microphone")
    if cleaned["duration"] < 0.6:
        warn.append("almost no speech was found — check the microphone and record again")
    if suggested and cleaned["duration"] > suggested * 1.5:
        warn.append(f"{cleaned['duration']:.1f} s is much longer than the suggested ≈{suggested} s")
    return {"scene": sid, "raw": take.name, "raw_seconds": raw["duration"], "seconds": cleaned["duration"],
            "warnings": warn}


def recording_status(sb_path: Path) -> list[dict]:
    """Per scene: is there a recording, is the cleaned file up to date, its length."""
    sb, pdir = _load(sb_path)
    sug = suggested_seconds(sb)
    rows = []
    for n, s in enumerate(sb["scenes"], 1):
        take, wav = raw_take(pdir, s["id"]), pdir / "audio" / f"{s['id']}.wav"
        ready = bool(take and wav.exists() and wav.stat().st_mtime >= take.stat().st_mtime)
        rows.append({"no": n, "id": s["id"], "text": s["narration"], "beat": s.get("beat", ""),
                     "emphasis": s.get("emphasis", []), "suggested": sug[s["id"]],
                     "recorded": take is not None, "raw": take.name if take else None, "ready": ready,
                     "seconds": _probe(wav)["duration"] if ready else None})
    return rows


def update_meta(sb_path: Path) -> dict:
    """voice.meta.json for recorded narration: publishable ONLY when every scene's audio is
    the cleaned version of the speaker's own recording (no placeholder left in audio/)."""
    sb, pdir = _load(sb_path)
    rows = recording_status(sb_path)
    missing = [r["id"] for r in rows if not r["ready"]]
    _write_meta(pdir, "record", {"cleaned": [r["id"] for r in rows if r["ready"]], "missing": missing,
                                 "publishable": not missing})
    return {"missing": missing, "publishable": not missing}


def prep(sb_path: Path) -> list[str]:
    sb, pdir = _load(sb_path)
    sug = suggested_seconds(sb)
    done, missing = [], []
    for s in sb["scenes"]:
        if raw_take(pdir, s["id"]) is None:
            missing.append(s["id"])
            continue
        r = clean_scene(pdir, s["id"], sug[s["id"]])
        for w in r["warnings"]:
            print(f"[voice] {s['id']}: {w}")
        done.append(s["id"])
    if missing:
        print(f"[voice] missing recordings: {', '.join(missing)} — the video stays a TECHNICAL PREVIEW")
    update_meta(sb_path)
    return done


def synth_espeak(text: str, out: Path) -> None:
    raw = out.with_suffix(".raw.wav")
    subprocess.run(["espeak-ng", "-v", "te", "-s", "160", "-p", "45", "-w", str(raw), text], check=True)
    clean(raw, out)
    raw.unlink()


_INDIC = None


def synth_indicf5(text: str, out: Path, ref_audio: Path, ref_text: str) -> None:
    global _INDIC
    import numpy as np
    import soundfile as sf
    from studio import config
    config.use_model_cache()
    if _INDIC is None:
        from transformers import AutoModel
        _INDIC = AutoModel.from_pretrained("ai4bharat/IndicF5", trust_remote_code=True)
    audio = _INDIC(text, ref_audio_path=str(ref_audio), ref_text=ref_text)
    audio = np.asarray(audio)
    if audio.dtype == np.int16:
        audio = audio.astype(np.float32) / 32768.0
    raw = out.with_suffix(".raw.wav")
    sf.write(raw, audio.astype(np.float32), 24000)
    clean(raw, out)
    raw.unlink()


def _write_meta(pdir: Path, engine: str, info: dict) -> None:
    meta = {"engine": engine, "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "publishable": bool(info.get("publishable", engine == "record")), **info}
    (pdir / "audio").mkdir(exist_ok=True)
    (pdir / "audio" / "voice.meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")


def synth(sb_path: Path, engine: str, ref_audio: Path | None = None, ref_text: str = "",
          only: set[str] | None = None) -> dict:
    sb, pdir = _load(sb_path)
    timings = {}
    for s in sb["scenes"]:
        if only and s["id"] not in only:
            continue
        out = pdir / "audio" / f"{s['id']}.wav"
        out.parent.mkdir(parents=True, exist_ok=True)
        t0 = time.time()
        if engine == "espeak":
            synth_espeak(s["narration"], out)
        elif engine == "indicf5":
            synth_indicf5(s["narration"], out, ref_audio, ref_text)
        else:
            raise SystemExit(f"unknown engine {engine}")
        timings[s["id"]] = round(time.time() - t0, 2)
        print(f"[voice] {s['id']} {engine} {timings[s['id']]} s", flush=True)
    _write_meta(pdir, engine, {"seconds_per_scene": timings,
                               "warning": "espeak is a robotic placeholder — do not publish" if engine == "espeak" else
                               "IndicF5 output: check quality + licence (Z0) before publishing"})
    return timings


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["sheet", "prep", "synth"])
    ap.add_argument("storyboard", type=Path)
    ap.add_argument("--engine", default="espeak", choices=["espeak", "indicf5"])
    ap.add_argument("--ref-audio", type=Path)
    ap.add_argument("--ref-text", default="")
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    if a.action == "sheet":
        print(sheet(a.storyboard))
    elif a.action == "prep":
        print(prep(a.storyboard))
    else:
        synth(a.storyboard, a.engine, a.ref_audio, a.ref_text, set(filter(None, a.only.split(","))) or None)


if __name__ == "__main__":
    main()
