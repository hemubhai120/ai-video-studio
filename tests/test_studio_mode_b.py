"""Unit tests for the Phase 2 Mode B prototype (fast, offline, no models).

  python3 -m pytest -q tests/test_studio_mode_b.py
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

from studio import config  # noqa: E402
from studio.mode_b import checks  # noqa: E402
from studio.production import music, subtitles  # noqa: E402
from studio.publishing import pack  # noqa: E402


def sb(*scenes, target=60):
    return {"slug": "t", "title": "t", "format": "shorts", "target_duration_s": target, "scenes": list(scenes)}


def scene(i, text, claims=(), beat="fact"):
    return {"id": f"s{i:02d}", "beat": beat, "narration": text, "claims": list(claims), "emphasis": [],
            "visual": {"source": "generated", "asset": f"images/s{i:02d}.png"}}


CLAIMS = {"claims": [
    {"id": "C1", "type": "scientific-fact", "status": "verified", "text": "x", "sources": [{"url": "https://a"}]},
    {"id": "C2", "type": "hypothesis", "status": "disputed", "text": "y", "sources": [{"url": "https://b"}]},
    {"id": "C3", "type": "scientific-fact", "status": "unsupported", "text": "z", "sources": [{"url": "https://c"}]},
    {"id": "C4", "type": "scriptural-account", "status": "verified", "text": "w", "sources": [{"url": "https://d"}]},
]}


def levels(issues, level="fail"):
    return [i for i in issues if i["level"] == level]


# --- storage ---------------------------------------------------------------
def test_data_root_env_override(tmp_path, monkeypatch):
    monkeypatch.setenv("HKSTORIES_DATA", str(tmp_path / "hdd"))
    assert config.data_root() == (tmp_path / "hdd").resolve()
    assert config.sub("projects", "x").is_dir()


def test_data_root_is_gitignored():
    out = subprocess.run(["git", "check-ignore", "data/projects/x/video.mp4", "studio.local.json"],
                         cwd=REPO, capture_output=True, text=True)
    assert out.returncode == 0 and len(out.stdout.split()) == 2


# --- claims / mythology labelling -----------------------------------------
def test_claims_pass_and_unknown_id():
    ok = checks.check_claims(sb(scene(1, "నిజం", ["C1"])), CLAIMS)
    assert not levels(ok)
    bad = checks.check_claims(sb(scene(1, "నిజం", ["C9"])), CLAIMS)
    assert any("unknown claim" in i["message"] for i in levels(bad))


def test_unsupported_claim_blocked():
    assert levels(checks.check_claims(sb(scene(1, "ఏదో", ["C3"])), CLAIMS))


def test_hypothesis_needs_hedge():
    assert levels(checks.check_claims(sb(scene(1, "కళ్లు రంగులు చూస్తాయి.", ["C2"])), CLAIMS))
    assert not levels(checks.check_claims(sb(scene(1, "ఒక పరికల్పన ప్రకారం కళ్లు రంగులు గ్రహించవచ్చు.", ["C2"])), CLAIMS))


def test_scripture_needs_attribution():
    assert levels(checks.check_claims(sb(scene(1, "భీముడు బలవంతుడు.", ["C4"])), CLAIMS))
    assert not levels(checks.check_claims(sb(scene(1, "వ్యాస మహాభారతం ప్రకారం భీముడు బలవంతుడు.", ["C4"])), CLAIMS))


# --- script lint -----------------------------------------------------------
def test_lint_banned_and_repeat_and_length():
    s = sb(scene(1, "మీరు నమ్మలేరు! ఇది నిజం."), scene(2, "ఇది నిజం."), target=5)
    iss = checks.lint_script(s)
    msgs = " ".join(i["message"] for i in iss)
    assert "banned" in msgs and "repeated" in msgs
    long = sb(scene(1, " ".join(["పదం"] * 400)), target=60)
    assert levels(checks.lint_script(long))


# --- subtitles ---------------------------------------------------------------
TEXT = "మూడు గుండెలు, నీలం రంగు రక్తం, ఎనిమిది చేతులు… ఇది ఏ గ్రహాంతర జీవి కాదు."


def test_chunks_keep_all_text_and_limit_length():
    cs = subtitles.chunks(TEXT)
    assert " ".join(cs).split() == TEXT.split()
    assert all(len(c) <= subtitles.MAX_CHARS + 8 for c in cs)


def test_scene_cues_inside_scene_and_ordered():
    cues = subtitles.scene_cues(TEXT, ["మూడు గుండెలు"], 10.3, 6.0, None, 17.0)
    assert cues[0]["start"] == pytest.approx(10.3)
    assert all(a["end"] <= b["start"] + 1e-6 for a, b in zip(cues, cues[1:]))
    assert cues[-1]["end"] <= 17.0
    assert subtitles.HIGHLIGHT in cues[0]["burn"] and subtitles.HIGHLIGHT not in cues[0]["text"]


def test_phase1_ass_passes_highlight_tags(tmp_path):
    """The prototype relies on Phase 1 make_subtitles.write_ass passing ASS override
    tags through unchanged (srt mode). Lock that behaviour in."""
    import make_subtitles as ms
    base = tmp_path / "x.te"
    files = subtitles.write_all(subtitles.scene_cues(TEXT, ["నీలం రంగు రక్తం"], 0.3, 5, None, 6), base)
    assert Path(files["srt"]).name == "x.te.srt" and Path(files["burn_srt"]).name == "x.te.burn.srt"
    assert "{\\" not in Path(files["srt"]).read_text(encoding="utf-8")
    ass = tmp_path / "x.ass"
    ms.write_ass(ms.parse_srt(Path(files["burn_srt"])), ass, 1080, 1920, "shorts", ms.TELUGU_FONT_FAMILY)
    assert subtitles.HIGHLIGHT in ass.read_text(encoding="utf-8")


# --- music / publishing ------------------------------------------------------
def test_music_deterministic_and_bounded():
    a, b = music.ambient(4), music.ambient(4)
    assert a.shape == (4 * music.SR, 2) and (a == b).all() and abs(a).max() <= 0.71


def test_seo_score_is_internal_and_scored():
    meta = {"title": "ఆక్టోపస్ 5 రహస్యాలు: మూడు గుండెలు", "primary_keyword": "ఆక్టోపస్",
            "description": "ఆక్టోపస్ " + "x" * 250 + " మూలాలు ?", "tags": ["a", "b", "c", "d", "e"],
            "hashtags": ["#Shorts", "#a", "#b"], "thumbnail_text": "3 గుండెలు!"}
    s = pack.seo_score(meta, "shorts", True, True)
    assert s["score"] == 100 and "not a YouTube score" in s["note"]
    assert pack.seo_score({**meta, "hashtags": []}, "shorts", False, False)["score"] < 100


# --- not-for-publication safeguards -------------------------------------------
def test_preview_watermark_only_in_burn_file(tmp_path):
    cues = subtitles.scene_cues(TEXT, [], 0.3, 5, None, 6)
    files = subtitles.write_all(cues, tmp_path / "p.te", watermark=subtitles.PREVIEW_MARK, total=6.0)
    assert "NOT FOR PUBLICATION" in Path(files["burn_srt"]).read_text(encoding="utf-8")
    assert "NOT FOR PUBLICATION" not in Path(files["srt"]).read_text(encoding="utf-8")


def test_preview_watermark_says_why():
    assert "placeholder voice" in subtitles.preview_mark(True)
    real = subtitles.preview_mark(False)              # real/AI voice, only not confirmed yet
    assert "placeholder" not in real and "not yet confirmed" in real and "NOT FOR PUBLICATION" in real


def test_recording_sheet_has_text_file_and_duration(tmp_path):
    from studio.production import voice
    story = sb(scene(1, TEXT), scene(2, "ఇది మన సముద్రాల్లోనే నివసించే ఆక్టోపస్!"), target=30)
    p = tmp_path / "storyboard.json"
    p.write_text(json.dumps(story, ensure_ascii=False), encoding="utf-8")
    md = voice.sheet(p).read_text(encoding="utf-8")
    assert "raw/s01.wav" in md and "raw/s02.wav" in md and "ఆక్టోపస్" in md and "≈" in md
    sug = voice.suggested_seconds(story)
    assert sum(sug.values()) <= 30 and sug["s01"] > sug["s02"]


def test_short_leading_chunk_is_merged():
    cs = subtitles.chunks("ఎలా? ఇంకా పూర్తిగా తెలియదు. కంటిపాప ఆకారమే సహాయపడొచ్చని ఒక పరికల్పన ఉంది.")
    assert all(len(c) >= 8 for c in cs) and cs[0].startswith("ఎలా?")
    cs = subtitles.chunks("ఇంకా — ఎముకలే లేని దీని శరీరం, తనకంటే చాలా చిన్న సందుల్లోంచి కూడా దూరిపోగలదు.")
    assert all(len(c) >= 8 for c in cs)


def test_scripture_attribution_carries_forward_but_hypothesis_does_not():
    from studio.mode_b.checks import check_claims
    claims = {"claims": [
        {"id": "C1", "type": "scriptural-account", "status": "verified", "text": "x", "sources": [{"url": "u"}]},
        {"id": "C2", "type": "hypothesis", "status": "disputed", "text": "y", "sources": [{"url": "u"}]}]}
    sb = {"scenes": [
        {"id": "s1", "narration": "శాంతి పర్వం ప్రకారం, ఒకటి.", "claims": ["C1"], "visual": {}},
        {"id": "s2", "narration": "ఆ తర్వాత ఇది జరిగింది.", "claims": ["C1"], "visual": {}},
        {"id": "s3", "narration": "ఒక పరికల్పన ప్రకారం ఇది.", "claims": ["C2"], "visual": {}},
        {"id": "s4", "narration": "ఇది నిజం.", "claims": ["C2"], "visual": {}}]}
    fails = [(i["scene"]) for i in check_claims(sb, claims) if i["level"] == "fail"]
    assert fails == ["s4"]
    sb["scenes"][0]["narration"] = "ఒకటి."          # never attributed -> s1 and s2 fail
    fails = [(i["scene"]) for i in check_claims(sb, claims) if i["level"] == "fail"]
    assert fails[:2] == ["s1", "s2"]


def test_depth_cache_survives_copy_with_new_file_times(tmp_path):
    """A project unzipped on another PC: the depth map is older than the image by file time,
    but its SHA-256 sidecar proves it belongs to the image -> no model is loaded."""
    import os
    import numpy as np
    from studio.production import parallax
    img = tmp_path / "s01.png"
    img.write_bytes(b"png-bytes")
    np.save(tmp_path / "s01.depth.npy", np.zeros((2, 2), dtype=np.float32))
    os.utime(tmp_path / "s01.depth.npy", (1000, 1000))            # older than the image
    assert not parallax.depth_cache_valid(img)                     # time rule alone: stale
    (tmp_path / "s01.depth.sha256").write_text(parallax._sha256(img))
    assert parallax.depth_cache_valid(img)
    assert parallax.depth_map(img).shape == (2, 2)                 # loaded from cache, no model
    img.write_bytes(b"another image")                              # a different picture: not valid
    assert not parallax.depth_cache_valid(img)


def test_branding_badge_fields(tmp_path):
    from PIL import Image
    from studio.production import branding
    assert branding.project_fields({}, tmp_path) == {}
    f = branding.project_fields({"branding": {"text": "HKstories", "position": "tl", "width": 0.24}}, tmp_path)
    assert f == {"logo": "branding/logo.png", "logo_pos": "tl", "logo_width": 0.24}
    im = Image.open(tmp_path / f["logo"])
    assert im.mode == "RGBA" and im.width > 2 * im.height and im.getpixel((0, 0))[3] == 0
    with pytest.raises(ValueError):
        branding.project_fields({"branding": {"text": "x", "position": "middle"}}, tmp_path)


def test_animation_cues_follow_the_narration(tmp_path):
    from studio.production import compile as comp
    text = "మిరపకాయలో క్యాప్సైసిన్ అనే రసాయనం ఉంటుంది."
    cues = comp.keyword_cues(text, {"mol": "క్యాప్సైసిన్", "start": "మిరపకాయలో"}, 0.3, 4.0)
    assert cues["start"] == 0.3 and 0.3 < cues["mol"] < 4.3
    import pytest
    with pytest.raises(SystemExit):
        comp.keyword_cues(text, {"x": "పాలు"}, 0.3, 4.0)
    (tmp_path / "maps").mkdir()
    (tmp_path / "maps" / "geo.json").write_text('{"a": 1}', encoding="utf-8")
    (tmp_path / "maps" / "land.svg").write_text("<svg/>", encoding="utf-8")
    s = {"id": "s04", "narration": text, "visual": {"source": "animation", "template": "science-sensor",
         "cues": {"mol": "క్యాప్సైసిన్"}, "vars": {"geo": "@file:maps/geo.json", "land": "maps/land.svg", "mode": "heat"}}}
    a = comp.animation_scene(s, tmp_path, 4.0)
    v = a["visual"]["vars"]
    assert v["geo"] == '{"a": 1}' and v["land"] == str(tmp_path / "maps" / "land.svg") and v["mode"] == "heat"
    assert v["speech"] == 4.0 and "mol" in v["cues"] and a["visual"]["asset"] == "clips/s04.anim.mp4"
    assert "asset" not in s["visual"]          # the storyboard itself is not modified


def test_missing_visual_blocks_compile(tmp_path):
    import json, pytest
    from studio.production import compile as comp
    sb = {"slug": "x", "title": "x", "format": "shorts", "language": "te", "scenes": [
        {"id": "s01", "narration": "నీళ్ళు తాగకండి", "claims": [], "visual": {"source": "missing", "need": "drinking water footage"}}]}
    p = tmp_path / "storyboard.json"
    p.write_text(json.dumps(sb, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(SystemExit, match="alternative required"):
        comp.compile_project(p)


def test_map_projection_and_route():
    from studio.production import maps
    pr = maps.Projection((-82.0, -58.0, 112.0, 78.0), 3600)
    x1, y1 = pr(*maps.PLACES["Goa"])
    assert 0 < x1 < 3600 and 0 < y1 < pr.height
    x0, _ = pr(-82.0, 0)
    assert abs(x0) < 1e-6
