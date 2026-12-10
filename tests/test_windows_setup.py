"""Windows setup fixes: FriBiDi manifest/extraction, Telugu shaping test, validate stops on
blocking failures, clear error for an uncreatable data root. Runs on Linux too."""
import hashlib
import io
import json
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from studio import config, validate, windeps  # noqa: E402


def test_manifest_is_complete():
    m = windeps.manifest()["fribidi"]
    for k in ("url", "package_sha256", "pkg_member", "info_member", "dll_member", "dll_sha256",
              "licence_member", "licence", "version"):
        assert m.get(k), k
    assert m["url"].startswith("https://conda.anaconda.org/conda-forge/win-64/")
    assert len(m["package_sha256"]) == 64 and len(m["dll_sha256"]) == 64
    assert "LGPL" in m["licence"]


def test_pth_line_only_prepends_venv_folder():
    line = windeps.pth_line()
    assert line.startswith("import os, sys;") and "sys.prefix" in line and "'fribidi'" in line
    assert "\n" not in line.rstrip("\n")


def _fake_conda(dll: bytes, licence: bytes, m: dict) -> bytes:
    zstd = pytest.importorskip("zstandard")

    def tzst(name: str, data: bytes) -> bytes:
        raw = io.BytesIO()
        with tarfile.open(fileobj=raw, mode="w") as t:
            ti = tarfile.TarInfo(name)
            ti.size = len(data)
            t.addfile(ti, io.BytesIO(data))
        return zstd.ZstdCompressor().compress(raw.getvalue())

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(m["pkg_member"], tzst(m["dll_member"], dll))
        z.writestr(m["info_member"], tzst(m["licence_member"], licence))
    return buf.getvalue()


def test_extract_verifies_checksums():
    real = windeps.manifest()["fribidi"]
    dll, lic = b"MZ fake dll", b"LGPL text"
    m = dict(real, dll_sha256=hashlib.sha256(dll).hexdigest())
    pkg = _fake_conda(dll, lic, m)
    m["package_sha256"] = hashlib.sha256(pkg).hexdigest()
    assert windeps.extract(pkg, m) == (dll, lic)
    with pytest.raises(SystemExit, match="package SHA-256 mismatch"):
        windeps.extract(pkg + b"x", m)
    with pytest.raises(SystemExit, match="dll SHA-256 mismatch"):
        windeps.extract(pkg, dict(m, dll_sha256="0" * 64))


def test_install_fribidi_refuses_off_windows(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    with pytest.raises(SystemExit, match="Windows only"):
        windeps.install_fribidi()


def test_telugu_shaping_real_render(tmp_path):
    from PIL import features
    if not features.check("raqm"):
        pytest.skip("no raqm on this machine (the Windows setup installs FriBiDi)")
    r = windeps.telugu_test(tmp_path / "t.png")
    assert r["ok"] and r["shaping_differs"] and (tmp_path / "t.png").exists()
    assert r["raqm_width"] != r["basic_width"]


def test_telugu_test_fails_without_raqm(monkeypatch):
    from PIL import features
    real = features.check
    monkeypatch.setattr(features, "check", lambda f: False if f == "raqm" else real(f))
    r = windeps.telugu_test()
    assert r["ok"] is False and "install-fribidi" in r["reason"]


def test_validate_stops_on_blocking_failure(tmp_path, monkeypatch):
    monkeypatch.setenv("HKSTORIES_DATA", str(tmp_path))
    monkeypatch.setattr(validate, "environment", lambda: {
        "machine": {"cpu": "test"}, "git": {"branch": "b", "commit": "c"}, "checks": [
        {"check": "Node.js >= 22.19 (HyperFrames)", "result": "FAIL", "detail": "v22.13.1"},
        {"check": "FFmpeg", "result": "PASS", "detail": "ok"}]})
    ran = []
    monkeypatch.setattr(validate.runtime, "run_monitored", lambda *a, **k: ran.append(a) or {"status": "ok"})
    monkeypatch.setattr(validate, "_sample_render", lambda *a, **k: ran.append(a) or {"status": "ok"})
    with pytest.raises(SystemExit) as e:
        validate.run()
    assert e.value.code == 1 and ran == []
    rep = json.loads(next((tmp_path / "validation").glob("validation_*.json")).read_text(encoding="utf-8"))
    assert rep["blocked_by"] == ["Node.js >= 22.19 (HyperFrames)"]
    assert rep["unit_tests"]["status"] == "not run" and rep["sample_render"]["status"] == "not run"


def test_data_root_uncreatable_gives_clear_error(tmp_path, monkeypatch):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    monkeypatch.setenv("HKSTORIES_DATA", str(blocker / "sub"))  # parent is a file -> cannot mkdir
    with pytest.raises(SystemExit, match="cannot be created"):
        config.data_root()
