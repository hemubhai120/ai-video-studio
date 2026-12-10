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

from studio.production import provenance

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


def _practise_words(sb: dict) -> list[str]:
    """Words worth practising: stressed words, words in Latin script (English, names) and very long
    words that are not already part of a stressed phrase."""
    import re
    out: list[str] = list(sb.get("practise_words", []))      # optional, set in the storyboard
    for s in sb["scenes"]:
        for w in s.get("emphasis", []) + re.findall(r"[A-Za-z][A-Za-z0-9]+", s["narration"]):
            if w and w not in out:
                out.append(w)
    for s in sb["scenes"]:
        for w in s["narration"].split():
            w = w.strip("—–-,.;:!?'\"…()")
            if len(w) >= 11 and w not in out and not any(w in e or e in w for e in out):
                out.append(w)
    return out


def guide_text(sb: dict) -> str:
    """The recording guide (Markdown): every line, format, consistency and pronunciation advice."""
    sug = suggested_seconds(sb)
    n = len(sb["scenes"])
    title = sb.get("title", sb.get("slug"))
    L = [f"# Recording guide — {title}", "",
         f"{n} lines · target video length **{sb.get('target_duration_s', 120)} s** (Shorts max 120 s) · "
         f"total suggested speaking time **{sum(sug.values()):.0f} s**.", "",
         "## Before you start", "",
         "- **Same place, same day, same microphone for all lines.** Record all lines in one session so the voice "
         "sounds the same throughout. A small, soft-furnished room (curtains, bed, cupboard of clothes) sounds "
         "better than a bare room.",
         "- Switch off fans/AC, close windows, put the phone in airplane mode (no notification sounds).",
         "- Drink some water; avoid recording with a cold. Sit or stand the same way for every line.",
         "",
         "## Recording format", "",
         "| Option | Settings |", "|---|---|",
         "| **Browser (this studio, ● Record)** — easiest | Chrome or Edge on the laptop; the studio turns off the "
         "browser's own noise suppression and auto-volume. A USB or headset microphone is better than the laptop's "
         "built-in one. |",
         "| **Phone voice recorder** | Highest quality setting (M4A/AAC 128 kb/s or more, or WAV). Upload the file "
         "per line with *Upload*. |",
         "| **Recorder app on the PC** (e.g. Audacity) | WAV, 48 kHz (44.1 kHz also fine), 16- or 24-bit, **mono**, "
         "no effects. |",
         "",
         "- **Distance:** 15–20 cm from the microphone, slightly to the side of your mouth (avoids pops on ప, బ).",
         "- **Volume:** speak at a normal, confident level. The loudest words should not hit the top of the meter; "
         "if the studio warns *clipping*, move a little further away; if it warns *too quiet*, move closer.",
         "- Leave about **1 second of silence before and after** each line — it is trimmed automatically.",
         "- Do not add effects, music or noise removal yourself: the studio cleans every take the same way "
         "(noise reduction, silence trim, long pauses shortened, clarity and loudness levelled).",
         "",
         "## Voice and pronunciation", "",
         "- Speak naturally, like telling a friend an amazing fact — not reading aloud. Keep the same energy "
         "and speed in every line; the suggested seconds are a guide (±20 % is fine).",
         "- **Bold words** are highlighted in the subtitles: stress them slightly.",
         "- A dash (—) is a short pause; `…` is a slightly longer pause. Questions should rise at the end.",
         "- Say English/science words (and the channel name) the way Telugu speakers commonly say them, and the "
         "**same way every time**.",
         "- If you stumble, simply record the line again — only the last take of a line is kept.",
         "", "Words to practise once before recording: " + ", ".join(_practise_words(sb)), "",
         "## After each line (in the studio)", "",
         "1. Listen to the **cleaned** take to the end.",
         "2. If it is your own voice and you are happy with it, press **✓ My voice — verified**.",
         "3. Otherwise record it again (this cancels the verification).",
         f"4. When all {n} lines are verified, confirm that **all recordings are your own voice** "
         "(the studio cannot recognise voices — it relies on your confirmation). Only then can the video be "
         "produced without the TECHNICAL PREVIEW watermark and approved.",
         "",
         "**One full voiceover instead:** in the studio choose *One full voiceover*, copy the whole script (one "
         "paragraph per line), record it in one go — or generate it with an AI voice tool — with a pause of about "
         "1 second between paragraphs, and upload the single file. The studio checks every line and cuts it into "
         "the scenes; you listen, submit, and verify each line as usual.",
         "",
         "Test audio (for trying the studio) must be recorded or uploaded with **Test mode** switched on; it is "
         "labelled TEST AUDIO, can never be verified, and always gives a watermarked preview.",
         "",
         "## Checklist", "",
         "| # | Scene | File (command line: put it here) | Suggested | Recorded | Verified |", "|---|---|---|---|---|---|"]
    for i, s in enumerate(sb["scenes"], 1):
        L.append(f"| {i} | {s['id']} | `raw/{s['id']}.wav` | ≈ {sug[s['id']]} s | ☐ | ☐ |")
    L += ["", "## The lines", ""]
    for i, s in enumerate(sb["scenes"], 1):
        text = s["narration"]
        for e in sorted(s.get("emphasis", []), key=len, reverse=True):
            if e and e in text and f"**{e}" not in text:
                text = text.replace(e, f"**{e}**", 1)
        L += [f"### {i}. {s['id']} · {s.get('beat', '')} · ≈ {sug[s['id']]} s", "", f"> {text}", ""]
    return "\n".join(L)


def sheet(sb_path: Path) -> Path:
    """Write the recording guide (script_recording.md) and a CSV of the lines.
    Optional <project>/practise_words.json (a list of words) adds words to practise."""
    sb, pdir = _load(sb_path)
    pw = pdir / "practise_words.json"
    if pw.exists():
        sb = {**sb, "practise_words": json.loads(pw.read_text(encoding="utf-8"))}
    sug = suggested_seconds(sb)
    out = pdir / "script_recording.md"
    out.write_text(guide_text(sb), encoding="utf-8")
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


def clean_scene(pdir: Path, sid: str, suggested: float | None = None, kind: str = "file",
                test: bool = False, source: str = "own", tool: str | None = None,
                split_from: dict | None = None) -> dict:
    """Clean raw/<sid>.* into audio/<sid>.wav, register the take (studio.production.provenance:
    kind recorded/uploaded/file, or TEST audio) and report duration + warnings for the UI.
    A new take is never 'verified': you confirm it is your voice after listening."""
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
    rec = provenance.record_take(pdir, sid, kind, take, test=test, source=source, tool=tool, split_from=split_from)
    return {"scene": sid, "raw": take.name, "raw_seconds": raw["duration"], "seconds": cleaned["duration"],
            "warnings": warn, "state": "test" if rec["test"] else rec["kind"], "source": rec["source"],
            "tool": rec["tool"]}


def recording_status(sb_path: Path) -> list[dict]:
    """Per scene: is there a recording, is the cleaned file up to date, its length."""
    sb, pdir = _load(sb_path)
    sug = suggested_seconds(sb)
    states = provenance.status(pdir, [s["id"] for s in sb["scenes"]])
    takes = provenance.load(pdir)["scenes"]
    rows = []
    for n, s in enumerate(sb["scenes"], 1):
        take, wav = raw_take(pdir, s["id"]), pdir / "audio" / f"{s['id']}.wav"
        ready = bool(take and wav.exists() and wav.stat().st_mtime >= take.stat().st_mtime)
        rows.append({"no": n, "id": s["id"], "text": s["narration"], "beat": s.get("beat", ""),
                     "emphasis": s.get("emphasis", []), "suggested": sug[s["id"]],
                     "recorded": take is not None, "raw": take.name if take else None, "ready": ready,
                     "seconds": _probe(wav)["duration"] if ready else None, "state": states[s["id"]],
                     "source": (takes.get(s["id"]) or {}).get("source", "own") if s["id"] in takes else None,
                     "tool": (takes.get(s["id"]) or {}).get("tool")})
    return rows


def scene_ids(sb: dict) -> list[str]:
    return [s["id"] for s in sb["scenes"]]


def update_meta(sb_path: Path) -> dict:
    """voice.meta.json for recorded narration. publishable comes ONLY from
    provenance.evaluate: every line verified by you + your own-voice confirmation
    covering exactly the current files. Test/placeholder audio is never publishable."""
    sb, pdir = _load(sb_path)
    ev = provenance.evaluate(pdir, scene_ids(sb))
    missing = [k for k, v in ev["states"].items() if v == "missing"]
    _write_meta(pdir, "record", {"states": ev["states"], "missing": missing, "publishable": ev["publishable"],
                                 "reasons": ev["reasons"], "has_test_audio": ev["has_test_audio"],
                                 "note": "publishable = every line verified by the speaker + own-voice "
                                         "confirmation; the studio cannot identify voices"})
    return {"missing": missing, "publishable": ev["publishable"], "reasons": ev["reasons"]}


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
    info = {**info, "publishable": bool(info.get("publishable", False)) and engine == "record"}
    meta = {"engine": engine, "created": time.strftime("%Y-%m-%dT%H:%M:%S"), **info}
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
        provenance.record_take(pdir, s["id"], "placeholder", None)   # synthetic: never publishable
        print(f"[voice] {s['id']} {engine} {timings[s['id']]} s", flush=True)
    _write_meta(pdir, engine, {"seconds_per_scene": timings,
                               "warning": "espeak is a robotic placeholder — do not publish" if engine == "espeak" else
                               "IndicF5 output: check quality + licence (Z0) before publishing"})
    return timings


def print_status(sb_path: Path) -> dict:
    sb, pdir = _load(sb_path)
    ev = provenance.evaluate(pdir, scene_ids(sb))
    for sid, st in ev["states"].items():
        print(f"  {sid}: {st}")
    print(f"[voice] publishable: {'YES' if ev['publishable'] else 'NO'}"
          + ("" if ev["publishable"] else " — " + "; ".join(ev["reasons"][:6])))
    return ev


def confirm_cli(sb_path: Path, name: str, answer=input) -> dict:
    """Command-line verification: you confirm each line, then all lines, are your own voice.
    The studio cannot recognise voices; this records YOUR statement."""
    sb, pdir = _load(sb_path)
    ids = scene_ids(sb)
    for s in sb["scenes"]:
        st = provenance.status(pdir, [s["id"]])[s["id"]]
        if st == "verified":
            continue
        if st not in ("recorded", "uploaded", "file", "full"):
            raise SystemExit(f"[voice] {s['id']} is '{st}' — it cannot be confirmed")
        rec = provenance.load(pdir)["scenes"].get(s["id"]) or {}
        what = (f"the AI voice you generated with {rec.get('tool')}, and correct" if rec.get("source") == "ai"
                else "your own voice")
        a = answer(f"{s['id']}: {s['narration']}\n  Did you listen to audio/{s['id']}.wav, and is it {what}? (yes/no) ")
        if a.strip().lower() != "yes":
            raise SystemExit("[voice] not confirmed; nothing more changed")
        provenance.verify(pdir, s["id"])
    src = provenance.sources(pdir, ids)
    stmt = provenance.declaration_text(len(ids), src["source"], src["tools"])
    if answer(f"{stmt}\nType I CONFIRM to agree: ").strip().upper() != "I CONFIRM":
        raise SystemExit("[voice] confirmation not given")
    d = provenance.declare(pdir, ids, name)
    update_meta(sb_path)
    print(f"[voice] confirmed by {d['name']} — run build/render again (studio resume --from build)")
    return d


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
