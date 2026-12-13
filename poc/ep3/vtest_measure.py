#!/usr/bin/env python3
"""Score the Ep3 AI-video PoC results returned from Kaggle (runs here on CPU, no downloads).

  python3 poc/ep3/vtest_measure.py <ep3_vtest_results.zip>
  -> <data>/projects/ep3-savitri/vtest/results/  (contact sheets, scores.json, REPORT.md)

Automatic numbers (aids, not the verdict; the user's visual review decides):
  face_sim_*   cosine similarity of the largest detected face (OpenCV Haar cascade, bundled) to the APPROVED
               Ep3 reference face crops, using the already-cached OpenCLIP ViT-H image encoder (IP-Adapter, MIT).
               Reported at start / middle / end; a drop of > 15 % from the start frame is flagged.
  motion       mean absolute frame-to-frame change (0-255); < 1.0 means the clip is nearly a still picture.
Action accuracy, costume, natural movement and emotion are judged by eye from the contact sheet (checklist from
vtest_clips.json). Generation time, peak VRAM and cost come from the notebook's results.json.
"""
from __future__ import annotations

import json, os, subprocess, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("HKSTORIES_DATA", str(ROOT / "data")); os.environ.setdefault("HF_HUB_OFFLINE", "1")
WT = Path(os.environ.get("CINEMATIC_WT", ROOT.parent / "cinematic-wt"))
for p in (ROOT, WT):
    sys.path.insert(0, str(p))
import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
from studio import config  # noqa: E402
config.use_model_cache()
from studio.production import posed  # noqa: E402

PD = config.project_dir("ep3-savitri")
CFG = json.loads((Path(__file__).with_name("vtest_clips.json")).read_text())
FACE = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")


def largest_face(im: Image.Image) -> Image.Image | None:
    g = cv2.cvtColor(np.asarray(im.convert("RGB")), cv2.COLOR_RGB2GRAY)
    f = FACE.detectMultiScale(g, 1.1, 4, minSize=(24, 24))
    if len(f) == 0:
        return None
    x, y, w, h = max(f, key=lambda r: r[2] * r[3]); m = int(0.25 * w)
    return im.crop((max(0, x - m), max(0, y - m), x + w + m, y + h + m))


def embed(imgs: list[Image.Image]) -> np.ndarray:
    e = posed.encode_refs([imgs])[0].float().reshape(len(imgs), -1).numpy()
    return e / np.linalg.norm(e, axis=1, keepdims=True)


def motion(mp4: Path) -> float:
    cap = cv2.VideoCapture(str(mp4)); prev, d = None, []
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        g = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY).astype(np.float32)
        if prev is not None:
            d.append(float(np.abs(g - prev).mean()))
        prev = g
    return round(float(np.mean(d)), 2) if d else 0.0


def main() -> None:
    out = PD / "vtest/results"; out.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(sys.argv[1]) as z:
        z.extractall(out)
    runs = json.loads((out / "results.json").read_text())
    ref_faces = {w: Image.open(PD / "scenes" / f"ref_{w}_face.png").convert("RGB") for w in ("yama", "savf", "sat")}
    ref_emb = dict(zip(ref_faces, embed(list(ref_faces.values()))))
    clips = {c["id"]: c for c in CFG["clips"]}
    rows = []
    for r in runs:
        row = dict(r)
        if r.get("status") == "done":
            base = f"{r['clip']}_a{r['attempt']}"
            frames = {t: Image.open(out / f"{base}_{t}.png") for t in ("start", "middle", "end")}
            faces = {t: largest_face(im) for t, im in frames.items()}
            found = {t: f for t, f in faces.items() if f is not None}
            if found:
                e = dict(zip(found, embed(list(found.values()))))
                for who in clips[r["clip"]]["refs"]:
                    row[f"face_sim_{who}"] = {t: round(float(e[t] @ ref_emb[who]), 3) if t in e else None
                                              for t in ("start", "middle", "end")}
                main_sim = row[f"face_sim_{clips[r['clip']]['refs'][0]}"]   # main character of the clip
                s, last = main_sim.get("start"), main_sim.get("end")
                row["face_drift_flag"] = bool(s and last and last < 0.85 * s)
            row["faces_detected"] = {t: faces[t] is not None for t in faces}
            row["motion"] = motion(out / r["file"])
            row["nearly_static"] = row["motion"] < 1.0
            sheet = out / f"{base}_sheet.jpg"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out / f"{base}_start.png"), "-i", str(out / f"{base}_middle.png"),
                            "-i", str(out / f"{base}_end.png"), "-filter_complex", "hstack=3", str(sheet)], check=True)
            row["sheet"] = sheet.name
        row["checklist (judge by eye)"] = clips[r["clip"]]["checks"]
        rows.append(row)
    (out / "scores.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False))
    md = ["# Ep3 AI-video PoC results", "", "| clip | attempt | status | time (s) | peak VRAM (GB) | motion | face sim start/mid/end | drift? | cost |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        sims = "; ".join(f"{k[9:]}: {v['start']}/{v['middle']}/{v['end']}" for k, v in r.items() if k.startswith("face_sim_"))
        md.append(f"| {r['clip']} | {r['attempt']} | {r.get('status')} | {r.get('seconds')} | {r.get('peak_vram_gb')} | "
                  f"{r.get('motion', '-')} | {sims or '-'} | {r.get('face_drift_flag', '-')} | $0 |")
    (out / "REPORT.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
