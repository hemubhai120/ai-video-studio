"""Cinematic audio (Phase 1 + 2): cue sheet, sound library, sound design, audio QC.

Synthetic fixtures only: a noise-burst "voice" (no speech synthesis, no real recording)
and short locally generated placeholder sounds in a temporary assets root."""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

REPO = Path(__file__).resolve().parents[1]
SR = 48000
SENTENCES = [(0.6, 3.4), (4.2, 7.0), (7.8, 10.6)]      # speech spans of the fake narration


def fake_voice(path: Path, seconds: float = 12.0, sr: int = SR) -> Path:
    """Syllable-like band-limited noise bursts inside SENTENCES, silence elsewhere."""
    rng = np.random.default_rng(5)
    n = int(seconds * sr)
    t = np.arange(n) / sr
    x = np.zeros(n)
    for a, b in SENTENCES:
        k = a
        while k < b - 0.15:
            d = rng.uniform(0.14, 0.26)
            i0, i1 = int(k * sr), int(min(k + d, b) * sr)
            m = i1 - i0
            burst = np.sin(2 * np.pi * rng.uniform(140, 220) * t[:m]) * 0.5 + rng.standard_normal(m) * 0.15
            x[i0:i1] += burst * np.sin(np.pi * np.arange(m) / m) ** 0.5 * 0.4
            k += d + 0.03
    x += rng.standard_normal(n) * 1e-4                        # room noise floor
    sf.write(path, x.astype(np.float32), sr, subtype="PCM_16")
    return path


@pytest.fixture()
def lib(tmp_path, monkeypatch):
    root = tmp_path / "assets"
    monkeypatch.setenv("HKSTORIES_ASSETS", str(root))
    from studio import assets
    assets.make_placeholders(music_s=8.0, ambience_s=6.0, only=[
        "ph_violin_peaceful", "ph_flute_peaceful", "ph_veena_mystical", "ph_amb_lake", "ph_amb_forest",
        "ph_sfx_body_fall", "ph_sfx_water_splash", "ph_tr_whoosh"])
    return root


def cue_sheet(tmp_path: Path, voice: Path, **over) -> Path:
    cs = {"version": 1, "title": "test", "narration": {"file": str(voice), "duration_s": 12.0},
          "defaults": {"music": {"style": "flute", "mood": "peaceful"}},
          "cues": [
              {"id": "C1", "t0": 0.6, "t1": 3.4, "text": "నకులుడు సరస్సు దగ్గరకు వెళ్ళాడు.", "highlight": ["సరస్సు"],
               "visual": "Nakula at the lake", "ambience": [{"asset": "ph_amb_forest"}],
               "sfx": [{"asset": "ph_sfx_water_splash", "word": "వెళ్ళాడు", "action": "hand in the water"}]},
              {"id": "C2", "t0": 4.2, "t1": 7.0, "text": "నీళ్లు తాగగానే కూలిపోయాడు.",
               "music": {"style": "veena", "mood": "mystical", "crossfade_s": 2.0}, "ambience": [{"asset": "ph_amb_lake"}],
               "sfx": [{"asset": "ph_sfx_body_fall", "word": "కూలిపోయాడు", "action": "Nakula collapses", "db": 0}]},
              {"id": "C3", "t0": 7.8, "t1": 10.6, "text": "ధర్మరాజు అక్కడికి చేరుకున్నాడు.",
               "music": {"style": "violin", "mood": "peaceful"},
               "sfx": [{"asset": "ph_tr_whoosh", "at_s": 9.0, "action": "cut to the wide shot", "policy": "exact", "db": 0}]}]}
    for k, v in over.items():
        cs[k] = v
    p = tmp_path / "cuesheet.json"
    p.write_text(json.dumps(cs, ensure_ascii=False), encoding="utf-8")
    return p


# ------------------------------------------------------------------ cue sheet
def test_word_times_cover_span_and_follow_letter_weight():
    from studio.production import cuesheet as cues
    c = {"id": "x", "t0": 10.0, "t1": 14.0, "text": "ఒక అందమైన సరస్సు కనిపించింది."}
    w = cues.word_times(c)
    assert [x["word"] for x in w] == ["ఒక", "అందమైన", "సరస్సు", "కనిపించింది"]
    assert w[0]["t0"] == 10.0 and abs(w[-1]["t1"] - 14.0) < 1e-3
    assert all(a["t1"] <= b["t0"] + 1e-6 for a, b in zip(w, w[1:]))
    durs = [x["t1"] - x["t0"] for x in w]
    assert durs[0] < durs[1] and durs[0] < durs[3]           # short word gets less time
    assert cues.find_word(c, "సరస్సు")["word"] == "సరస్సు"
    assert cues.find_word(c, "కనిపించి")["word"] == "కనిపించింది"   # prefix match
    assert cues.letter_weight("క్ష") < cues.letter_weight("కష")      # conjunct shorter than two letters


def test_cuesheet_schema_and_timeline_checks(tmp_path, lib):
    from studio.production import cuesheet as cues
    voice = fake_voice(tmp_path / "v.wav")
    cs = json.loads(cue_sheet(tmp_path, voice).read_text(encoding="utf-8"))
    assert [i for i in cues.validate(cs) if i["level"] == "fail"] == []
    bad = json.loads(json.dumps(cs))
    bad["cues"][1]["t0"] = 3.0                                # overlaps C1
    bad["cues"][2]["sfx"][0].pop("action")                    # every SFX must name its action
    issues = cues.validate(bad)
    assert any("action" in i["message"] for i in issues)
    bad["cues"][2]["sfx"][0]["action"] = "x"
    issues = cues.validate(bad)
    assert any("overlaps previous" in i["message"] for i in issues)
    wrong = json.loads(json.dumps(cs))
    wrong["cues"][0]["sfx"][0]["word"] = "అర్జునుడు"
    assert any("not in the text" in i["message"] for i in cues.validate(wrong))
    wrong = json.loads(json.dumps(cs))
    wrong["cues"][0]["sfx"][0]["asset"] = "no_such_sound"
    assert any("not in the library" in i["message"] for i in cues.validate(wrong))
    # music inheritance and markdown
    m = cues.music_for(cs)
    assert [x["style"] for x in m] == ["flute", "veena", "violin"]
    md = cues.to_markdown(cs)
    assert "C2" in md and "Nakula collapses" in md


# ------------------------------------------------------------------ library
def test_library_records_and_refusals(tmp_path, lib):
    from studio import assets
    r = assets.check()
    assert r["ok"] and r["assets"] == 8
    rec = json.loads((lib / "music" / "ph_veena_mystical.wav.source.json").read_text(encoding="utf-8"))
    assert rec["licence"] == "generated-local" and rec["placeholder"] and len(rec["sha256"]) == 64
    assert rec["style"] == "veena" and "mystical" in rec["moods"]
    src = tmp_path / "track.wav"
    sf.write(src, np.zeros((SR, 2), np.float32), SR)
    with pytest.raises(ValueError, match="refused"):
        assets.import_file(src, "music", "cc-by-sa-4.0", source_url="https://x", creator="c", style="flute",
                           checked_licence=True)
    with pytest.raises(ValueError, match="i-checked-licence"):
        assets.import_file(src, "music", "cc0", source_url="https://x", creator="c", style="flute")
    with pytest.raises(ValueError, match="source_url"):
        assets.import_file(src, "music", "cc0", creator="c", style="flute", checked_licence=True)
    with pytest.raises(ValueError, match="attribution"):
        assets.import_file(src, "music", "cc-by-4.0", source_url="https://x", creator="c", style="flute",
                           checked_licence=True)
    with pytest.raises(ValueError, match="per track|attribution"):
        assets.import_file(src, "music", "youtube-audio-library", source_url="https://studio.youtube.com", creator="c",
                           style="violin", checked_licence=True)
    rec = assets.import_file(src, "music", "youtube-audio-library", source_url="https://studio.youtube.com",
                             creator="Some Artist", style="violin", moods=["peaceful"], attribution_required=True,
                             attribution_text="Track by Some Artist", downloaded="2026-12-01", checked_licence=True,
                             asset_id="yt_violin")
    assert rec["downloaded"] == "2026-12-01" and (lib / "music" / "yt_violin.wav.source.json").exists()
    assert assets.credits(["yt_violin"]) == ["Track by Some Artist"]
    # real recordings are preferred over placeholders
    assert assets.search("music", "violin", "peaceful")[0]["id"] == "yt_violin"
    # tampered file and orphan file are caught
    (lib / "music" / "yt_violin.wav").write_bytes(b"RIFF....")
    orphan = lib / "sfx" / "actions" / "mystery.wav"
    sf.write(orphan, np.zeros(100, np.float32), SR)
    r = assets.check()
    assert not r["ok"]
    msgs = " ".join(i["message"] for i in r["issues"])
    assert "SHA-256" in msgs and "without a .source.json" in msgs


def test_placeholder_music_styles_and_loops():
    from studio.production import synth
    for style, mood in (("violin", "peaceful"), ("flute", "peaceful"), ("veena", "mystical")):
        x = synth.music(style, mood, 6.0, seed=3)
        assert x.shape == (6 * SR, 2) and 0.5 < np.abs(x).max() <= 0.7001
        # loop seam: the end flows into the start without a jump
        assert np.abs(x[-1] - x[0]).max() < 0.1
    assert {p["style"] for p in synth.PLACEHOLDERS if p["kind"] == "music"} >= {"violin", "flute", "veena", "orchestral"}


# ---------------------------------------------------------------- sound design
@pytest.fixture()
def designed(tmp_path, lib):
    from studio.production import sounddesign as sd
    voice = fake_voice(tmp_path / "voice.wav")
    cs = cue_sheet(tmp_path, voice)
    out = tmp_path / "sound"
    tl = sd.run(cs, out)
    return tl, out, voice


def test_sound_design_voice_untouched_and_outputs(designed):
    tl, out, voice = designed
    from studio.production import sounddesign as sd
    v = sf.read(out / "stems" / "voice.wav", dtype="float32")[0]
    ref = sd.voice_range(voice, None, None)
    assert np.array_equal(v[:, 0], ref[: len(v)]) and np.array_equal(v[:, 0], v[:, 1])
    assert tl["narration"]["sha256"] == sd.sha256(voice)
    for f in ("mix.wav", "master.wav", "timeline.json", "timeline.md", "stems/music.wav", "stems/sfx.wav"):
        assert (out / f).exists(), f
    assert "Sound effects" in (out / "timeline.md").read_text(encoding="utf-8")


def test_music_continuous_with_crossfades_and_ducking(designed):
    tl, out, _ = designed
    from studio.production import sounddesign as sd
    assert [m["style"] for m in tl["music"]] == ["flute", "veena", "violin"]
    # boundary of segment 2 is in the pause between C1 and C2
    assert 3.4 <= tl["music"][1]["t0"] <= 4.2
    music = sf.read(out / "stems" / "music.wav", dtype="float32")[0].mean(axis=1)
    env = sd.envelope(music)
    inner = env[int(1.6 / sd.FRAME):int(9.0 / sd.FRAME)]
    assert inner.min() > env.max() - 40                      # no hole across the crossfades
    # ducking: music lower while the narrator speaks than in the pauses
    speech = env[int(5.0 / sd.FRAME):int(6.5 / sd.FRAME)].mean()
    pause = env[int(11.2 / sd.FRAME):int(11.5 / sd.FRAME)].mean()
    gap = env[int(3.55 / sd.FRAME):int(4.0 / sd.FRAME)].mean()
    assert gap > speech + 3


def test_sfx_snap_to_pause_and_cap_under_speech(designed):
    tl, _, _ = designed
    ev = {s["id"]: s for s in tl["sfx"]}
    splash = ev["C1.sfx1"]
    # anchored on the last word of C1 (~2.7 s): moved forward into the pause after the sentence
    assert 0 < splash["shift_s"] <= 0.8 and "pause" in splash["reason"] and splash["overlap_speech"] == 0
    assert 3.2 <= splash["t_placed"] <= 3.4 and splash["db_applied"] == -6.0   # in a pause: full level
    fall = ev["C2.sfx1"]
    # the next pause is > 0.8 s away: stays on the action, capped and pulled under the voice
    assert fall["shift_s"] == 0 and "no pause" in fall["reason"]
    assert fall["db_applied"] <= -18 and fall["voice_margin_db"] >= 17.5
    whoosh = ev["C3.sfx1"]                                    # exact: stays on the cut, under the voice
    assert whoosh["shift_s"] == 0 and whoosh["overlap_speech"] > 0
    assert whoosh["db_applied"] <= tl["settings"]["sfx_under_speech_db"]
    assert whoosh["voice_margin_db"] >= tl["settings"]["sfx_margin_db"] - 0.5


def test_audio_qc_passes_and_catches_problems(designed, tmp_path):
    tl, out, voice = designed
    from studio.production import audioqc
    r = audioqc.run(out)
    levels = {c["check"]: c["level"] for c in r["checks"] if c["check"] != "licences"}
    assert r["verdict"] in ("PASS", "WARN"), r["checks"]
    assert levels["narration"] == "pass" and levels["clarity"] == "pass" and levels["loudness"] == "pass"
    assert any(c["check"] == "licences" and "placeholder" in c["message"] for c in r["checks"])
    assert (out / "audio_qc.md").exists()
    # a loud effect on top of the speech and a clipped master must fail
    sfx = sf.read(out / "stems" / "sfx.wav", dtype="float32")[0]
    rng = np.random.default_rng(1)
    sfx[int(5 * SR):int(6 * SR)] += rng.standard_normal((SR, 2)).astype(np.float32) * 0.3
    sf.write(out / "stems" / "sfx.wav", sfx, SR, subtype="FLOAT")
    tl["sfx"].append({"id": "bad", "action": "loud", "t_placed": 5.0, "duration_s": 1.0, "overlap_speech": 1.0})
    (out / "timeline.json").write_text(json.dumps(tl), encoding="utf-8")
    m = sf.read(out / "master.wav", dtype="float32")[0]
    m[1000:1100] = 1.0
    sf.write(out / "master.wav", m, SR, subtype="FLOAT")
    r = audioqc.run(out)
    fails = {c["check"] for c in r["checks"] if c["level"] == "fail"}
    assert r["verdict"] == "FAIL" and {"clarity", "sfx-speech", "clipping"} <= fails
    # a changed narration file is detected
    with open(voice, "ab") as f:
        f.write(b"\0\0")
    r = audioqc.run(out)
    assert any(c["check"] == "narration" and c["level"] == "fail" for c in r["checks"])


def test_sha_mismatch_refuses_to_mix(tmp_path, lib):
    from studio.production import sounddesign as sd
    voice = fake_voice(tmp_path / "voice.wav")
    cs = cue_sheet(tmp_path, voice, narration={"file": str(voice), "sha256": "0" * 64})
    with pytest.raises(SystemExit, match="SHA-256"):
        sd.run(cs, tmp_path / "o", do_master=False)


def test_cli_entry_points(tmp_path, lib):
    env = {"HKSTORIES_ASSETS": str(lib), "PATH": "/usr/bin:/bin:/usr/local/bin"}
    import os
    env = {**os.environ, **env}
    r = subprocess.run([sys.executable, "-m", "studio", "assets", "check"], cwd=REPO, env=env, capture_output=True, text=True)
    assert r.returncode == 0 and "PASS" in r.stdout
    r = subprocess.run([sys.executable, "-m", "studio", "assets", "search", "--style", "veena"], cwd=REPO, env=env,
                       capture_output=True, text=True)
    assert "ph_veena_mystical" in r.stdout
    voice = fake_voice(tmp_path / "voice.wav")
    cs = cue_sheet(tmp_path, voice)
    r = subprocess.run([sys.executable, "-m", "studio", "cues", str(cs), "check"], cwd=REPO, env=env,
                       capture_output=True, text=True)
    assert r.returncode == 0 and "PASS" in r.stdout, r.stdout + r.stderr
