#!/usr/bin/env python3
"""Generate subtitles with OpenAI Whisper (local, free; runs on CPU).

Outputs SRT + VTT + styled ASS (Telugu-capable font) + word-level JSON, and can
optionally burn the subtitles into a video.

Examples
--------
  # Telugu narration -> subtitles/story.te.{srt,vtt,ass,json}
  python3 scripts/make_subtitles.py assets/audio/narration.wav --language te --model small

  # English, auto-detect language, then burn into a video (Shorts style)
  python3 scripts/make_subtitles.py output/video.mp4 --burn output/video_subbed.mp4 --style shorts

  # Translate Telugu speech to English subtitles
  python3 scripts/make_subtitles.py narration.wav --language te --task translate

  # Only re-style / burn an existing SRT (no Whisper run)
  python3 scripts/make_subtitles.py --srt subtitles/story.srt --burn out.mp4 --video in.mp4

Model guide (CPU): tiny/base = fast drafts; small = good Telugu/Hindi; medium/large
= best accuracy, slow. Telugu (te) and Hindi (hi) are supported by all multilingual
models; *.en models are English-only.
"""
from __future__ import annotations

import argparse
import re
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.studio import (AUDIO_ARGS, FINAL_VIDEO_ARGS, ROOT, TELUGU_FONT_FAMILY,  # noqa: E402
                        cap_whisper_model, log, probe, run, srt_time, subs_filter, write_json)

STYLES = {
    # name: (font size @1080 short side, margin_v, outline, alignment[2=bottom-center, 5=middle])
    "youtube": dict(size=58, margin_v=70, outline=3, align=2, bold=0),
    "shorts": dict(size=78, margin_v=420, outline=5, align=2, bold=1),
    "cinematic": dict(size=52, margin_v=60, outline=2, align=2, bold=0),
    "devotional": dict(size=60, margin_v=80, outline=3, align=2, bold=1),
}


SENTENCE_END = (".", "!", "?", "।", "॥", "|", "…")


def transcribe(media: str, model_name: str, language: str | None, task: str,
               initial_prompt: str | None) -> dict:
    warnings.filterwarnings("ignore")
    import whisper  # lazy: torch import is slow
    model_name = cap_whisper_model(model_name)
    log(f"loading whisper model '{model_name}' (cached in ~/.cache/whisper)")
    model = whisper.load_model(model_name, device="cpu")
    log(f"transcribing {media} (language={language or 'auto'}, task={task})")
    return model.transcribe(media, language=language, task=task, fp16=False,
                            word_timestamps=True, initial_prompt=initial_prompt,
                            condition_on_previous_text=False, verbose=None)


def split_segments(segments: list[dict], max_chars: int) -> list[dict]:
    """Split long Whisper segments into subtitle-sized cues using word timings."""
    cues = []
    for seg in segments:
        words = seg.get("words") or []
        text = seg["text"].strip()
        if not words or len(text) <= max_chars:
            if text:
                cues.append({"start": seg["start"], "end": seg["end"], "text": text})
            continue
        cur, start, prev_end = "", None, seg["start"]
        for w in words:
            token = w["word"]
            if start is None:
                start = w["start"]
            if cur and len((cur + token).strip()) > max_chars:
                cues.append({"start": start, "end": prev_end, "text": cur.strip()})
                cur, start = "", w["start"]
            cur += token
            prev_end = w["end"]
            # end the cue at a sentence boundary once it has some substance
            if cur.strip().endswith(SENTENCE_END) and len(cur.strip()) >= max_chars * 0.35:
                cues.append({"start": start, "end": prev_end, "text": cur.strip()})
                cur, start = "", None
        if cur.strip():
            cues.append({"start": start, "end": prev_end, "text": cur.strip()})
    # avoid overlaps / flashes
    for i, c in enumerate(cues):
        if i + 1 < len(cues):
            c["end"] = min(c["end"], cues[i + 1]["start"])
        c["end"] = max(c["end"], c["start"] + 0.5)
    return cues


def write_srt(cues, path: Path) -> None:
    lines = []
    for i, c in enumerate(cues, 1):
        lines += [str(i), f"{srt_time(c['start'])} --> {srt_time(c['end'])}", c["text"], ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def write_vtt(cues, path: Path) -> None:
    lines = ["WEBVTT", ""]
    for c in cues:
        lines += [f"{srt_time(c['start']).replace(',', '.')} --> {srt_time(c['end']).replace(',', '.')}",
                  c["text"], ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def ext(base: Path, suffix: str) -> Path:
    """base + suffix without clobbering dotted names like story.te"""
    return Path(str(base) + suffix)


def ass_time(t: float) -> str:
    h, rem = divmod(max(t, 0), 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def write_ass(cues, path: Path, width: int, height: int, style: str, font: str) -> None:
    st = STYLES[style]
    scale = min(width, height) / 1080
    size = int(st["size"] * scale)
    margin_v = int(st["margin_v"] * (height / 1920 if height > width else height / 1080))
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font},{size},&H00FFFFFF,&H0000D7FF,&H00000000,&H80000000,{st['bold']},0,0,0,100,100,0,0,1,{st['outline']},1,{st['align']},60,60,{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    for c in cues:
        text = c["text"].replace("\n", "\\N")
        fade = "{\\fad(120,120)}"
        ev.append(f"Dialogue: 0,{ass_time(c['start'])},{ass_time(c['end'])},Default,,0,0,0,,{fade}{text}")
    path.write_text(header + "\n".join(ev) + "\n", encoding="utf-8")


def parse_srt(path: Path) -> list[dict]:
    def t(s):
        h, m, rest = s.strip().split(":")
        sec, ms = rest.split(",")
        return int(h) * 3600 + int(m) * 60 + int(sec) + int(ms) / 1000
    cues = []
    for block in re.split(r"\n\s*\n", path.read_text(encoding="utf-8").strip()):
        lines = block.strip().splitlines()
        if len(lines) >= 3 and "-->" in lines[1]:
            a, b = lines[1].split("-->")
            cues.append({"start": t(a), "end": t(b), "text": "\n".join(lines[2:])})
    return cues


def burn(video: str, ass: Path, out: str) -> None:
    vf = subs_filter(ass)
    run(["ffmpeg", "-i", video, "-vf", vf, *FINAL_VIDEO_ARGS, "-map", "0:v", "-map", "0:a?",
         *AUDIO_ARGS, out])
    log(f"burned subtitles -> {out}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("media", nargs="?", help="audio or video file to transcribe")
    ap.add_argument("--srt", help="use an existing SRT instead of running Whisper")
    ap.add_argument("--model", default="small", help="tiny|base|small|medium|large-v3|turbo (default small)")
    ap.add_argument("--language", help="te, hi, en, ... (default: auto-detect)")
    ap.add_argument("--task", default="transcribe", choices=["transcribe", "translate"])
    ap.add_argument("--prompt", help="initial prompt: names/spellings to bias Whisper (e.g. 'అర్జునుడు, కృష్ణుడు')")
    ap.add_argument("--max-chars", type=int, default=42, help="max characters per cue")
    ap.add_argument("-o", "--out-base", help="output path without extension (default subtitles/<name>[.<lang>])")
    ap.add_argument("--style", default="youtube", choices=list(STYLES))
    ap.add_argument("--font", default=TELUGU_FONT_FAMILY, help="ASS font family (Noto Sans Telugu covers Telugu+Latin)")
    ap.add_argument("--video", help="video to size the ASS for / burn into (default: media if it is a video)")
    ap.add_argument("--burn", metavar="OUT.mp4", help="burn subtitles into the video and write OUT.mp4")
    a = ap.parse_args()

    if not a.media and not a.srt:
        ap.error("give a media file to transcribe or --srt")
    video = a.video or (a.media if a.media and any(
        s.get("codec_type") == "video" for s in probe(a.media)["streams"]) else None)
    w, h = 1920, 1080
    if video:
        vs = next(s for s in probe(video)["streams"] if s["codec_type"] == "video")
        w, h = int(vs["width"]), int(vs["height"])
    if a.style == "youtube" and h > w:
        a.style = "shorts"

    if a.srt:
        cues = parse_srt(Path(a.srt))
        base = Path(a.out_base) if a.out_base else Path(a.srt).with_suffix("")
        lang = a.language or "xx"
    else:
        result = transcribe(a.media, a.model, a.language, a.task, a.prompt)
        lang = "en" if a.task == "translate" else (a.language or result.get("language", "xx"))
        cues = split_segments(result["segments"], a.max_chars)
        base = Path(a.out_base) if a.out_base else ROOT / "subtitles" / f"{Path(a.media).stem}.{lang}"
        base.parent.mkdir(parents=True, exist_ok=True)
        write_json(ext(base, ".json"), {
            "source": str(a.media), "model": a.model, "language": lang, "task": a.task,
            "text": result["text"].strip(),
            "segments": [{"start": s["start"], "end": s["end"], "text": s["text"].strip(),
                          "words": [{"start": x["start"], "end": x["end"], "word": x["word"]}
                                    for x in s.get("words", [])]} for s in result["segments"]],
        })
        write_srt(cues, ext(base, ".srt"))
        write_vtt(cues, ext(base, ".vtt"))
    write_ass(cues, ext(base, ".ass"), w, h, a.style, a.font)
    log(f"{len(cues)} cues -> {base}.srt/.vtt/.ass" + ("/.json" if not a.srt else ""))
    print(ext(base, ".srt"))
    if a.burn:
        if not video:
            ap.error("--burn needs a video (pass --video when transcribing audio)")
        burn(video, ext(base, ".ass"), a.burn)


if __name__ == "__main__":
    main()
