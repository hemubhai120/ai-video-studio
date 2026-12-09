"""Shared helpers for the AI Video Studio scripts.

Every script in scripts/ imports this module (it adds scripts/ to sys.path
itself), so presets, encoder settings and ffprobe logic live in one place.
"""
from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "output"
FONTS_DIR = ROOT / "assets" / "fonts"

# --------------------------------------------------------------------------
# Format presets. All final renders are 1080p class, 30 fps, H.264 + AAC.
# --------------------------------------------------------------------------
PRESETS = {
    "youtube": {"w": 1920, "h": 1080, "label": "YouTube 16:9 1080p"},
    "landscape": {"w": 1920, "h": 1080, "label": "YouTube 16:9 1080p"},
    "16:9": {"w": 1920, "h": 1080, "label": "YouTube 16:9 1080p"},
    "shorts": {"w": 1080, "h": 1920, "label": "YouTube Shorts 9:16 1080x1920"},
    "portrait": {"w": 1080, "h": 1920, "label": "YouTube Shorts 9:16 1080x1920"},
    "9:16": {"w": 1080, "h": 1920, "label": "YouTube Shorts 9:16 1080x1920"},
    "square": {"w": 1080, "h": 1080, "label": "Square 1:1 1080x1080"},
}
FPS = 30

# Encoder settings for the *final* deliverable (YouTube recommended-ish).
FINAL_VIDEO_ARGS = [
    "-c:v", "libx264", "-preset", "medium", "-crf", "18",
    "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.2",
    "-movflags", "+faststart",
]
# Faster settings for intermediate files (still visually lossless-ish).
INTERMEDIATE_VIDEO_ARGS = [
    "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p",
]
AUDIO_ARGS = ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]

# Telugu-capable fonts (installed via apt: fonts-noto-core). Project-local
# fonts dropped in assets/fonts/ take priority.
TELUGU_FONT_FAMILY = "Noto Sans Telugu"
TELUGU_SERIF_FAMILY = "Noto Serif Telugu"


def preset(name: str) -> tuple[int, int]:
    key = (name or "youtube").lower()
    if key not in PRESETS:
        raise SystemExit(f"Unknown format '{name}'. Use one of: {', '.join(PRESETS)}")
    p = PRESETS[key]
    return p["w"], p["h"]


def log(msg: str) -> None:
    print(f"[studio] {msg}", file=sys.stderr, flush=True)


def require(tool: str) -> str:
    path = shutil.which(tool)
    if not path:
        raise SystemExit(f"Required tool '{tool}' not found on PATH. Run ./setup.sh")
    return path


def run(cmd: list[str], quiet: bool = True) -> subprocess.CompletedProcess:
    """Run a command, raising with stderr tail on failure."""
    cmd = [str(c) for c in cmd]
    log("$ " + " ".join(shlex.quote(c) for c in cmd[:6]) + (" ..." if len(cmd) > 6 else ""))
    if cmd[0] == "ffmpeg" and quiet:
        cmd = [cmd[0], "-hide_banner", "-loglevel", "error", "-y", *cmd[1:]]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        tail = "\n".join(proc.stderr.strip().splitlines()[-25:])
        raise SystemExit(f"Command failed ({proc.returncode}): {cmd[0]}\n{tail}")
    return proc


def probe(path: str | Path) -> dict:
    """Return ffprobe JSON (format + streams) for a media file."""
    proc = run(["ffprobe", "-v", "error", "-print_format", "json",
                "-show_format", "-show_streams", str(path)])
    return json.loads(proc.stdout)


def duration(path: str | Path) -> float:
    info = probe(path)
    d = info.get("format", {}).get("duration")
    if d is None:
        for s in info.get("streams", []):
            if s.get("duration"):
                d = s["duration"]
                break
    return float(d or 0.0)


def has_audio(path: str | Path) -> bool:
    return any(s.get("codec_type") == "audio" for s in probe(path).get("streams", []))


def has_video(path: str | Path) -> bool:
    return any(s.get("codec_type") == "video" and s.get("disposition", {}).get("attached_pic", 0) == 0
               for s in probe(path).get("streams", []))


def ensure_parent(path: str | Path) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def fit_filter(w: int, h: int, mode: str = "cover") -> str:
    """Scale filter: 'cover' crops to fill, 'contain' pads with black bars,
    'blur' fills the background with a blurred copy (good for 16:9 -> 9:16)."""
    if mode == "contain":
        return (f"scale={w}:{h}:force_original_aspect_ratio=decrease,"
                f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1")
    if mode == "blur":
        return (f"split=2[bg][fg];[bg]scale={w}:{h}:force_original_aspect_ratio=increase,"
                f"crop={w}:{h},boxblur=30:5[bgb];[fg]scale={w}:{h}:force_original_aspect_ratio=decrease[fgs];"
                f"[bgb][fgs]overlay=(W-w)/2:(H-h)/2,setsar=1")
    return (f"scale={w}:{h}:force_original_aspect_ratio=increase,"
            f"crop={w}:{h},setsar=1")


def ass_escape_path(path: str | Path) -> str:
    """Escape a path for use inside an ffmpeg filter argument (subtitles=...)."""
    s = str(Path(path).resolve())
    return s.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'").replace(",", "\\,")


def write_json(path: str | Path, data) -> Path:
    p = ensure_parent(path)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return p


def load_json(path: str | Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def srt_time(t: float) -> str:
    t = max(0.0, t)
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    ms = int(round((s - int(s)) * 1000))
    s = int(s)
    if ms == 1000:
        s, ms = s + 1, 0
    return f"{int(h):02d}:{int(m):02d}:{s:02d},{ms:03d}"


def subs_filter(path: str | Path) -> str:
    """ffmpeg filter that burns subtitles with *complex* text shaping.

    Use this, not the `subtitles` filter: `subtitles` falls back to libass'
    simple shaper and breaks Telugu/Hindi conjuncts (e.g. ధర్మాన్ని renders
    as ధర్‌మాన్‌ని). SRT files are converted to ASS first."""
    p = Path(path)
    if p.suffix.lower() != ".ass":
        ass = p.with_name(p.name + ".auto.ass")
        run(["ffmpeg", "-i", p, ass])
        p = ass
    return f"ass=filename={ass_escape_path(p)}:shaping=complex{fontsdir_arg()}"


def fontsdir_arg() -> str:
    """fontsdir option for the subtitles filter so libass finds project fonts."""
    return f":fontsdir={ass_escape_path(FONTS_DIR)}" if any(FONTS_DIR.glob("*.[ot]tf")) else ""


os.environ.setdefault("PYTHONIOENCODING", "utf-8")
