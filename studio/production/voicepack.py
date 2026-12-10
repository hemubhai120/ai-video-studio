#!/usr/bin/env python3
"""Voice package: hand the finished narration of a job to another computer for production.

On the laptop (little RAM) you upload/check/submit the voiceover and verify the lines in the
browser studio, then press "Download voice package". The package is a small zip with exactly
the files the narration rules depend on:

  audio/<scene>.wav     the cleaned takes (byte-identical, so your verification and the
                        confirmation digest stay valid)
  audio/takes.json      provenance: kind, source own/ai, tool, verified, declaration
  raw/<scene>.<ext>     the raw takes / cut pieces
  fullvoice/report.json + fullvoice/source.<ext>   the full voiceover and its cut times (if used)
  manifest.json         SHA-256 of every file + a fingerprint of the storyboard lines

On the production computer `import` checks every SHA-256, that the storyboard lines are the
same (scene ids and narration text), accepts only these file names (no other paths), and
replaces the narration of the ACTIVE JOB (a job copy — never a source project). Nothing is
verified or confirmed by the import: the provenance rules are evaluated again as usual, so a
package with unverified/test audio still produces only a watermarked preview.

  python -m studio voice <storyboard.json> export-voice <out.zip>
  python -m studio voice <storyboard.json> import-voice <package.zip>
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import tempfile
import time
import zipfile
from pathlib import Path

from studio.production import provenance

VERSION = 1
MAX_FILE = 200 * 1024 * 1024
MAX_TOTAL = 400 * 1024 * 1024


def lines_fingerprint(sb: dict) -> str:
    h = hashlib.sha256()
    for s in sb["scenes"]:
        h.update(f"{s['id']}\x00{s['narration'].strip()}\x01".encode("utf-8"))
    return h.hexdigest()


def _allowed(name: str, ids: set[str]) -> bool:
    m = re.fullmatch(r"audio/([A-Za-z0-9_-]+)\.wav", name)
    if m:
        return m.group(1) in ids
    if name in ("audio/takes.json", "audio/voice.meta.json", "fullvoice/report.json"):
        return True
    m = re.fullmatch(r"raw/([A-Za-z0-9_-]+)\.([a-z0-9]{2,5})", name)
    if m:
        return m.group(1) in ids
    return re.fullmatch(r"fullvoice/source\.[a-z0-9]{2,5}", name) is not None


def export(sb_path: Path, out: Path) -> dict:
    sb = json.loads(sb_path.read_text(encoding="utf-8"))
    pdir = sb_path.parent
    ids = [s["id"] for s in sb["scenes"]]
    files = [pdir / "audio" / f"{sid}.wav" for sid in ids if (pdir / "audio" / f"{sid}.wav").exists()]
    if not files:
        raise SystemExit("[voicepack] no narration in this job yet")
    for extra in ("audio/takes.json", "audio/voice.meta.json", "fullvoice/report.json"):
        if (pdir / extra).exists():
            files.append(pdir / extra)
    files += [f for f in sorted((pdir / "raw").glob("*")) if f.is_file() and f.stem in ids
              and _allowed(f"raw/{f.name}", set(ids))]
    files += [f for f in sorted((pdir / "fullvoice").glob("source.*")) if f.is_file()]
    ev = provenance.evaluate(pdir, ids)
    manifest = {"version": VERSION, "created": time.strftime("%Y-%m-%dT%H:%M:%S"), "slug": sb.get("slug"),
                "lines_sha256": lines_fingerprint(sb), "scenes": ids,
                "voice": {"publishable": ev["publishable"], "counts": ev["counts"], "source": ev["source"],
                          "tools": ev["tools"], "digest": ev["digest"]},
                "files": {str(f.relative_to(pdir)).replace("\\", "/"): provenance.sha256(f) for f in files}}
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".zip.part")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        for f in files:
            zf.write(f, str(f.relative_to(pdir)).replace("\\", "/"))
    tmp.replace(out)
    return manifest


def import_(sb_path: Path, package: Path) -> dict:
    from studio import config
    jobs_root = (config.data_root() / "jobs" / "active").resolve()
    if jobs_root not in sb_path.resolve().parents:
        raise SystemExit("[voicepack] import only into the active job (a copy), never into a source project: "
                         f"{sb_path}")
    sb = json.loads(sb_path.read_text(encoding="utf-8"))
    pdir = sb_path.parent
    ids = [s["id"] for s in sb["scenes"]]
    try:
        zf = zipfile.ZipFile(package)
    except zipfile.BadZipFile:
        raise SystemExit("[voicepack] not a zip file")
    with zf:
        try:
            manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        except (KeyError, ValueError):
            raise SystemExit("[voicepack] no valid manifest.json — not a voice package")
        if manifest.get("version") != VERSION:
            raise SystemExit(f"[voicepack] unsupported package version {manifest.get('version')}")
        if manifest.get("lines_sha256") != lines_fingerprint(sb) or manifest.get("scenes") != ids:
            raise SystemExit("[voicepack] the package was made for different storyboard lines than this job "
                             f"({manifest.get('slug')}) — nothing imported")
        files = manifest.get("files") or {}
        names = {i.filename for i in zf.infolist() if not i.is_dir()} - {"manifest.json"}
        if names != set(files):
            raise SystemExit("[voicepack] the zip does not match its manifest — nothing imported")
        bad = [n for n in names if not _allowed(n, set(ids))]
        if bad:
            raise SystemExit(f"[voicepack] unexpected files in the package: {', '.join(sorted(bad)[:5])}")
        total = 0
        for i in zf.infolist():
            total += i.file_size
            if i.file_size > MAX_FILE or total > MAX_TOTAL:
                raise SystemExit("[voicepack] package too large")
        missing = [sid for sid in ids if f"audio/{sid}.wav" not in files]
        if missing:
            raise SystemExit(f"[voicepack] narration missing for: {', '.join(missing)}")
        stage = Path(tempfile.mkdtemp(prefix="studio_voicepack_"))
        try:
            for n in names:
                dst = stage / n
                dst.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(n) as src, open(dst, "wb") as fh:
                    shutil.copyfileobj(src, fh)
                if provenance.sha256(dst) != files[n]:
                    raise SystemExit(f"[voicepack] {n}: SHA-256 does not match the manifest — nothing imported")
            # replace this job's narration (job copy only)
            for d in ("audio", "raw", "fullvoice"):
                if (pdir / d).exists():
                    shutil.rmtree(pdir / d)
            for n in names:
                (pdir / n).parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(stage / n), pdir / n)
        finally:
            shutil.rmtree(stage, ignore_errors=True)
    ev = provenance.evaluate(pdir, ids)
    from studio.production import voice
    voice.update_meta(sb_path)
    return {"imported": len(names), "publishable": ev["publishable"], "reasons": ev["reasons"],
            "counts": ev["counts"], "source": ev["source"], "tools": ev["tools"],
            "same_as_exported": ev["digest"] == (manifest.get("voice") or {}).get("digest")}
