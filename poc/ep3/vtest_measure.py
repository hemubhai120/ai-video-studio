#!/usr/bin/env python3
"""Score the Ep3 AI-video PoC results returned from Kaggle (runs here on CPU, no downloads).

  python3 poc/ep3/vtest_measure.py <ep3_vtest_results.zip>
  -> <data>/projects/ep3-savitri/vtest/results/  (contact sheets, scores.json, REPORT.md)

Automatic numbers (aids, not the verdict; the user's visual review decides):
  face_sim_*   best-match similarity: the frame is scanned with square windows and each window is compared with the
               APPROVED Ep3 reference face crop (already-cached OpenCLIP ViT-H image encoder, IP-Adapter, MIT);
               the best window's cosine similarity is reported (no face-detector model needed).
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


def windows(im: Image.Image) -> tuple[list[Image.Image], list[tuple]]:
    """Square windows of two sizes over the frame (about 160 crops for 832x480)."""
    crops, boxes = [], []
    for side in (round(im.height * .2), round(im.height * .32)):
        step = max(8, int(side * .6))
        for y in range(0, im.height - side + 1, step):
            for x in range(0, im.width - side + 1, step):
                boxes.append((x, y, x + side, y + side)); crops.append(im.crop(boxes[-1]))
    return crops, boxes


def best_match(im: Image.Image, refs: dict) -> dict:
    crops, boxes = windows(im.convert("RGB"))
    e = np.concatenate([embed(crops[i:i + 32]) for i in range(0, len(crops), 32)])
    out = {}
    for who, r in refs.items():
        s = (e @ r.T).max(axis=1); k = int(np.argmax(s)); out[who] = (round(float(s[k]), 3), boxes[k])
    return out


_ENC = None


def embed(imgs: list[Image.Image]) -> np.ndarray:
    """Normalised CLIP image embeddings (projection space) from the cached IP-Adapter image encoder (no download)."""
    global _ENC
    import torch
    from huggingface_hub import snapshot_download
    from transformers import CLIPImageProcessor, CLIPVisionModelWithProjection
    if _ENC is None:
        root = snapshot_download(posed.MODELS["image-encoder"]["repo"], allow_patterns=["models/image_encoder/*"])
        _ENC = (CLIPVisionModelWithProjection.from_pretrained(Path(root) / "models/image_encoder").eval(), CLIPImageProcessor())
    enc, proc = _ENC
    with torch.no_grad():
        e = enc(proc(images=imgs, return_tensors="pt").pixel_values).image_embeds.float().numpy()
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
    # attempt ledger: every run counts (done, error or out of memory); max 2 per clip, enforced by the notebook
    ledger_f = PD / "vtest/attempts.json"
    ledger = json.loads(ledger_f.read_text()) if ledger_f.exists() else {c["id"]: 0 for c in CFG["clips"]}
    seen = json.loads((PD / "vtest/attempts_seen.json").read_text()) if (PD / "vtest/attempts_seen.json").exists() else []
    for r in runs:
        key = f"{r['clip']}#{r['attempt']}#{r.get('seed')}"
        if key not in seen:
            seen.append(key); ledger[r["clip"]] = ledger.get(r["clip"], 0) + 1
    ledger_f.write_text(json.dumps(ledger, indent=1)); (PD / "vtest/attempts_seen.json").write_text(json.dumps(seen))
    print("attempt ledger:", ledger)
    ref_faces = {w: Image.open(PD / "scenes" / f"ref_{w}_face.png").convert("RGB") for w in ("yama", "savf", "sat")}
    # each reference upright and rotated +-90 deg (a lying character's face is sideways in the frame)
    ref_emb = {w: embed([im, im.rotate(90, expand=True), im.rotate(-90, expand=True)]) for w, im in ref_faces.items()}
    clips = {c["id"]: c for c in CFG["clips"]}
    rows = []
    for r in runs:
        row = dict(r)
        if r.get("status") == "done":
            base = f"{r['clip']}_a{r['attempt']}"
            frames = {t: Image.open(out / f"{base}_{t}.png") for t in ("start", "middle", "end")}
            want = {w: ref_emb[w] for w in clips[r["clip"]]["refs"]}
            m = {t: best_match(im, want) for t, im in frames.items()}
            for who in want:
                row[f"face_sim_{who}"] = {t: m[t][who][0] for t in m}
                row[f"face_box_{who}"] = {t: m[t][who][1] for t in m}
            main_sim = row[f"face_sim_{clips[r['clip']]['refs'][0]}"]   # main character of the clip
            row["face_drift_flag"] = bool(main_sim["end"] < 0.85 * main_sim["start"])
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
