"""Rhubarb lip-sync wrapper (scripts/lipsync.py)."""
import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("lipsync", ROOT / "scripts" / "lipsync.py")
lipsync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lipsync)


def test_parse_offsets_sorts_and_filters():
    data = {"mouthCues": [{"start": 0.5, "end": 0.6, "value": "C"},
                          {"start": 0.0, "end": 0.5, "value": "X"},
                          {"start": 0.6, "end": 0.7, "value": "?"}]}
    assert lipsync.parse(data, 0.3) == [[0.3, "X"], [0.8, "C"]]


def test_find_rhubarb_from_env(tmp_path, monkeypatch):
    exe = tmp_path / "rhubarb"
    exe.write_text("")
    monkeypatch.setenv("HKSTORIES_RHUBARB", str(exe))
    assert lipsync.find_rhubarb() == exe


def test_real_rhubarb_on_a_tone(tmp_path, monkeypatch):
    monkeypatch.delenv("HKSTORIES_RHUBARB", raising=False)
    exe = None
    for p in sorted((ROOT / "data" / "tools").glob("*hubarb*/rhubarb")):
        exe = p
    if not exe:
        pytest.skip("Rhubarb binary not installed")
    wav = tmp_path / "t.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=f=220:d=1.5", str(wav)], check=True)
    cues = lipsync.mouth_cues(wav, offset=0.3, exe=exe)
    assert cues and cues[0][0] >= 0.3 and all(s in lipsync.SHAPES for _, s in cues)
