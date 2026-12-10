#!/usr/bin/env python3
"""Compile a Mode B storyboard into a Phase 1 project.json (+ all media it needs).

  storyboard.json + audio/<scene>.wav + images/<scene>.png
    -> clips/<scene>.mp4   depth-parallax camera move (studio.production.parallax)
    -> cards/<scene>.mp4   HyperFrames fact cards   (scripts/hf_render.mjs, Phase 1)
    -> subs/<slug>.te.*    exact-text subtitles with highlights (studio.production.subtitles)
    -> music/ambient.wav   locally generated bed    (studio.production.music)
    -> project.json        consumed UNCHANGED by scripts/produce.py

  python3 -m studio.production.compile <data>/projects/<slug>/storyboard.json
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from studio import config
from studio.production import music, parallax, subtitles

sys.path.insert(0, str(config.REPO / "scripts"))
from lib.studio import duration as media_duration  # noqa: E402  (Phase 1 helper)

NARRATION_DELAY = 0.3     # same as scripts/produce.py (narration_delay default)
SCENE_PADDING = 0.35
TRANSITION = 0.5
MOVES = ["push-in", "drift-left", "pull-out", "drift-right", "rise"]
CAMERA_TO_MOVE = {"push-in": "push-in", "pull-out": "pull-out", "drift-left": "drift-left",
                  "drift-right": "drift-right", "rise": "rise"}


def _voice_check(pdir: Path, sb: dict) -> dict:
    """Narration provenance (studio.production.provenance): publishable only when every line is
    verified by the speaker and covered by their own-voice confirmation. Everything else —
    test audio, placeholders, unverified or changed takes — renders as a TECHNICAL PREVIEW."""
    from studio.production import provenance
    return provenance.evaluate(pdir, [s["id"] for s in sb["scenes"]])


def scene_durations(sb: dict, pdir: Path) -> list[dict]:
    plan = []
    for s in sb["scenes"]:
        wav = pdir / "audio" / f"{s['id']}.wav"
        if not wav.exists():
            raise SystemExit(f"missing narration {wav} — record it (voice sheet/prep) or synthesise it first")
        nd = media_duration(str(wav))
        d = nd + NARRATION_DELAY + SCENE_PADDING
        if s["visual"]["source"] == "card":
            d = max(d, 5.0)                       # give viewers time to read the card
        plan.append({"id": s["id"], "narration_s": round(nd, 3), "duration": round(d, 2), "wav": wav})
    return plan


def render_card(s: dict, pdir: Path, length: float, fmt: str) -> Path:
    v = s["visual"]
    out = pdir / v["asset"]
    vars_ = dict(v["vars"])
    if v.get("background"):
        vars_["background"] = str(pdir / v["background"])
    import hashlib
    tpl = config.REPO / "templates" / "hyperframes" / v.get("template", "fact-card") / "index.html"
    tpl_hash = hashlib.sha256(tpl.read_bytes()).hexdigest()[:16]      # re-render when the template changes
    stamp = json.dumps([vars_, round(length, 2), fmt, tpl_hash], ensure_ascii=False)
    sidecar = out.with_suffix(".meta.json")
    if out.exists() and sidecar.exists() and json.loads(sidecar.read_text(encoding="utf-8")).get("stamp") == stamp:
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    vf = out.with_suffix(".vars.json")
    vf.write_text(json.dumps(vars_, ensure_ascii=False), encoding="utf-8")
    subprocess.run(["node", str(config.REPO / "scripts" / "hf_render.mjs"), v.get("template", "fact-card"),
                    "--format", fmt, "--duration", f"{length:.2f}", "--vars", str(vf), "-o", str(out)],
                   check=True, cwd=config.REPO)
    sidecar.write_text(json.dumps({"stamp": stamp, "template": v.get("template", "fact-card")}, ensure_ascii=False),
                       encoding="utf-8")
    return out


def keyword_cues(text: str, keywords: dict[str, str], speech_start: float, speech_len: float) -> dict:
    """Cue name -> time (s from clip start) at which the keyword is spoken, estimated from the
    keyword's character position in the narration (speech rate is close to uniform per letter).
    A keyword that is not in the narration is an error: the animation would be out of sync."""
    letters = text.replace(" ", "")
    out = {}
    for name, kw in keywords.items():
        i = text.find(kw)
        if i < 0:
            raise SystemExit(f"animation cue {name!r}: keyword {kw!r} is not in the narration")
        frac = len(text[:i].replace(" ", "")) / max(len(letters), 1)
        out[name] = round(speech_start + speech_len * frac, 2)
    return out


def animation_scene(s: dict, pdir: Path, narration_s: float) -> dict:
    """An explanatory 2D animation (HyperFrames template) synced to this scene's narration:
    t0/speech come from the recorded line, cues from visual.cues {name: keyword}. Var values
    "@file:<path>" are read from the project; values naming a project file become absolute paths."""
    v = dict(s["visual"])
    vars_ = {}
    for k, val in v.get("vars", {}).items():
        if isinstance(val, str) and val.startswith("@file:"):
            val = (pdir / val[6:]).read_text(encoding="utf-8")
        elif isinstance(val, str) and val and "/" in val and (pdir / val).is_file():
            val = str(pdir / val)
        vars_[k] = val
    vars_.update({"t0": NARRATION_DELAY, "speech": round(narration_s, 2),
                  "cues": json.dumps(keyword_cues(s["narration"], v.get("cues", {}), NARRATION_DELAY, narration_s))})
    v["vars"] = vars_
    v.setdefault("asset", f"clips/{s['id']}.anim.mp4")
    return {**s, "visual": v}


def render_footage(s: dict, pdir: Path, length: float, size: tuple[int, int]) -> Path:
    """Real footage: a licensed clip (licence recorded in <clip>.source.json) trimmed from
    visual.start, cropped to the frame (visual.focus_x 0..1 picks the crop), looped if short.
    Its own audio is dropped (narration + music are mixed later)."""
    v = s["visual"]
    src = pdir / v["asset"]
    if not src.exists():
        raise SystemExit(f"{s['id']}: missing footage {src}")
    if not src.with_name(src.name + ".source.json").exists():
        raise SystemExit(f"{s['id']}: footage {src.name} has no {src.name}.source.json (source + licence)")
    out = pdir / "clips" / f"{s['id']}.footage.mp4"
    stamp = [v["asset"], v.get("start", 0), v.get("focus_x", 0.5), round(length, 2), size, src.stat().st_mtime]
    meta = out.with_suffix(".meta.json")
    if out.exists() and meta.exists() and json.loads(meta.read_text(encoding="utf-8")).get("stamp") == stamp:
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    w, h = size
    fx = float(v.get("focus_x", 0.5))
    vf = (f"scale={w}:{h}:force_original_aspect_ratio=increase,"
          f"crop={w}:{h}:(iw-{w})*{fx}:(ih-{h})/2,fps=30,format=yuv420p")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-stream_loop", "-1", "-ss", str(v.get("start", 0)), "-i", str(src),
                    "-t", f"{length:.2f}", "-vf", vf, "-an", "-c:v", "libx264", "-crf", "18", "-preset", "veryfast",
                    str(out)], check=True)
    meta.write_text(json.dumps({"stamp": stamp}), encoding="utf-8")
    return out


def render_parallax(s: dict, pdir: Path, length: float, idx: int, size: tuple[int, int]) -> Path:
    v = s["visual"]
    img = pdir / v["asset"]
    if not img.exists():
        raise SystemExit(f"missing image {img} — generate it (studio.production.images) or add a library asset")
    out = pdir / "clips" / f"{s['id']}.mp4"
    move = CAMERA_TO_MOVE.get(v.get("camera", ""), MOVES[idx % len(MOVES)])
    meta = out.with_suffix(".meta.json")
    if out.exists() and meta.exists():
        m = json.loads(meta.read_text(encoding="utf-8"))
        if abs(m.get("duration", 0) - length) < 0.05 and m.get("move") == move and out.stat().st_mtime > img.stat().st_mtime:
            return out
    if not v.get("depth_parallax", True):
        raise SystemExit("non-parallax stills: use an 'image' scene instead (handled by Phase 1 Ken Burns)")
    parallax.render(img, out, length, *size, move=move)
    return out


def compile_project(sb_path: Path, thumb_scene: str | None = None) -> Path:
    sb = json.loads(sb_path.read_text(encoding="utf-8"))
    pdir = sb_path.parent
    fmt = sb.get("format", "shorts")
    size = (1080, 1920) if fmt == "shorts" else (1920, 1080)
    need = [f"{s['id']} ({s['visual'].get('need', 'no visual chosen')})" for s in sb["scenes"]
            if s["visual"]["source"] == "missing"]
    if need:   # never silently substitute a still image for a scene that needs real footage
        raise SystemExit("scenes still need a visual (alternative required): " + "; ".join(need))
    plan = scene_durations(sb, pdir)

    scenes, cues, sfx, t = [], [], [], 0.0
    for i, (s, p) in enumerate(zip(sb["scenes"], plan)):
        length = p["duration"] + TRANSITION + 0.3
        if s["visual"]["source"] == "card":
            clip = render_card(s, pdir, length, fmt)
        elif s["visual"]["source"] == "animation":
            clip = render_card(animation_scene(s, pdir, p["narration_s"]), pdir, length, fmt)
        elif s["visual"]["source"] == "footage":
            clip = render_footage(s, pdir, length, size)
        elif s["visual"]["source"] == "generated" or s["visual"]["source"] == "library":
            clip = render_parallax(s, pdir, length, i, size)
        else:
            raise SystemExit(f"{s['id']}: visual source {s['visual']['source']!r} not supported yet")
        scenes.append({"video": str(clip.relative_to(pdir)), "narration": f"audio/{s['id']}.wav",
                       "duration": p["duration"], "transition": s.get("transition", "fade"),
                       "transition_duration": TRANSITION, "chapter": s.get("chapter")})
        scene_end = t + p["duration"]
        cues += subtitles.scene_cues(s["narration"], s.get("emphasis", []), t + NARRATION_DELAY,
                                     p["narration_s"], p["wav"], scene_end)
        for fx in s.get("sfx", []):
            f = pdir / "sfx" / f"{fx['name']}.wav"
            if not f.exists():
                music.write(f, music.whoosh(), "sfx")
            sfx.append(f"sfx/{fx['name']}.wav@{max(t + fx.get('at', 0.0) - 0.35, 0):.2f}:{fx.get('volume', 0.5)}")
        t = scene_end

    total = t
    subs_dir = pdir / "subs"
    subs_dir.mkdir(exist_ok=True)
    vcheck = _voice_check(pdir, sb)
    preview = not vcheck["publishable"]
    subs = subtitles.write_all(cues, subs_dir / f"{sb['slug']}.{sb.get('language', 'te')}",
                               watermark=subtitles.preview_mark(vcheck["has_test_audio"]) if preview else None, total=total)

    mcfg = sb.get("music", {})
    mfile = pdir / mcfg.get("file", "music/ambient.wav")
    if not mfile.exists() or media_duration(str(mfile)) < total + 2:
        music.write(mfile, music.ambient(total + 3, mcfg.get("generator_mood", "ocean")), "music",
                    mood=mcfg.get("generator_mood", "ocean"), seconds=round(total + 3, 1))

    from studio import jobs  # inside a job: renders stay in the job folder; otherwise <data>/renders/<slug>
    renders = jobs.render_dir_for(pdir, sb["slug"])
    thumb_img = sb.get("thumbnail_image")
    if thumb_scene or not thumb_img:
        thumb = thumb_scene or next(s["id"] for s in sb["scenes"] if s["visual"]["source"] == "generated")
        thumb_img = next(s["visual"]["asset"] for s in sb["scenes"] if s["id"] == thumb)
    project = {
        "_comment": "GENERATED by studio.production.compile from storyboard.json — edit the storyboard, not this file.",
        "title": sb["title"], "slug": sb["slug"], "type": "facts-short", "format": fmt,
        "language": sb.get("language", "te"), "style": "shorts" if fmt == "shorts" else "youtube",
        "fit": "cover", "output_dir": str(renders),
        "intro": {"enabled": False}, "outro": {"enabled": False},
        "transition": "fade", "transition_duration": TRANSITION,
        "scene_padding": SCENE_PADDING,
        "scenes": scenes,
        "subtitles": {"mode": "srt", "srt": str(Path(subs["burn_srt"]).relative_to(pdir)), "language": sb.get("language", "te"),
                      "burn": True, "style": "shorts" if fmt == "shorts" else "youtube"},
        "music": {"file": str(mfile.relative_to(pdir)), "volume": mcfg.get("volume", 0.16), "duck": True,
                  "fade_in": 1.5, "fade_out": 2.5},
        "sfx": sfx,
        "fade": 0.3,
        "thumbnail": {"title": sb.get("thumbnail_title", sb["title"]), "subtitle": sb.get("thumbnail_subtitle", ""),
                      "image": thumb_img},
        "youtube": sb.get("youtube", {"title": sb["title"]}),
    }
    from studio.production import branding
    project.update(branding.project_fields(sb, pdir))
    out = pdir / "project.json"
    out.write_text(json.dumps(project, ensure_ascii=False, indent=2), encoding="utf-8")
    (pdir / "timing.json").write_text(json.dumps(
        {"total_s": round(total, 2), "scenes": [{k: v for k, v in p.items() if k != "wav"} for p in plan],
         "cues": cues, "subtitles": subs, "technical_preview": preview,
         "voice": {"publishable": vcheck["publishable"], "digest": vcheck["digest"], "states": vcheck["states"],
                   "reasons": vcheck["reasons"], "has_test_audio": vcheck["has_test_audio"]}}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[compile] {len(scenes)} scenes, {total:.1f} s -> {out}"
          + (("  [TECHNICAL PREVIEW watermark: " + ("TEST/placeholder narration]" if vcheck["has_test_audio"] else "narration not yet verified/confirmed by you]")) if preview else ""))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("storyboard", type=Path)
    ap.add_argument("--thumb-scene")
    a = ap.parse_args()
    compile_project(a.storyboard.resolve(), a.thumb_scene)


if __name__ == "__main__":
    main()
