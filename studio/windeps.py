"""Windows helper dependencies and the Telugu shaping test.

  python -m studio windeps install-fribidi   (Windows) download the pinned FriBiDi DLL into
                                             <venv>/fribidi and register it for this venv only
  python -m studio windeps telugu-test [--out PNG]   render a Telugu sample with Pillow and check
                                             that complex shaping (raqm) is really active

Why: Pillow's Windows wheels include libraqm but load FriBiDi at run time (LoadLibrary of
"fribidi", "fribidi-0" or "libfribidi-0"). Without it Pillow falls back to basic layout and
Telugu conjuncts in thumbnails break, silently. The DLL comes from conda-forge, pinned by
SHA-256 in config/windows_deps.json (both the package and the DLL are verified).

Nothing outside the virtual environment is changed: the DLL and its LGPL licence go to
<venv>/fribidi/, and <venv>/Lib/site-packages/hkstories_dll_path.pth puts that folder on PATH
when this venv's Python starts (Windows DLL search includes PATH). Delete the .venv to undo.
"""
from __future__ import annotations

import hashlib
import io
import json
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

from studio import config

MANIFEST = config.REPO / "config" / "windows_deps.json"
PTH_NAME = "hkstories_dll_path.pth"
# Conjuncts and vowel signs that only render correctly with complex shaping.
TELUGU_SAMPLE = "ప్రారంభం క్షేత్రం ధర్మాన్ని శ్రీ"


def manifest() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def venv_dir() -> Path:
    if sys.prefix == sys.base_prefix:
        raise SystemExit("[windeps] run this with the project's virtual environment (.venv\\Scripts\\python)")
    return Path(sys.prefix)


def pth_line() -> str:
    """The .pth line: executed by site.py at start-up of this venv's interpreter."""
    return ("import os, sys; os.environ['PATH'] = os.path.join(sys.prefix, 'fribidi') + os.pathsep "
            "+ os.environ.get('PATH', '')\n")


def _sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def extract(package: bytes, m: dict) -> tuple[bytes, bytes]:
    """Return (dll bytes, licence bytes) from a verified .conda package."""
    import zstandard  # pip install zstandard (requirements-studio.txt on Windows)
    if _sha256(package) != m["package_sha256"]:
        raise SystemExit("[windeps] FriBiDi package SHA-256 mismatch — refusing to install")
    z = zipfile.ZipFile(io.BytesIO(package))

    def member(archive: str, name: str) -> bytes:
        stream = zstandard.ZstdDecompressor().stream_reader(io.BytesIO(z.read(archive)))
        with tarfile.open(fileobj=stream, mode="r|") as t:
            for ti in t:
                if ti.name == name:
                    return t.extractfile(ti).read()
        raise SystemExit(f"[windeps] {name} not found in {archive}")

    dll = member(m["pkg_member"], m["dll_member"])
    if _sha256(dll) != m["dll_sha256"]:
        raise SystemExit("[windeps] fribidi-0.dll SHA-256 mismatch — refusing to install")
    return dll, member(m["info_member"], m["licence_member"])


def install_fribidi() -> Path:
    if sys.platform != "win32":
        raise SystemExit("[windeps] FriBiDi DLL install is for Windows only (Linux uses the system libfribidi)")
    m = manifest()["fribidi"]
    venv = venv_dir()
    dest = venv / "fribidi"
    dll_path = dest / "fribidi-0.dll"
    if dll_path.exists() and _sha256(dll_path.read_bytes()) == m["dll_sha256"]:
        print(f"[windeps] FriBiDi {m['version']} already installed: {dll_path}")
    else:
        print(f"[windeps] downloading {m['url']}")
        with urllib.request.urlopen(m["url"], timeout=120) as r:
            package = r.read()
        dll, licence = extract(package, m)
        dest.mkdir(parents=True, exist_ok=True)
        dll_path.write_bytes(dll)
        (dest / "COPYING-fribidi.txt").write_bytes(licence)
        (dest / "SOURCE.json").write_text(json.dumps({k: m[k] for k in ("version", "licence", "source", "url",
                                                                         "package_sha256", "dll_sha256")}, indent=2)
                                          + "\n", encoding="utf-8")
        print(f"[windeps] installed {dll_path} (SHA-256 verified)")
    site = venv / "Lib" / "site-packages"
    if not site.is_dir():
        raise SystemExit(f"[windeps] site-packages not found at {site}")
    (site / PTH_NAME).write_text(pth_line(), encoding="utf-8")
    print(f"[windeps] registered for this venv only: {site / PTH_NAME}")
    return dll_path


def telugu_test(out: Path | None = None) -> dict:
    """Render TELUGU_SAMPLE with raqm and with basic layout. Complex shaping is proven only if
    raqm is available AND the two renderings differ (conjuncts/vowel signs reordered/merged).
    Run in a fresh interpreter so the .pth PATH entry is in effect before Pillow loads."""
    from PIL import Image, ImageDraw, ImageFont, features
    font_file = config.REPO / "assets" / "fonts" / "NotoSansTelugu-Regular.ttf"
    res = {"pillow": Image.__version__, "raqm": bool(features.check("raqm")),
           "fribidi": features.version("fribidi") if features.check("raqm") else None, "font": font_file.name}
    if not font_file.exists():
        res.update(ok=False, reason=f"font missing: {font_file}")
        return res
    basic = ImageFont.truetype(str(font_file), 64, layout_engine=ImageFont.Layout.BASIC)
    img = Image.new("RGB", (1280, 300), "white")
    d = ImageDraw.Draw(img)
    d.text((20, 10), "raqm (complex shaping):", fill="gray", font=ImageFont.truetype(
        str(config.REPO / "assets" / "fonts" / "NotoSans-Regular.ttf"), 22))
    if res["raqm"]:
        raqm = ImageFont.truetype(str(font_file), 64, layout_engine=ImageFont.Layout.RAQM)
        d.text((20, 40), TELUGU_SAMPLE, fill="black", font=raqm)
        a = raqm.getmask(TELUGU_SAMPLE)
        b = basic.getmask(TELUGU_SAMPLE)
        res["raqm_width"], res["basic_width"] = a.size[0], b.size[0]
        res["shaping_differs"] = a.size != b.size or bytes(a) != bytes(b)
    d.text((20, 150), "basic (no shaping, broken conjuncts):", fill="gray", font=ImageFont.truetype(
        str(config.REPO / "assets" / "fonts" / "NotoSans-Regular.ttf"), 22))
    d.text((20, 180), TELUGU_SAMPLE, fill="black", font=basic)
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        img.save(out)
        res["image"] = str(out)
    res["ok"] = bool(res["raqm"] and res.get("shaping_differs"))
    if not res["ok"]:
        res["reason"] = ("Pillow has no raqm (FriBiDi not found): run  python -m studio windeps install-fribidi"
                         if not res["raqm"] else "raqm present but output identical to basic layout")
    return res


def main(argv: list[str]) -> None:
    action = argv[0] if argv else ""
    if action == "install-fribidi":
        install_fribidi()
    elif action == "telugu-test":
        out = Path(argv[argv.index("--out") + 1]) if "--out" in argv else None
        r = telugu_test(out)
        print(json.dumps(r, ensure_ascii=False, indent=2))
        print(f"[windeps] Telugu shaping: {'PASS' if r['ok'] else 'FAIL'}"
              + (f" — look at {r['image']}: the top line must show joined conjuncts" if r.get("image") else ""))
        sys.exit(0 if r["ok"] else 1)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])

