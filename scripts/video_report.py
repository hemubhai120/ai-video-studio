#!/usr/bin/env python3
"""Generate technical metadata, a scene report and YouTube metadata for a video.

Writes <out>.json and <out>.md containing:
  * container / stream info (resolution, fps, codecs, bitrates, duration)
  * loudness (integrated LUFS, true peak) via ebur128
  * detected scene cuts (ffmpeg scene score) with timestamps
  * black-frame and silence warnings
  * optional: YouTube title/description/tags/chapters from a project JSON,
    plus the subtitle transcript

Examples
--------
  python3 scripts/video_report.py output/final.mp4
  python3 scripts/video_report.py output/final.mp4 --project projects/demo/project.json \
      --subs subtitles/demo.te.srt -o output/final_report
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.studio import load_json, log, probe, write_json  # noqa: E402


def ff_stderr(args: list[str]) -> str:
    return subprocess.run(["ffmpeg", "-hide_banner", "-nostats", *args, "-f", "null", "-"],
                          capture_output=True, text=True, encoding="utf-8", errors="replace").stderr


def scene_cuts(path: str, threshold: float) -> list[float]:
    err = ff_stderr(["-i", path, "-an", "-vf", f"select='gt(scene,{threshold})',showinfo"])
    return [round(float(m), 3) for m in re.findall(r"pts_time:([\d.]+)", err)]


def loudness(path: str) -> dict:
    err = ff_stderr(["-i", path, "-vn", "-af", "ebur128=peak=true"])
    tail = err[err.rfind("Summary:"):]
    i = re.search(r"I:\s+(-?[\d.]+) LUFS", tail)
    p = re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail)
    return {"integrated_lufs": float(i.group(1)) if i else None,
            "true_peak_dbtp": float(p.group(1)) if p else None}


def black_and_silence(path: str, has_audio: bool) -> dict:
    err = ff_stderr(["-i", path, "-vf", "blackdetect=d=0.5:pix_th=0.10",
                     *(["-af", "silencedetect=n=-45dB:d=1.5"] if has_audio else ["-an"])])
    black = [{"start": float(a), "end": float(b)} for a, b in
             re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", err)]
    s_start = re.findall(r"silence_start: ([\d.]+)", err)
    s_end = re.findall(r"silence_end: ([\d.]+)", err)
    silence = [{"start": float(a), "end": float(b) if i < len(s_end) else None}
               for i, (a, b) in enumerate(zip(s_start, s_end + [None] * len(s_start)))]
    return {"black_segments": black, "silences": silence}


def stream_info(info: dict) -> dict:
    fmt = info["format"]
    out = {"file": fmt["filename"], "duration_s": round(float(fmt["duration"]), 3),
           "size_mb": round(int(fmt["size"]) / 1e6, 2),
           "bitrate_kbps": round(int(fmt.get("bit_rate", 0)) / 1000), "streams": []}
    for s in info["streams"]:
        e = {"type": s["codec_type"], "codec": s.get("codec_name")}
        if s["codec_type"] == "video":
            num, den = s["r_frame_rate"].split("/")
            e.update(width=s["width"], height=s["height"], fps=round(int(num) / int(den), 3),
                     pix_fmt=s.get("pix_fmt"), profile=s.get("profile"),
                     aspect=f"{s['width']}:{s['height']}")
        elif s["codec_type"] == "audio":
            e.update(sample_rate=int(s["sample_rate"]), channels=s["channels"],
                     bitrate_kbps=round(int(s.get("bit_rate", 0)) / 1000))
        out["streams"].append(e)
    return out


def youtube_meta(project: dict, scenes: list[dict]) -> dict:
    meta = dict(project.get("youtube", {}))
    meta.setdefault("title", project.get("title", ""))
    chapters, t = [], 0.0
    for s in scenes:
        if s.get("chapter"):
            chapters.append(f"{int(t // 60)}:{int(t % 60):02d} {s['chapter']}")
        t += float(s.get("duration", 0))
    if chapters and not chapters[0].startswith("0:00"):
        chapters.insert(0, "0:00 Intro")
    meta["chapters"] = chapters
    desc = meta.get("description", "")
    if len(chapters) >= 3:  # YouTube needs >=3 chapters starting at 0:00
        desc = (desc + "\n\n" if desc else "") + "\n".join(chapters)
    meta["description_full"] = desc
    return meta


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("-o", "--out-base", help="output path without extension (default: <video>_report)")
    ap.add_argument("--project", help="project.json for scene list + YouTube metadata")
    ap.add_argument("--subs", help="SRT to include as transcript")
    ap.add_argument("--scene-threshold", type=float, default=0.30)
    a = ap.parse_args()

    info = probe(a.video)
    tech = stream_info(info)
    has_audio = any(s["type"] == "audio" for s in tech["streams"])
    log("analysing scenes / loudness / black frames ...")
    report = {"technical": tech,
              "loudness": loudness(a.video) if has_audio else None,
              "scene_cuts_s": scene_cuts(a.video, a.scene_threshold),
              **black_and_silence(a.video, has_audio)}
    warnings = []
    v = next((s for s in tech["streams"] if s["type"] == "video"), None)
    if v and max(v["width"], v["height"]) < 1920:
        warnings.append("resolution below 1080p")
    if report["loudness"] and report["loudness"]["integrated_lufs"] is not None and \
            not -16.5 <= report["loudness"]["integrated_lufs"] <= -11.5:
        warnings.append(f"loudness {report['loudness']['integrated_lufs']} LUFS (YouTube target ~-14)")
    if report["black_segments"]:
        warnings.append(f"{len(report['black_segments'])} black segment(s) >= 0.5 s")
    report["warnings"] = warnings

    if a.project:
        project = load_json(a.project)
        scenes = project.get("scenes", [])
        report["project"] = {"title": project.get("title"), "format": project.get("format")}
        t, rows = 0.0, []
        for i, s in enumerate(scenes, 1):
            d = float(s.get("duration", 0))
            rows.append({"scene": i, "start": round(t, 2), "end": round(t + d, 2),
                         "source": s.get("image") or s.get("video") or s.get("color"),
                         "motion": s.get("motion"), "transition": s.get("transition"),
                         "caption": s.get("caption"), "chapter": s.get("chapter")})
            t += d
        report["scenes"] = rows
        report["youtube"] = youtube_meta(project, scenes)
    if a.subs:
        report["transcript_srt"] = Path(a.subs).read_text(encoding="utf-8")

    base = Path(a.out_base) if a.out_base else Path(a.video).with_name(Path(a.video).stem + "_report")
    write_json(str(base) + ".json", report)

    md = [f"# Video report: {Path(a.video).name}", "", "## Technical", "",
          f"- Duration: {tech['duration_s']} s, size {tech['size_mb']} MB, {tech['bitrate_kbps']} kb/s"]
    for s in tech["streams"]:
        md.append("- " + ", ".join(f"{k}={v}" for k, v in s.items()))
    if report["loudness"]:
        md.append(f"- Loudness: {report['loudness']['integrated_lufs']} LUFS, "
                  f"peak {report['loudness']['true_peak_dbtp']} dBFS")
    md += ["", "## Scene cuts detected", "",
           ", ".join(f"{t:.2f}s" for t in report["scene_cuts_s"]) or "(none above threshold — "
           "crossfades are gradual and often not detected as cuts)"]
    if report.get("scenes"):
        md += ["", "## Scene plan", "", "| # | start | end | source | motion | transition | caption |",
               "|---|---|---|---|---|---|---|"]
        for r in report["scenes"]:
            md.append(f"| {r['scene']} | {r['start']} | {r['end']} | {Path(str(r['source'])).name} | "
                      f"{r['motion'] or ''} | {r['transition'] or ''} | {r['caption'] or ''} |")
    if report.get("youtube"):
        y = report["youtube"]
        md += ["", "## YouTube metadata", "", f"**Title:** {y.get('title', '')}", "",
               "**Description:**", "", "```", y.get("description_full", ""), "```", "",
               f"**Tags:** {', '.join(y.get('tags', []))}"]
    md += ["", "## Warnings", ""] + ([f"- {w}" for w in warnings] or ["- none"])
    Path(str(base) + ".md").write_text("\n".join(md) + "\n", encoding="utf-8")
    log(f"wrote {base}.json and {base}.md")
    print(f"{base}.md")


if __name__ == "__main__":
    main()
