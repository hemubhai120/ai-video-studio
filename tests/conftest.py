"""Isolate every test from the machine it runs on.

Without this, tests read the hardware profile from studio.local.json / HKSTORIES_PROFILE
(the laptop profile needs 2.5 GB free RAM before a pipeline step starts) and use the real
data root, so results depended on how much RAM happened to be free. Tests that need a
profile or data root set one explicitly (fixtures `laptop`, `data_root`, monkeypatch)."""
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
for p in (str(REPO), str(REPO / "scripts")):
    if p not in sys.path:
        sys.path.insert(0, p)


@pytest.fixture(autouse=True)
def _isolated_machine(tmp_path_factory, monkeypatch):
    from lib import studio as lib
    monkeypatch.setenv("HKSTORIES_PROFILE", "none")
    monkeypatch.setenv("HKSTORIES_DATA", str(tmp_path_factory.mktemp("data_root")))
    monkeypatch.setattr(lib, "_PROFILE_CACHE", None)
    yield
    monkeypatch.setattr(lib, "_PROFILE_CACHE", None)
