#!/usr/bin/env python3
"""One-command production pipeline driven by a project JSON.

  scenes (images/clips + Ken Burns + transitions)
    -> narration (one file, or one file per scene; scenes auto-stretch to fit)
    -> HyperFrames intro / outro cards (optional)
    -> subtitles (Whisper | scene captions | existing SRT)
    -> background music (ducked) + sound effects
    -> final 1080p MP4 (-14 LUFS) + thumbnail + metadata/scene report

Usage
-----
  python3 scripts/produce.py projects/my-story/project.json
  python3 scripts/produce.py projects/my-story/project.json --skip-intro --draft
  python3 scripts/new_project.py my-story --type telugu-story   # create a project first

See docs/PROJECT_FORMAT.md for every field. Paths in the JSON are resolved
relative to the project folder first, then to the repository root.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.studio import (AUDIO_ARGS, ROOT, duration, load_json, log, preset, run, srt_time,  # noqa: E402
                        write_json)

import images_to_video  # noqa: E402
import merge_narration  # noqa: E402
import concat_clips  # noqa: E402
import add_music  # noqa: E402
import render_final  # noqa: E402
import make_thumbnail  # noqa: E402


class Project:
    def __init__(self, path: str):
        self.file = Path(path).resolve()
        self.dir = self.file.parent
        self.cfg = load_json(self.file)
        self.slug = self.cfg.get("slug") or self.dir.name
        self.out = ROOT / self.cfg.get("output_dir", f"output/{self.slug}")
        self.work = self.out / "work"
        self.work.mkdir(parents=True, exist_ok=True)
        self.format = self.cfg.get("format", "youtube")

    def path(self, p: str | None) -> str | None:
        if not p:
            return None
        for base in (self.dir, ROOT):
            cand = (base / p)
            if cand.exists():
                return str(cand)
        if Path(p).exists():
            return str(Path(p).resolve())
        raise SystemExit(f"[{self.file.name}] file not found: {p}")


def plan_scenes(pr: Project) -> list[dict]:
    """Resolve paths; stretch scenes to fit their own narration clip."""
    pad = float(pr.cfg.get("scene_padding", 0.6))
    scenes = []
    for i, s in enumerate(pr.cfg["scenes"]):
        s = dict(s)
        for k in ("image", "video", "narration"):
            if s.get(k):
                s[k] = pr.path(s[k])
        if s.get("narration"):
            need = duration(s["narration"]) + float(s.get("narration_delay", 0.3)) + pad
            s["duration"] = max(float(s.get("duration", 0)), round(need, 2))
        s.setdefault("duration", float(pr.cfg.get("default_duration", 4)))
        scenes.append(s)
    return scenes


def build_scene_narration(pr: Project, scenes: list[dict]) -> str | None:
    """Place each scene's narration at that scene's start time -> one WAV."""
    items, t = [], 0.0
    for s in scenes:
        if s.get("narration"):
            items.append((s["narration"], t + float(s.get("narration_delay", 0.3))))
        t += float(s["duration"])
    if not items:
        return None
    total = t
    out = pr.work / "narration_scenes.wav"
    inputs, parts = [], []
    for i, (f, start) in enumerate(items):
        inputs += ["-i", f]
        ms = int(start * 1000)
        parts.append(f"[{i}:a]aformat=sample_rates=48000:channel_layouts=stereo,adelay={ms}|{ms}[n{i}]")
    parts.append("".join(f"[n{i}]" for i in range(len(items))) +
                 f"amix=inputs={len(items)}:normalize=0:duration=longest,apad,atrim=0:{total:.3f}[a]")
    run(["ffmpeg", *inputs, "-filter_complex", ";".join(parts), "-map", "[a]", "-ar", "48000", out])
    return str(out)


def hf_card(pr: Project, key: str) -> str | None:
    spec = pr.cfg.get(key)
    if not spec or spec.get("enabled") is False:
        return None
    out = pr.work / f"{key}.mp4"
    vars_ = dict(spec.get("vars", {}))
    for k, v in list(vars_.items()):  # media paths -> absolute (hf_render copies them in)
        if isinstance(v, str) and Path(v).suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
            vars_[k] = pr.path(v)
    vfile = pr.work / f"{key}_vars.json"
    write_json(vfile, vars_)
    cmd = ["node", str(ROOT / "scripts" / "hf_render.mjs"), spec.get("template", "title-card"),
           "--format", pr.format, "--duration", str(spec.get("duration", 4)), "--vars", str(vfile),
           "-o", str(out), "--quality", spec.get("quality", "delivery")]
    log(f"HyperFrames {key}: {' '.join(cmd[2:])}")
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode:
        raise SystemExit(f"HyperFrames {key} failed:\n{proc.stderr[-3000:]}")
    return str(out)


def caption_cues(scenes: list[dict], offset: float) -> list[dict]:
    cues, t = [], offset
    for s in scenes:
        d = float(s["duration"])
        if s.get("caption"):
            cues.append({"start": t + 0.2, "end": t + d - 0.2, "text": s["caption"]})
        t += d
    return cues


def subtitles(pr: Project, video: str, scenes: list[dict], intro_offset: float) -> tuple[str | None, str | None]:
    """Returns (srt_path, ass_path)."""
    import make_subtitles as ms
    cfg = pr.cfg.get("subtitles", {"mode": "none"})
    mode = cfg.get("mode", "none")
    if mode == "none":
        return None, None
    w, h = preset(pr.format)
    style = cfg.get("style") or ("shorts" if h > w else pr.cfg.get("style", "youtube"))
    style = style if style in ms.STYLES else "youtube"
    base = pr.out / f"{pr.slug}.{cfg.get('language') or pr.cfg.get('language', 'xx')}"
    if mode == "captions":
        cues = caption_cues(scenes, intro_offset)
        ms.write_srt(cues, ms.ext(base, ".srt"))
        ms.write_vtt(cues, ms.ext(base, ".vtt"))
    elif mode == "srt":
        cues = ms.parse_srt(Path(pr.path(cfg["srt"])))
        shutil.copy(pr.path(cfg["srt"]), ms.ext(base, ".srt"))
    elif mode == "whisper":
        lang = cfg.get("language") or pr.cfg.get("language")
        result = ms.transcribe(video, cfg.get("model", "small"), lang, cfg.get("task", "transcribe"),
                               cfg.get("prompt"))
        cues = ms.split_segments(result["segments"], int(cfg.get("max_chars", 42)))
        ms.write_srt(cues, ms.ext(base, ".srt"))
        ms.write_vtt(cues, ms.ext(base, ".vtt"))
        write_json(ms.ext(base, ".whisper.json"), {"text": result["text"], "language": result.get("language"),
                                                   "segments": result["segments"]})
    else:
        raise SystemExit(f"unknown subtitles.mode {mode}")
    ms.write_ass(cues, ms.ext(base, ".ass"), w, h, style, cfg.get("font", ms.TELUGU_FONT_FAMILY))
    log(f"subtitles: {len(cues)} cues ({mode}) -> {base}.srt")
    return str(ms.ext(base, ".srt")), (str(ms.ext(base, ".ass")) if cfg.get("burn", True) else None)


def produce(project_file: str, skip_intro: bool = False, draft: bool = False) -> dict:
    pr = Project(project_file)
    cfg = pr.cfg
    log(f"=== {cfg.get('title', pr.slug)} [{pr.format}] -> {pr.out}")
    scenes = plan_scenes(pr)

    # 1. visuals
    visual = str(pr.work / "visual.mp4")
    images_to_video.build(scenes, Path(visual), pr.format, cfg.get("transition", "fade"),
                          float(cfg.get("transition_duration", 0.8)), cfg.get("fit", "cover"),
                          float(cfg.get("zoom", 1.15)), final=False)

    # 2. narration
    narration = build_scene_narration(pr, scenes)
    if cfg.get("narration"):
        if narration:
            raise SystemExit("use either top-level 'narration' or per-scene 'narration', not both")
        narration = pr.path(cfg["narration"])
    body = visual
    if narration:
        body = merge_narration.merge(visual, narration, str(pr.work / "narrated.mp4"),
                                     fit=cfg.get("narration_fit", "extend-video"),
                                     delay=float(cfg.get("narration_delay", 0.0)) if cfg.get("narration") else 0.0,
                                     tail=float(cfg.get("narration_tail", 0.8)))
    else:  # add a silent track so later steps are uniform
        silent = str(pr.work / "narrated.mp4")
        run(["ffmpeg", "-i", visual, "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-map", "0:v",
             "-map", "1:a", "-c:v", "copy", *AUDIO_ARGS, "-shortest", silent])
        body = silent

    # 3. intro / outro cards (HyperFrames)
    parts, intro_offset = [], 0.0
    intro = None if skip_intro else hf_card(pr, "intro")
    outro = None if skip_intro else hf_card(pr, "outro")
    tdur = float(cfg.get("card_transition_duration", 0.8))
    if intro:
        parts.append(intro)
        intro_offset = duration(intro) - tdur
    parts.append(body)
    if outro:
        parts.append(outro)
    assembled = body
    if len(parts) > 1:
        assembled = concat_clips.concat(parts, str(pr.work / "assembled.mp4"), pr.format,
                                        cfg.get("card_transition", "fade"), tdur)

    # 4. subtitles (on the voice-only mix so Whisper is not confused by music)
    srt, ass = subtitles(pr, assembled, scenes, intro_offset)

    # 5. music + sfx
    music_cfg = cfg.get("music") or {}
    sfx = []
    for spec in cfg.get("sfx", []):
        path, _, rest = spec.rpartition("@")
        sfx.append(f"{pr.path(path)}@{rest}")
    mixed = assembled
    if music_cfg.get("file") or sfx:
        mixed = add_music.add_music(assembled, str(pr.work / "mixed.mp4"), pr.path(music_cfg.get("file")),
                                    float(music_cfg.get("volume", 0.18)), bool(music_cfg.get("duck", True)),
                                    float(music_cfg.get("fade_in", 1.5)), float(music_cfg.get("fade_out", 2.5)),
                                    float(music_cfg.get("start", 0.0)), sfx)

    # 6. final master
    final = str(pr.out / f"{pr.slug}.mp4")
    render_final.render(mixed, final, pr.format, cfg.get("fit", "cover"), ass,
                        pr.path(cfg.get("logo")), cfg.get("logo_pos", "br"),
                        logo_width=float(cfg.get("logo_width", 0.12)), fade=float(cfg.get("fade", 0.5)), crf=28 if draft else None)

    # 7. thumbnail
    thumb = None
    tcfg = cfg.get("thumbnail")
    if tcfg:
        thumb = str(pr.out / f"{pr.slug}_thumbnail.jpg")
        img = pr.path(tcfg.get("image")) if tcfg.get("image") else None
        make_thumbnail.make(thumb, tcfg.get("title", cfg.get("title", "")), tcfg.get("subtitle", ""),
                            image=img, video=None if img else final, at=float(tcfg.get("at", 2.0)),
                            fmt="shorts" if pr.format in ("shorts", "portrait", "9:16") else "youtube",
                            color=tcfg.get("color", "#FFD60A"), position=tcfg.get("position", "bottom"))

    # 8. report (scene plan uses the *stretched* durations + intro offset)
    plan = dict(cfg)
    plan["scenes"] = ([{"color": "intro (HyperFrames)", "duration": round(intro_offset, 2), "chapter": None}]
                      if intro else []) + scenes
    write_json(pr.work / "resolved_project.json", plan)
    rep = [sys.executable, str(ROOT / "scripts" / "video_report.py"), final, "--project",
           str(pr.work / "resolved_project.json"), "-o", str(pr.out / f"{pr.slug}_report")]
    if srt:
        rep += ["--subs", srt]
    subprocess.run(rep, check=True, capture_output=True)

    summary = {"final": final, "duration_s": round(duration(final), 2), "thumbnail": thumb,
               "subtitles_srt": srt, "report": str(pr.out / f"{pr.slug}_report.md"),
               "scenes": [{"start": None, "duration": s["duration"],
                           "source": Path(s.get("image") or s.get("video") or "color").name} for s in scenes]}
    t = intro_offset
    for s in summary["scenes"]:
        s["start"] = srt_time(t)
        t += s["duration"]
    write_json(pr.out / "summary.json", summary)
    log(f"=== DONE: {final} ({summary['duration_s']} s)")
    log(f"intermediate files are in {pr.work} (safe to delete)")
    return summary


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", help="path to project.json")
    ap.add_argument("--skip-intro", action="store_true", help="skip HyperFrames intro/outro cards")
    ap.add_argument("--draft", action="store_true", help="faster, lower-quality final encode")
    a = ap.parse_args()
    s = produce(a.project, a.skip_intro, a.draft)
    print(s["final"])


if __name__ == "__main__":
    main()
