"""Narration-first timing (studio/production/narration_sync.py) and the voice-preserving master (loudness.py)."""
import json
import subprocess

import numpy as np
import pytest

from studio.production import loudness
from studio.production import narration_sync as ns

SR = 24000


def _voice(spans, total, sr=SR):
    """Synthetic 'speech': a 200 Hz tone in the given spans, silence elsewhere."""
    x = np.zeros(int(total * sr), np.int16)
    for a, b in spans:
        t = np.arange(int((b - a) * sr)) / sr
        x[int(a * sr):int(a * sr) + t.size] = (8000 * np.sin(2 * np.pi * 200 * t)).astype(np.int16)
    return x


def test_phrases_split_at_telugu_punctuation():
    ph = ns.phrases("ఇప్పుడు ఆ చిట్కా. కారం ఎక్కువైతే నీళ్ళు తాగకండి — క్యాప్సైసిన్ నీటిలో కలవదు, అందుకే.")
    assert ph == ["ఇప్పుడు ఆ చిట్కా.", "కారం ఎక్కువైతే నీళ్ళు తాగకండి —", "క్యాప్సైసిన్ నీటిలో కలవదు,", "అందుకే."]


def test_segments_and_alignment_follow_the_pauses():
    x = _voice([(0.3, 1.0), (1.6, 3.0), (3.5, 4.0)], 4.5)
    segs = ns.speech_segments(x, SR)
    assert len(segs) == 3 and abs(segs[1][0] - 1.6) < 0.05 and abs(segs[1][1] - 3.0) < 0.05
    al = ns.align(["ఒకటి.", "రెండు మూడు నాలుగు.", "ఐదు."], segs)
    assert [round(p["start"], 1) for p in al] == [0.3, 1.6, 3.5]
    # more segments than phrases: the long phrase takes two segments
    al2 = ns.align(["ఒకటి.", "రెండు మూడు నాలుగు ఐదు ఆరు ఏడు."], segs)
    assert al2[0]["end"] == segs[0][1] and al2[1]["start"] == segs[1][0] and al2[1]["end"] == segs[2][1]
    t = ns.word_time(al, 1, "మూడు")
    assert al[1]["start"] < t < al[1]["end"]


def test_insert_pauses_keeps_the_voice_and_shifts_every_later_phrase():
    spans = [(0.2, 0.8), (1.1, 1.7), (2.0, 2.6), (2.9, 3.5)]
    x = _voice(spans, 3.7)
    al = [{"text": str(i), "start": a, "end": b} for i, (a, b) in enumerate(spans)]
    x2, al2, cuts = ns.insert_pauses(x, SR, al, {0: 1.0, 2: 1.2})
    added = sum(a for _, a in cuts)
    assert abs(added - (0.7 + 0.9)) < 1e-6 and x2.size == x.size + round(0.7 * SR) + round(0.9 * SR)
    assert [round(p["start"], 2) for p in al2] == [0.2, 1.8, 2.7, 4.5]          # regression: each phrase shifted once
    segs = [(round(a, 1), round(b, 1)) for a, b in ns.speech_segments(x2, SR)]
    assert segs == [(round(p["start"], 1), round(p["end"], 1)) for p in al2]
    keep, pos, last = [], 0, 0                                                    # voice samples are unchanged
    for t, add in cuts:
        k = int(round(t * SR)); keep.append(x2[pos:pos + k - last]); pos += k - last + int(round(add * SR)); last = k
    keep.append(x2[pos:])
    assert np.array_equal(np.concatenate(keep), x)


def test_clean_mouth_closes_in_pauses_and_subtitles_stay_in_the_phrase():
    al = [{"text": "ఇప్పుడు ఆ చిట్కా.", "start": 0.5, "end": 1.5}, {"text": "కారం ఎక్కువైతే.", "start": 2.5, "end": 3.5}]
    cues = [[0.0, "X"], [0.5, "C"], [1.2, "D"], [1.9, "B"], [2.6, "E"], [3.4, "C"]]
    m = ns.clean_mouth(cues, al)
    at = lambda t: [s for ct, s in m if ct <= t][-1]
    assert at(0.2) == "X" and at(1.3) == "D" and at(1.9) == "X" and at(2.0) == "X" and at(2.7) == "E" and at(3.8) == "X"
    subs = ns.subtitle_cues(al, ["చిట్కా"])
    assert subs[0]["start"] >= 0.4 and subs[0]["end"] <= 2.5 and subs[1]["start"] >= 2.4 and "చిట్కా" in subs[0]["text"]


def test_project_narration_finds_the_full_voiceover_and_refuses_when_missing(tmp_path):
    with pytest.raises(SystemExit):
        ns.project_narration(tmp_path, ["s01"])
    fv = tmp_path / "fullvoice"; fv.mkdir()
    ns.write_wav(fv / "source.wav", _voice([(0.2, 1.8), (2.2, 3.6)], 4.0), SR)
    (fv / "report.json").write_text(json.dumps({"scenes": [{"id": "s01", "start": 0.0, "end": 2.0}, {"id": "s02", "start": 2.0, "end": 4.0}]}))
    n = ns.project_narration(tmp_path, ["s01", "s02"])
    assert n["kind"] == "fullvoice" and n["pieces"]["s02"] == (2.0, 4.0)
    x, sr, bounds = ns.load_lines(n, ["s01", "s02"])
    assert sr == SR and abs(x.size / sr - 4.0) < 0.01 and bounds == [0.0, 2.0]
    ns.write_wav(fv / "source.wav", np.zeros(SR * 4, np.int16), SR)              # silent file = unusable
    with pytest.raises(SystemExit):
        ns.project_narration(tmp_path, ["s01", "s02"])
    (tmp_path / "audio").mkdir()                                                   # accepted takes win
    for i in ("s01", "s02"):
        ns.write_wav(tmp_path / "audio" / f"{i}.wav", _voice([(0.1, 0.9)], 1.0), SR)
    assert ns.project_narration(tmp_path, ["s01", "s02"])["kind"] == "takes"


def test_master_reaches_target_loudness_with_true_peak_margin(tmp_path):
    v, a = tmp_path / "v.mp4", tmp_path / "a.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=white:s=64x64:d=6:r=10", "-c:v", "libx264", str(v)], check=True)
    # quiet tone with a few loud clicks: needs gain, and the clicks must be limited
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=f=300:d=6,volume=0.08", "-f", "lavfi", "-i",
                    "aevalsrc='if(lt(mod(t,1.5),0.01),0.95,0)':d=6", "-filter_complex", "amix=inputs=2:normalize=0", str(a)], check=True)
    out = tmp_path / "o.mp4"
    res = loudness.master(v, a, out)
    assert abs(res["lufs"] + 14) <= 0.5 and res["true_peak"] <= -1.0
