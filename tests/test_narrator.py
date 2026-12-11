"""studio.production.narrator: import keeps the voice unchanged, checks, consistency, approval, subtitles."""
import json

import numpy as np
import pytest

from studio.production import narrator as N

SR = N.SR


def voiced(f0=120.0, sec=2.0, pad=0.6, amp=.4, sr=SR, clip=False):
    t = np.arange(int(sec * sr)) / sr
    x = sum(np.sin(2 * np.pi * f0 * k * t) / k for k in range(1, 6)) * amp / 1.6
    x *= .6 + .4 * np.sin(2 * np.pi * 3 * t) ** 2          # syllable-like envelope
    if clip:
        x = np.clip(x * 4, -1, 1)
    z = np.random.default_rng(0).standard_normal(int(pad * sr)) * 1e-4
    return np.concatenate([z, x, z]).astype(np.float32)


def put(d, name, x):
    N.write_wav(d / name, x)
    return d / name


def test_inspect_flags_clipping(tmp_path):
    ok = N.inspect(put(tmp_path, "a.wav", voiced()))
    assert ok["errors"] == [] and ok["sample_rate"] == SR and 100 < ok["f0_median_hz"] < 140
    bad = N.inspect(put(tmp_path, "b.wav", voiced(clip=True)))
    assert any("clipping" in e for e in bad["errors"])


def test_import_trims_edges_only_and_keeps_samples(tmp_path):
    src, dst = tmp_path / "src", tmp_path / "dst"
    src.mkdir()
    x = voiced()
    put(src, "L01.wav", x)
    put(src, "L02.wav", voiced(f0=125))
    m = N.import_lines(src, dst, ["L01", "L02"])
    assert m["approved"] is False and set(m["lines"]) == {"L01", "L02"}
    y = N.decode(dst / "L01.wav")
    # the speech is untouched: the imported file is an exact slice of the original (16-bit rounding only)
    xx = N.decode(src / "L01.wav")
    n = 1 << 19                                           # locate the slice by cross-correlation
    k = int(np.argmax(np.fft.irfft(np.fft.rfft(xx, n) * np.conj(np.fft.rfft(y, n)), n)[: xx.size]))
    assert 0 < k and y.size < xx.size
    assert np.max(np.abs(xx[k:k + y.size] - y)) < 1e-4       # every sample identical: speech untouched
    assert m["lines"]["L01"]["sha256"] == N.sha256(dst / "L01.wav")


def test_import_refuses_missing_or_invalid(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    put(src, "L01.wav", voiced(clip=True))
    with pytest.raises(SystemExit) as e:
        N.import_lines(src, tmp_path / "dst", ["L01", "L02"])
    assert "L02: missing" in str(e.value) and "L01: clipping" in str(e.value)
    assert not (tmp_path / "dst").exists()


def test_consistency_flags_a_different_pitch(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    for i, f in enumerate([120, 122, 118, 121, 200]):
        put(src, f"L0{i}.wav", voiced(f0=f))
    m = N.import_lines(src, tmp_path / "dst", [f"L0{i}" for i in range(5)])
    assert any(w.startswith("L04: pitch") for w in m["consistency"])
    assert not any(w.startswith("L00") for w in m["consistency"])


def test_approve_needs_listening_profile_and_unchanged_files(tmp_path):
    src, dst = tmp_path / "src", tmp_path / "dst"
    src.mkdir()
    for i in range(3):
        put(src, f"L0{i}.wav", voiced(f0=120 + i))
    N.import_lines(src, dst, ["L00", "L01", "L02"])
    with pytest.raises(SystemExit):
        N.approve(dst, "hk", listened=False)
    with pytest.raises(SystemExit):
        N.approve(dst, "hk", listened=True)            # no profile yet
    N.profile_new("hk", "Narrator", "This is my own voice.")
    m = N.approve(dst, "hk", listened=True)
    assert m["approved"] is True
    prof = json.loads(N.profile_path("hk").read_text())
    assert prof["reference"]["f0_median_hz"] > 100 and len(prof["episodes"]) == 1
    # a later episode recorded with a much higher voice is flagged against the profile
    src2 = tmp_path / "src2"
    src2.mkdir()
    for i in range(3):
        put(src2, f"L0{i}.wav", voiced(f0=190))
    m2 = N.import_lines(src2, tmp_path / "dst2", ["L00", "L01", "L02"], narrator="hk")
    assert m2["profile_check"]["warnings"] and m2["approved"] is False


def test_approve_detects_changed_file(tmp_path):
    src, dst = tmp_path / "src", tmp_path / "dst"
    src.mkdir()
    put(src, "L01.wav", voiced())
    N.import_lines(src, dst, ["L01"])
    N.profile_new("hk2", "N", "own voice")
    put(dst, "L01.wav", voiced(f0=150))
    with pytest.raises(SystemExit):
        N.approve(dst, "hk2", listened=True)


def test_place_lines_and_srt_use_exact_text():
    texts = {"L01": "మొదటి వాక్యం, రెండో భాగం.", "L02": "చివరి వాక్యం!"}
    lines = {"L01": voiced(sec=2.0, pad=.15), "L02": voiced(sec=1.0, pad=.15)}
    P = N.place_lines(lines, texts, lead=.4, gap=.7)
    assert P["L01"]["start"] == .4 and abs(P["L02"]["start"] - (P["L01"]["end"] + .7)) < 1e-6
    s = N.srt(P)
    assert "00:00:00," in s and "చివరి వాక్యం!" in s
    body = " ".join(l for l in s.splitlines() if l and "-->" not in l and not l.isdigit())
    assert body.replace(" ", "") == "".join(texts.values()).replace(" ", "")


def test_silent_file_is_refused_and_noise_is_warned(tmp_path):
    silent = np.random.default_rng(1).standard_normal(SR * 2).astype(np.float32) * 1e-4
    r = N.inspect(put(tmp_path, "s.wav", silent))
    assert any("no speech" in e for e in r["errors"])
    noisy = voiced() + np.random.default_rng(2).standard_normal(voiced().size).astype(np.float32) * .02
    r = N.inspect(put(tmp_path, "n.wav", noisy))
    assert r["errors"] == [] and any("noisy" in w for w in r["warnings"])


def test_long_inner_pause_is_kept_but_warned(tmp_path):
    x = np.concatenate([voiced(sec=1.0, pad=.5), np.zeros(int(2.6 * SR), np.float32), voiced(sec=1.0, pad=.5)])
    r = N.inspect(put(tmp_path, "p.wav", x))
    assert any("long pause" in w for w in r["warnings"])
    src = tmp_path / "src"
    src.mkdir()
    put(src, "L01.wav", x)
    m = N.import_lines(src, tmp_path / "dst", ["L01"])
    # the pause stays: duration = speech span + padding, nothing removed inside
    assert m["lines"]["L01"]["duration_s"] > 1.0 + 2.6 + 1.0


def test_timing_and_subtitles_follow_the_recording():
    texts = {"L01": "ఒకటి రెండు, మూడు నాలుగు.", "L02": "ఐదు ఆరు."}
    slow = {"L01": voiced(sec=4.0, pad=.15), "L02": voiced(sec=1.0, pad=.15)}
    fast = {"L01": voiced(sec=2.0, pad=.15), "L02": voiced(sec=1.0, pad=.15)}
    A, B = N.place_lines(slow, texts), N.place_lines(fast, texts)
    assert A["L02"]["start"] - B["L02"]["start"] > 1.9          # a longer L01 pushes L02 later
    assert N.word_time(A, "L01", "నాలుగు") > N.word_time(B, "L01", "నాలుగు")
    assert N.srt(A) != N.srt(B)
