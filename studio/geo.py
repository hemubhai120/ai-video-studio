"""Natural Earth map data (public domain) for the animated-map visual style.

  python -m studio geo fetch     download the files listed in config/natural_earth.json
                                 into <data root>/library/geo/natural-earth/ and verify SHA-256
  python -m studio geo verify    re-check the downloaded files against the manifest

Source: the official Natural Earth repository on GitHub (nvkelso/natural-earth-vector),
pinned to one release tag, so every machine gets byte-identical files. Licence: public
domain ("No permission is needed to use Natural Earth"); credit "Made with Natural Earth"
is optional and is shown on screen by the map templates.

India: `ne_10m_admin_0_countries_ind` is Natural Earth's India point-of-view edition
(boundaries as officially depicted by India). Map scenes for Indian audiences must use it
for India and its neighbours; the generic editions show de facto boundaries.
"""
from __future__ import annotations

import hashlib
import json
import sys
import urllib.request
from pathlib import Path

from studio import config

MANIFEST = config.REPO / "config" / "natural_earth.json"


def manifest() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def geo_dir() -> Path:
    return config.sub("library", "geo", "natural-earth")


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify(dest: Path | None = None) -> list[dict]:
    m, dest = manifest(), dest or geo_dir()
    out = []
    for f in m["files"]:
        p = dest / f["name"]
        ok = p.exists() and p.stat().st_size == f["bytes"] and _sha256(p) == f["sha256"]
        out.append({"name": f["name"], "ok": ok, "present": p.exists()})
    return out


def fetch(dest: Path | None = None) -> list[dict]:
    m, dest = manifest(), dest or geo_dir()
    dest.mkdir(parents=True, exist_ok=True)
    results = []
    for f in m["files"]:
        p = dest / f["name"]
        if p.exists() and _sha256(p) == f["sha256"]:
            results.append({"name": f["name"], "status": "present"})
            continue
        url = f"{m['base_url']}/{f['name']}"
        tmp = p.with_suffix(p.suffix + ".part")
        with urllib.request.urlopen(url, timeout=120) as r, open(tmp, "wb") as out:
            while chunk := r.read(1 << 20):
                out.write(chunk)
        got = _sha256(tmp)
        if got != f["sha256"]:
            tmp.unlink(missing_ok=True)
            raise SystemExit(f"[geo] {f['name']}: SHA-256 mismatch (got {got[:12]}…) — not saved")
        tmp.replace(p)
        results.append({"name": f["name"], "status": "downloaded", "bytes": p.stat().st_size})
    (dest / "SOURCE.json").write_text(json.dumps(
        {"source": m["source"], "release": m["release"], "base_url": m["base_url"], "licence": m["licence"],
         "files": [f["name"] for f in m["files"]]}, indent=2) + "\n", encoding="utf-8")
    return results


def main(argv: list[str]) -> None:
    action = argv[0] if argv else "verify"
    if action == "fetch":
        for r in fetch():
            print(f"[geo] {r['name']}: {r['status']}")
        print(f"[geo] files in {geo_dir()}")
    elif action == "verify":
        res = verify()
        for r in res:
            print(f"[geo] {r['name']}: {'OK' if r['ok'] else ('MISSING' if not r['present'] else 'BAD CHECKSUM')}")
        if not all(r["ok"] for r in res):
            sys.exit(1)
    else:
        raise SystemExit(__doc__)
