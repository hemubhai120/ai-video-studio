#!/usr/bin/env python3
"""2.5D camera move from a single still: depth map (Depth Anything V2 Small,
Apache-2.0 — the Base/Large models are non-commercial and must not be used)
plus a per-pixel parallax warp, rendered to an MP4 clip with FFmpeg.

The near parts of the image move more than the far parts, which reads as a
real camera dolly instead of a flat Ken Burns zoom. Runs on CPU.

  python3 -m studio.production.parallax img.png -o clip.mp4 --duration 6 --move push-in
Moves: push-in, pull-out, drift-left, drift-right, rise
"""
from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path

import numpy as np

from studio import config

DEPTH_MODEL = "depth-anything/Depth-Anything-V2-Small-hf"   # Apache-2.0 (Small only)
_DEPTH = None


def _sha256(p: Path) -> str:
    import hashlib
    return hashlib.sha256(p.read_bytes()).hexdigest()


def depth_cache_valid(img_path: Path) -> bool:
    """The cached depth map belongs to this image: its SHA-256 sidecar matches (survives copying
    and unzipping on another PC, where file times change), else the older mtime rule."""
    cache = img_path.with_suffix(".depth.npy")
    if not cache.exists():
        return False
    side = img_path.with_suffix(".depth.sha256")
    if side.exists():
        return side.read_text(encoding="utf-8").strip() == _sha256(img_path)
    return cache.stat().st_mtime >= img_path.stat().st_mtime


def depth_map(img_path: Path) -> np.ndarray:
    """Normalised depth, 1 = near, 0 = far. Cached next to the image."""
    cache = img_path.with_suffix(".depth.npy")
    if depth_cache_valid(img_path):
        return np.load(cache)
    global _DEPTH
    config.use_model_cache()
    from PIL import Image
    from transformers import pipeline
    if _DEPTH is None:
        _DEPTH = pipeline("depth-estimation", model=DEPTH_MODEL, device="cpu")
    img = Image.open(img_path).convert("RGB")
    d = np.asarray(_DEPTH(img)["depth"].resize(img.size), dtype=np.float32)  # larger = nearer
    d = (d - d.min()) / max(float(d.max() - d.min()), 1e-6)
    np.save(cache, d)
    img_path.with_suffix(".depth.sha256").write_text(_sha256(img_path), encoding="utf-8")
    return d


def render(img_path: Path, out: Path, duration: float, w: int, h: int, move: str = "push-in",
           strength: float = 0.035, fps: int = 30) -> dict:
    import cv2
    t0 = time.time()
    img = cv2.imread(str(img_path), cv2.IMREAD_COLOR)
    d = depth_map(Path(img_path))
    # work at output size with 8% overscan so edges never show
    ow, oh = int(w * 1.08), int(h * 1.08)
    img = cv2.resize(img, (ow, oh), interpolation=cv2.INTER_LANCZOS4)
    d = cv2.GaussianBlur(cv2.resize(d, (ow, oh)), (0, 0), 3)
    ys, xs = np.mgrid[0:oh, 0:ow].astype(np.float32)
    cx, cy = ow / 2, oh / 2
    n = max(int(round(duration * fps)), 1)
    out.parent.mkdir(parents=True, exist_ok=True)
    threads = config.profile().get("ffmpeg_threads")
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
                           "-s", f"{w}x{h}", "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "medium",
                           "-crf", "16", "-pix_fmt", "yuv420p", *(["-threads", str(threads)] if threads else []),
                           str(out)], stdin=subprocess.PIPE)
    x0, y0 = (ow - w) // 2, (oh - h) // 2
    for i in range(n):
        p = i / max(n - 1, 1)
        e = p * p * (3 - 2 * p)                       # smoothstep ease
        if move == "pull-out":
            e = 1 - e
        if move in ("push-in", "pull-out"):
            s = strength * 1.6 * e * (0.35 + d)       # near pixels scale more
            mx = cx + (xs - cx) / (1 + s)
            my = cy + (ys - cy) / (1 + s)
        else:
            dx = {"drift-left": 1, "drift-right": -1}.get(move, 0)
            dy = 1 if move == "rise" else 0
            shift = strength * ow * (e - 0.5) * (0.3 + d)
            mx = xs + dx * shift
            my = ys + dy * shift * oh / ow
            s_zoom = 1 + 0.03 * e
            mx = cx + (mx - cx) / s_zoom
            my = cy + (my - cy) / s_zoom
        frame = cv2.remap(img, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        ff.stdin.write(frame[y0:y0 + h, x0:x0 + w].tobytes())
    ff.stdin.close()
    if ff.wait() != 0:
        raise SystemExit(f"ffmpeg failed for {out}")
    meta = {"source": str(img_path), "depth_model": DEPTH_MODEL, "licence": "Apache-2.0", "move": move,
            "duration": duration, "frames": n, "seconds": round(time.time() - t0, 1)}
    out.with_suffix(".meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("image", type=Path)
    ap.add_argument("-o", "--out", type=Path, required=True)
    ap.add_argument("--duration", type=float, default=6)
    ap.add_argument("--move", default="push-in", choices=["push-in", "pull-out", "drift-left", "drift-right", "rise"])
    ap.add_argument("--size", default="1080x1920")
    ap.add_argument("--strength", type=float, default=0.035)
    a = ap.parse_args()
    w, h = map(int, a.size.split("x"))
    print(json.dumps(render(a.image, a.out, a.duration, w, h, a.move, a.strength)))


if __name__ == "__main__":
    main()
