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
from pathlib import Path, PureWindowsPath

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


_PROFILE_CACHE: dict | None = None


def hardware_profile() -> dict:
    """The selected hardware profile (config/profiles/<name>.json), or {} when none is
    selected. Selection: env HKSTORIES_PROFILE (the value "none" = no profile), else
    "profile" in studio.local.json.
    With no profile every setting below is left to FFmpeg's defaults (unchanged
    Phase 1 behaviour)."""
    global _PROFILE_CACHE
    if _PROFILE_CACHE is None:
        name = os.environ.get("HKSTORIES_PROFILE", "").strip()
        local = ROOT / "studio.local.json"
        if name.lower() == "none":  # explicit: no profile, ignore studio.local.json (used by the tests)
            name, local = "", None
        if not name and local is not None and local.exists():
            name = (json.loads(local.read_text(encoding="utf-8-sig")).get("profile") or "").strip()
        _PROFILE_CACHE = {}
        if name:
            f = ROOT / "config" / "profiles" / f"{name}.json"
            if not f.exists():
                raise SystemExit(f"Unknown hardware profile '{name}' (no {f})")
            _PROFILE_CACHE = json.loads(f.read_text(encoding="utf-8-sig"))
    return _PROFILE_CACHE


def ffmpeg_thread_args(cmd: list[str]) -> list[str]:
    """Insert the profile's FFmpeg thread limits into an ffmpeg command line:
    global -filter_threads/-filter_complex_threads, and -threads for the output
    (placed just before the output path, which is the last argument)."""
    prof = hardware_profile()
    t, ft = prof.get("ffmpeg_threads"), prof.get("ffmpeg_filter_threads")
    if not cmd or cmd[0] != "ffmpeg" or (not t and not ft):
        return cmd
    glob = []
    if ft:
        glob += ["-filter_threads", str(ft), "-filter_complex_threads", str(ft)]
    out = [*cmd[:1], *glob, *cmd[1:]]
    if t:
        out = [*out[:-1], "-threads", str(t), out[-1]]
    return out


WHISPER_SIZES = ["tiny", "base", "small", "medium", "large", "large-v2", "large-v3", "turbo"]


def cap_whisper_model(name: str) -> str:
    """Lower the Whisper model to the profile's whisper_max_model (memory limit)."""
    cap = hardware_profile().get("whisper_max_model")
    if not cap or name not in WHISPER_SIZES or cap not in WHISPER_SIZES:
        return name
    if WHISPER_SIZES.index(name) > WHISPER_SIZES.index(cap):
        log(f"hardware profile '{hardware_profile().get('name')}': whisper '{name}' -> '{cap}' (memory limit)")
        return cap
    return name


def run(cmd: list[str], quiet: bool = True) -> subprocess.CompletedProcess:
    """Run a command, raising with stderr tail on failure."""
    cmd = [str(c) for c in cmd]
    log("$ " + " ".join(shlex.quote(c) for c in cmd[:6]) + (" ..." if len(cmd) > 6 else ""))
    cmd = ffmpeg_thread_args(cmd)
    if cmd[0] == "ffmpeg" and quiet:
        cmd = [cmd[0], "-hide_banner", "-loglevel", "error", "-y", *cmd[1:]]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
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


def ffmpeg_abs_path(path: str | Path, windows: bool | None = None, pathmod=None) -> str:
    """Absolute path with forward slashes, for FFmpeg filter options (FFmpeg on Windows
    accepts C:/...).

    POSIX: Path.resolve() (unchanged behaviour). Windows: os.path.abspath, NOT resolve():
    on Windows resolve() goes through ntpath.realpath, which for a path that does not exist
    rebuilds it with ntpath.join, and join reads any segment that looks like "<letter>:..."
    as a new drive and drops everything before it ("/x/a:b/c.ass" -> "a:b/c.ass").
    abspath only normalises the string (and adds the current drive), so every segment is
    kept. `windows`/`pathmod` exist so tests can run the Windows branch on any OS."""
    if windows is None:
        windows = os.name == "nt"
    if windows:
        pm = pathmod or os.path
        return PureWindowsPath(pm.abspath(str(path))).as_posix()
    return Path(path).resolve().as_posix()


def ass_escape(s: str) -> str:
    """Two-level escaping of a filter option value inside an -vf/-filter_complex graph.
    FFmpeg unescapes twice: once when it splits the graph into filters, once when it splits
    the filter's key=value options. ':' -> '\\:' -> '\\\\:'; ',' '[' ']' ';' need only the graph level."""
    level1 = "".join("\\" + c if c in "\\:'" else c for c in s)            # option value
    return "".join("\\" + c if c in "\\'[],;" else c for c in level1)      # filter graph


def ass_escape_path(path: str | Path) -> str:
    """Escape a path for use as a filter option value (ass=filename=..., fontsdir=...):
    absolute, forward slashes on every OS (the drive-letter colon is then the only Windows
    special case), two escaping levels."""
    return ass_escape(ffmpeg_abs_path(path))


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
