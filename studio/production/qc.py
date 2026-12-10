#!/usr/bin/env python3
"""Quality gate for a produced Mode B video. Writes qc_report.json / .md.

  python3 -m studio.production.qc <data>/projects/<slug>/storyboard.json

Checks: content (claims, lint), duration vs format limits, visual coverage,
asset licences, narration source, pacing, loudness / true peak, voice-over vs
music margin, black/frozen frames, subtitle timing / reading speed / overlaps.
Levels: fail (must fix), warn (review), info.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from studio import config
from studio.mode_b import checks

sys.path.insert(0, str(config.REPO / "scripts"))
from lib.studio import duration as media_duration  # noqa: E402

ALLOWED_LICENCES = ("Apache-2.0", "CreativeML Open RAIL++-M", "MIT", "CC0", "original")
SHORTS_MAX_S = 120          # user requirement (platform allows ~180 s — verify)


def _i(level, check, msg, scene=None):
    return {"level": level, "check": check, "scene": scene, "message": msg}


def loudness(path: str) -> dict:
    r = subprocess.run(["ffmpeg", "-nostats", "-i", path, "-filter_complex", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    tail = r.stderr[r.stderr.rfind("Summary:"):]
    i = re.search(r"I:\s+(-?[\d.]+) LUFS", tail)
    p = re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail)
    return {"lufs": float(i.group(1)) if i else None, "true_peak": float(p.group(1)) if p else None}


def black_freeze(path: str) -> dict:
    r = subprocess.run(["ffmpeg", "-i", path, "-vf", "blackdetect=d=0.4:pix_th=0.08,freezedetect=n=0.002:d=2.5",
                        "-an", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return {"black": re.findall(r"black_start:([\d.]+)", r.stderr),
            "freeze": re.findall(r"freeze_start: ([\d.]+)", r.stderr)}


def run_qc(sb_path: Path) -> dict:
    pdir = sb_path.parent
    sb = json.loads(sb_path.read_text(encoding="utf-8"))
    claims = json.loads((pdir / "claims.json").read_text(encoding="utf-8"))
    timing = json.loads((pdir / "timing.json").read_text(encoding="utf-8"))
    project = json.loads((pdir / "project.json").read_text(encoding="utf-8"))
    final = Path(project["output_dir"]) / f"{sb['slug']}.mp4"
    issues = checks.check_claims(sb, claims) + checks.lint_script(sb)
    measures: dict = {}

    # duration
    if final.exists():
        d = media_duration(str(final))
        measures["duration_s"] = round(d, 2)
        if sb.get("format") == "shorts" and d > SHORTS_MAX_S:
            issues.append(_i("fail", "duration", f"Short is {d:.1f} s > {SHORTS_MAX_S} s limit"))
        tgt = sb.get("target_duration_s")
        if tgt and abs(d - tgt) > tgt * 0.15:
            issues.append(_i("warn", "duration", f"{d:.1f} s vs target {tgt} s"))
    else:
        issues.append(_i("fail", "render", f"final video missing: {final}"))

    # visuals: coverage + licences + pacing
    for s, p in zip(sb["scenes"], timing["scenes"]):
        v = s["visual"]
        if v["source"] == "missing":
            issues.append(_i("fail", "visuals", f"no visual yet (alternative required): {v.get('need', '')}", s["id"]))
            continue
        asset = pdir / v.get("asset", f"clips/{s['id']}.anim.mp4")
        if v["source"] == "footage" and not asset.with_name(asset.name + ".source.json").exists():
            issues.append(_i("fail", "licence", f"footage without source/licence record: {asset.name}", s["id"]))
        if not asset.exists():
            issues.append(_i("fail", "visuals", f"missing visual {v['asset']}", s["id"]))
        if v["source"] == "generated":
            meta = asset.with_suffix(".meta.json")
            lic = json.loads(meta.read_text(encoding="utf-8")).get("licence", "") if meta.exists() else ""
            if not lic.startswith(ALLOWED_LICENCES):
                issues.append(_i("fail", "licence", f"image licence not approved: {lic or 'unknown'}", s["id"]))
        if p["duration"] > 14:
            issues.append(_i("warn", "pacing", f"single shot {p['duration']} s — consider splitting", s["id"]))
    durs = [p["duration"] for p in timing["scenes"]]
    measures["avg_shot_s"] = round(sum(durs) / len(durs), 2)
    measures["max_shot_s"] = max(durs)

    # narration source: provenance of every line (the studio cannot identify voices; "verified"
    # means the speaker confirmed it). Test/placeholder/unverified narration fails QC.
    from studio.production import provenance
    ev = provenance.evaluate(pdir, [s["id"] for s in sb["scenes"]])
    vm = pdir / "audio" / "voice.meta.json"
    if vm.exists():
        measures["voice_engine"] = json.loads(vm.read_text(encoding="utf-8")).get("engine")
    measures["voice_states"] = ev["counts"]
    if not ev["publishable"]:
        kind = "TEST/placeholder audio" if ev["has_test_audio"] else "narration not verified/confirmed by you"
        issues.append(_i("fail", "voice", f"{kind}: " + "; ".join(ev["reasons"][:8])))
    elif (timing.get("voice") or {}).get("digest") != ev["digest"]:
        issues.append(_i("fail", "voice", "the narration changed after the video was built — produce it again"))

    # audio
    if final.exists():
        ld = loudness(str(final))
        measures.update(ld)
        if ld["lufs"] is None or abs(ld["lufs"] + 14) > 1.0:
            issues.append(_i("warn", "audio", f"integrated loudness {ld['lufs']} LUFS (target -14 ±1)"))
        if ld["true_peak"] is not None and ld["true_peak"] > -0.5:
            issues.append(_i("warn", "audio", f"peak {ld['true_peak']} dBFS (target ≤ -1)"))
        work = Path(project["output_dir"]) / "work"
        voice, music_f = work / "narration_scenes.wav", pdir / project["music"]["file"]
        if voice.exists() and music_f.exists():
            v_l = loudness(str(voice))["lufs"]
            vol = float(project["music"]["volume"])
            r = subprocess.run(["ffmpeg", "-nostats", "-i", str(music_f), "-af", f"volume={vol},ebur128", "-f", "null", "-"],
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
            mm = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
            if v_l is not None and mm:
                margin = round(v_l - float(mm[-1]), 1)
                measures["voice_over_music_db"] = margin
                if margin < 10:
                    issues.append(_i("warn", "audio", f"voice only {margin} dB above music bed (before ducking); target ≥ 10"))
        bf = black_freeze(str(final))
        measures.update({"black_segments": len(bf["black"]), "freeze_segments": len(bf["freeze"])})
        for t in bf["black"]:
            if 0.5 < float(t) < measures.get("duration_s", 0) - 1:
                issues.append(_i("warn", "frames", f"black frames at {t} s"))
        for t in bf["freeze"]:
            issues.append(_i("warn", "frames", f"frozen picture from {t} s (≥2.5 s)"))

    # subtitles
    cues = timing["cues"]
    total = timing["total_s"]
    worst_cps = 0.0
    for a, b in zip(cues, cues[1:]):
        if b["start"] < a["end"] - 0.01:
            issues.append(_i("fail", "subtitles", f"overlap at {b['start']} s"))
    for c in cues:
        dur = c["end"] - c["start"]
        cps = len(c["text"].replace(" ", "")) / max(dur, 0.01)
        worst_cps = max(worst_cps, cps)
        if dur < 0.7:
            issues.append(_i("warn", "subtitles", f"cue shorter than 0.7 s at {c['start']} s: {c['text'][:20]}"))
        if c["end"] > total + 0.1:
            issues.append(_i("fail", "subtitles", f"cue ends after video at {c['start']} s"))
        if len(c["text"]) > 42:
            issues.append(_i("warn", "subtitles", f"long cue ({len(c['text'])} chars) at {c['start']} s"))
    measures["subtitle_cues"] = len(cues)
    measures["max_chars_per_s"] = round(worst_cps, 1)
    if worst_cps > 22:
        issues.append(_i("warn", "subtitles", f"fastest cue {worst_cps:.1f} chars/s (target ≤ 22 for Telugu, estimate)"))

    level = "fail" if any(i["level"] == "fail" for i in issues) else (
        "warn" if any(i["level"] == "warn" for i in issues) else "pass")
    report = {"result": level, "video": str(final), "measures": measures, "issues": issues}
    (pdir / "qc_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    md = [f"# QC report — {sb['title']}", "", f"**Result: {level.upper()}**", "", "## Measures", ""]
    md += [f"- {k}: {v}" for k, v in measures.items()]
    md += ["", "## Issues", "", "| level | check | scene | message |", "|---|---|---|---|"]
    order = {"fail": 0, "warn": 1, "info": 2}
    for i in sorted(issues, key=lambda x: order[x["level"]]):
        md.append(f"| {i['level']} | {i['check']} | {i['scene'] or ''} | {i['message']} |")
    (pdir / "qc_report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return report


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("storyboard", type=Path)
    a = ap.parse_args()
    r = run_qc(a.storyboard.resolve())
    print(f"[qc] {r['result'].upper()}: " + ", ".join(f"{k}={v}" for k, v in r["measures"].items()))
    for i in r["issues"]:
        if i["level"] != "info":
            print(f"  {i['level']:4} {i['check']:9} {i['scene'] or '':4} {i['message']}")


if __name__ == "__main__":
    main()
