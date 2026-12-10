"""One full voiceover -> scene takes (studio.production.fullvoice) and its UI/CLI flow.
Whisper cannot read synthetic test audio, so the transcript is simulated: words with times
that match tone bursts in a generated file. Temporary data root (conftest)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tests"))

pytest.importorskip("fastapi")
from test_ui import H, client, fake_render, job, source  # noqa: E402,F401  (fixtures)

from studio import jobs  # noqa: E402
from studio.production import fullvoice, provenance, voice  # noqa: E402
from studio.ui import server  # noqa: E402

SB = {"scenes": [{"id": "a", "narration": "మూడు గుండెలు ఉన్నాయి."},
                 {"id": "b", "narration": "నీలం రంగు రక్తం."},
                 {"id": "c", "narration": "కామెంట్ చేయండి, HKstories."}]}


def fake_words(sb, start=0.5, pause=0.8, skip=(), garble=False):
    """Simulated Whisper words: each scene spoken in order with a pause between scenes."""
    words, t, spans = [], start, []
    for i, s in enumerate(sb["scenes"]):
        t0 = t
        for k, w in enumerate(s["narration"].split()):
            d = 0.07 * len(w)
            if s["id"] not in skip:
                words.append({"w": w[:-1] if garble and k % 2 else w, "start": round(t, 3), "end": round(t + d, 3)})
            t += d + 0.04
        spans.append((t0, t))
        t += pause
    return words, spans, t


def voiceover(path: Path, spans, total) -> Path:
    """A tone wherever a scene is 'spoken', silence elsewhere."""
    expr = "+".join(f"between(t,{a:.3f},{b:.3f})" for a, b in spans)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    f"aevalsrc='0.3*sin(2*PI*300*t)*({expr})':s=48000:d={total:.3f}", str(path)], check=True)
    return path


def test_full_script_one_paragraph_per_scene():
    info = fullvoice.script_info(SB)
    assert info["text"].split("\n\n")[1].strip() == "నీలం రంగు రక్తం."
    assert info["scenes"] == 3 and info["characters"] == len(info["text"].strip())


def test_align_reports_coverage_and_missing_scene():
    words, _, _ = fake_words(SB, skip=("b",))
    al = fullvoice.align(SB, words)
    st = {s["id"]: s for s in al["scenes"]}
    assert st["a"]["status"] == "ok" and st["a"]["coverage"] == 1.0
    assert st["b"]["status"] == "missing" and st["b"]["missing_words"] == ["నీలం", "రంగు", "రక్తం."]
    assert st["c"]["status"] == "ok"          # Latin words are matched too (case-insensitive)


def test_align_tolerates_recognition_errors():
    words, _, _ = fake_words(SB, garble=True)
    al = fullvoice.align(SB, words)
    assert all(s["status"] == "ok" for s in al["scenes"]), al["scenes"]


def test_cuts_fall_into_the_pauses_between_scenes(tmp_path):
    words, spans, total = fake_words(SB)
    f = voiceover(tmp_path / "vo.wav", spans, total)
    pieces = fullvoice.cut_points(fullvoice.align(SB, words), fullvoice.duration(f), fullvoice.silences(f))
    for i in (1, 2):
        assert spans[i - 1][1] < pieces[i]["start"] < spans[i][0], (pieces, spans)
        assert pieces[i]["at_pause"]
    assert pieces[0]["start"] == 0 and abs(pieces[-1]["end"] - total) < 0.05


def test_cut_still_in_pause_when_a_scene_is_not_recognised(tmp_path):
    words, spans, total = fake_words(SB, skip=("b",))
    f = voiceover(tmp_path / "vo.wav", spans, total)
    pieces = fullvoice.cut_points(fullvoice.align(SB, words), fullvoice.duration(f), fullvoice.silences(f))
    assert spans[0][1] < pieces[1]["start"] < spans[1][0] + 0.2
    assert spans[1][1] - 0.2 < pieces[2]["start"] < spans[2][0]


def test_pause_cuts_without_transcript(tmp_path):
    sb = {"scenes": SB["scenes"] + [{"id": "d", "narration": "ఎనిమిది చేతులు. ప్రతి చేతికి మెదడు."}]}
    _, spans, total = fake_words(sb)
    f = voiceover(tmp_path / "vo.wav", spans, total)
    pieces = fullvoice.pause_cuts(sb, fullvoice.duration(f), fullvoice.silences(f))
    for i in range(1, len(spans)):
        assert spans[i - 1][1] < pieces[i]["start"] < spans[i][0], (pieces, spans)


# ------------------------------------------------------------------ UI flow
@pytest.fixture
def sync_spawn(monkeypatch):
    """Run the voiceover check in-process with a simulated transcript instead of a Whisper subprocess."""
    state = {"words": None}

    class Done:
        def poll(self):
            return 0

    def spawn(cmd, **kw):
        assert cmd[2:4] == ["studio.production.fullvoice", "analyse"]
        method = "pauses" if "--pauses-only" in cmd else "words"
        try:
            fullvoice.analyse(Path(cmd[4]), words=None if method == "pauses" else state["words"], method=method)
        except SystemExit:
            pass                                   # the real process exits with an error; the report says why
        return Done()
    monkeypatch.setattr(server, "_spawn", spawn)
    return state


def upload_full(client, tmp_path, state, sb, skip=(), voice_source="ai", tool="ElevenLabs", test="0"):
    words, spans, total = fake_words(sb, skip=skip)
    state["words"] = words
    f = voiceover(tmp_path / "full.wav", spans, total)
    return client.post("/api/full", files={"file": ("my voiceover.wav", f.read_bytes(), "audio/wav")},
                       data={"voice_source": voice_source, "tool": tool, "test": test}, headers=H)


def test_ui_full_voiceover_ai_flow(client, job, tmp_path, sync_spawn):
    sbp = job.entry()
    sb = json.loads(sbp.read_text(encoding="utf-8"))
    sc = client.get("/api/script").json()
    assert sc["text"] == fullvoice.full_script(sb) and len(sc["lines"]) == 2
    assert client.get("/script.txt").text == sc["text"]
    # an AI voice needs the tool's name
    assert upload_full(client, tmp_path, sync_spawn, sb, tool="").status_code == 400
    r = upload_full(client, tmp_path, sync_spawn, sb)
    assert r.status_code == 200, r.text
    f = client.get("/api/full").json()
    assert f["status"] == "analysed" and f["all_covered"] and f["source"] == "ai" and f["tool"] == "ElevenLabs"
    assert client.get("/api/full/s01/audio").status_code == 200
    # nothing changes in the scene takes before you submit
    assert provenance.status(job.project, ["s01", "s02"]) == {"s01": "missing", "s02": "missing"}
    r = client.post("/api/full/accept", json={}, headers=H)
    assert r.status_code == 200, r.text
    takes = provenance.load(job.project)["scenes"]
    assert {t["kind"] for t in takes.values()} == {"full"} and takes["s01"]["source"] == "ai"
    assert takes["s01"]["split_from"]["sha256"] == fullvoice.load_report(job.project)["sha256"]
    st = client.get("/api/state").json()["job"]
    assert st["recorded"] == 2 and {s["state"] for s in st["scenes"]} == {"full"}
    assert st["scenes"][0]["source"] == "ai" and "ElevenLabs" in st["voice"]["statement"]
    for sid in ("s01", "s02"):
        assert client.post(f"/api/scene/{sid}/verify", json={"verified": True}, headers=H).status_code == 200
    r = client.post("/api/declare", json={"name": "Tester", "confirm": True}, headers=H)
    assert r.status_code == 200, r.text
    ev = provenance.evaluate(job.project, ["s01", "s02"])
    assert ev["publishable"] and ev["source"] == "ai" and "AI voice tool ElevenLabs" in ev["declaration"]["statement"]
    # the publishing pack discloses the AI voice and records the source in the approval
    fake_render(job)
    r = client.post("/api/approve", json={"name": "Tester", "watched": True}, headers=H)
    assert r.status_code == 200, r.text
    pack = json.loads((job.render / "publish" / "publish_pack.json").read_text(encoding="utf-8"))
    assert pack["voice"]["source"] == "ai" and "AI-generated voice (ElevenLabs)" in pack["ai_disclosure"]
    assert pack["approval"]["voice_source"] == "ai" and pack["approval"]["voice_confirmed_by"] == "Tester"
    assert "AI voice" in (job.render / "publish" / "checklist.md").read_text(encoding="utf-8")


def test_ui_full_voiceover_missing_line_needs_force(client, job, tmp_path, sync_spawn):
    sb = json.loads(job.entry().read_text(encoding="utf-8"))
    assert upload_full(client, tmp_path, sync_spawn, sb, skip=("s02",), voice_source="own").status_code == 200
    f = client.get("/api/full").json()
    assert not f["all_covered"] and f["counts"]["missing"] == 1
    r = client.post("/api/full/accept", json={}, headers=H)
    assert r.status_code == 400 and "s02" in r.json()["error"]
    assert provenance.status(job.project, ["s01", "s02"])["s01"] == "missing"     # nothing applied
    assert client.post("/api/full/accept", json={"force": True}, headers=H).status_code == 400  # no blanket bypass
    assert client.post("/api/full/s02/listened", json={"ok": True}, headers=H).status_code == 200
    assert client.post("/api/full/accept", json={}, headers=H).status_code == 200
    takes = provenance.load(job.project)["scenes"]
    assert takes["s02"]["split_from"]["checked_by"] == "you (listened)"
    assert takes["s01"]["split_from"]["checked_by"] == "word check"
    assert provenance.sources(job.project, ["s01", "s02"])["source"] == "own"
    assert "my own voice" in provenance.evaluate(job.project, ["s01", "s02"])["statement"]


def test_full_voiceover_test_mode_is_never_publishable(client, job, tmp_path, sync_spawn):
    sb = json.loads(job.entry().read_text(encoding="utf-8"))
    assert upload_full(client, tmp_path, sync_spawn, sb, test="1").status_code == 200
    assert client.post("/api/full/accept", json={}, headers=H).status_code == 200
    assert provenance.status(job.project, ["s01", "s02"]) == {"s01": "test", "s02": "test"}
    assert client.post("/api/scene/s01/verify", json={"verified": True}, headers=H).status_code == 400


def test_changed_voice_source_cancels_confirmation(client, job, tmp_path, sync_spawn):
    sb = json.loads(job.entry().read_text(encoding="utf-8"))
    upload_full(client, tmp_path, sync_spawn, sb, voice_source="own")
    client.post("/api/full/accept", json={}, headers=H)
    for sid in ("s01", "s02"):
        client.post(f"/api/scene/{sid}/verify", json={"verified": True}, headers=H)
    assert client.post("/api/declare", json={"name": "T", "confirm": True}, headers=H).status_code == 200
    # one line replaced by an AI take -> verification + declaration gone, new wording is "mixed"
    f = tmp_path / "x.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=f=300:d=1.5", str(f)], check=True)
    r = client.post("/api/scene/s02/audio", files={"file": ("x.wav", f.read_bytes(), "audio/wav")},
                    data={"source": "uploaded", "voice_source": "ai", "tool": "ElevenLabs"}, headers=H)
    assert r.status_code == 200, r.text
    ev = provenance.evaluate(job.project, ["s01", "s02"])
    assert not ev["publishable"] and ev["source"] == "mixed" and "own voice" in ev["statement"]
    # the microphone is always your own voice
    r = client.post("/api/scene/s02/audio", files={"file": ("x.webm", f.read_bytes(), "audio/webm")},
                    data={"source": "recorded", "voice_source": "ai", "tool": "X"}, headers=H)
    assert r.status_code == 400


def test_low_memory_then_cut_by_pauses(client, job, tmp_path, sync_spawn, monkeypatch):
    from studio import runtime
    monkeypatch.setattr(runtime, "wait_for_memory", lambda need, **kw: (False, 1.0))
    sb = json.loads(job.entry().read_text(encoding="utf-8"))
    assert upload_full(client, tmp_path, sync_spawn, sb).status_code == 200
    sync_spawn["words"] = None                     # force the real transcription path -> RAM check
    assert client.post("/api/full/again", json={"method": "words"}, headers=H).status_code == 200
    f = client.get("/api/full").json()
    assert f["status"] == "failed" and f["low_memory"]["free_gb"] == 1.0 and "Check again" in f["error"]
    # same file, no word check, little memory
    assert client.post("/api/full/again", json={"method": "pauses"}, headers=H).status_code == 200
    f = client.get("/api/full").json()
    assert f["status"] == "analysed" and f["method"] == "pauses" and f["counts"]["unchecked"] == 2
    r = client.post("/api/full/accept", json={}, headers=H)
    assert r.status_code == 400 and "s01, s02" in r.json()["error"]
    for sid in ("s01", "s02"):
        assert client.post(f"/api/full/{sid}/listened", json={"ok": True}, headers=H).status_code == 200
    assert client.post("/api/full/accept", json={}, headers=H).status_code == 200
    assert provenance.status(job.project, ["s01", "s02"]) == {"s01": "full", "s02": "full"}
    assert client.post("/api/full/again", json={"method": "pauses"}, headers=H).status_code == 400   # accepted


def test_full_check_refused_while_production_runs(client, job, tmp_path, sync_spawn, monkeypatch):
    monkeypatch.setattr(server, "_running", lambda: True)
    sb = json.loads(job.entry().read_text(encoding="utf-8"))
    assert upload_full(client, tmp_path, sync_spawn, sb).status_code == 409


def test_cli_full_and_accept(job, tmp_path, monkeypatch, capsys):
    sbp = job.entry()
    sb = json.loads(sbp.read_text(encoding="utf-8"))
    words, spans, total = fake_words(sb)
    f = voiceover(tmp_path / "vo.wav", spans, total)
    real = fullvoice.analyse
    monkeypatch.setattr(fullvoice, "analyse", lambda p, words_=None, model="small", method="words": real(p, words=words))
    from studio import __main__ as cli
    cli.main(["voice", str(sbp), "full", str(f), "--source", "own"])
    assert "recognised in its piece 2" in capsys.readouterr().out
    cli.main(["voice", str(sbp), "full-accept"])
    assert "verify" in capsys.readouterr().out
    assert provenance.status(job.project, ["s01", "s02"]) == {"s01": "full", "s02": "full"}
    cli.main(["voice", str(sbp), "script"])
    assert capsys.readouterr().out == fullvoice.full_script(sb)


def test_full_dir_not_copied_into_new_job():
    assert "fullvoice" in server.JOB_EXCLUDE


def test_devanagari_transcript_matches_telugu_script():
    """Whisper often writes Telugu speech in Devanagari letters: folded onto the Telugu block."""
    sb = {"scenes": [{"id": "a", "narration": "నాలుగో రహస్యం దీని చేతులు"}]}
    words = [{"w": "नालुगो", "start": 0.0, "end": 0.5}, {"w": "रहस्यं", "start": 0.5, "end": 1.0},
             {"w": "दीनि", "start": 1.0, "end": 1.3}, {"w": "चेतुलु", "start": 1.3, "end": 1.8}]
    assert fullvoice.align(sb, words)["scenes"][0]["coverage"] == 1.0


def test_piece_check_finds_wrong_cut_and_manual_correction(client, job, tmp_path, sync_spawn):
    """A cut placed inside line 1 leaves part of it in piece 2: piece 2 shows 'extra' words and
    loses its status; correcting the cut fixes it. Confirmations of changed pieces are cancelled."""
    sbp = job.entry()
    sb = json.loads(sbp.read_text(encoding="utf-8"))
    words, spans, total = fake_words(sb)
    upload_full(client, tmp_path, sync_spawn, sb)
    good = fullvoice.load_report(job.project)["scenes"][1]["start"]
    assert all(r["status"] == "ok" for r in fullvoice.load_report(job.project)["scenes"])
    assert client.post("/api/full/s02/listened", json={"ok": True}, headers=H).status_code == 200
    w1 = [w for w in words if w["end"] <= spans[0][1]]
    bad_cut = round((w1[-2]["start"] + w1[-2]["end"]) / 2, 3)        # in the middle of a word of line 1
    assert client.post("/api/full/cuts", json={"starts": [bad_cut]}, headers=H).status_code == 200
    rep = fullvoice.load_report(job.project)
    r1, r2 = rep["scenes"]
    assert r2["extra_words"] and r2["listened"] is None and r1["missing_words"]
    assert r2["cut_start"]["in_speech"] and rep["cuts_in_speech"] == ["s02"]
    assert client.post("/api/full/cuts", json={"starts": [good]}, headers=H).status_code == 200
    rep = fullvoice.load_report(job.project)
    assert all(r["status"] == "ok" and not r["extra_words"] for r in rep["scenes"]) and not rep["cuts_in_speech"]
    # bad input
    assert client.post("/api/full/cuts", json={"starts": [0.1]}, headers=H).status_code == 400
    assert client.post("/api/full/cuts", json={"starts": [1, 2]}, headers=H).status_code == 400
    assert client.get("/api/full/source").status_code == 200


def test_pause_only_never_marks_recognised(client, job, tmp_path, sync_spawn):
    sb = json.loads(job.entry().read_text(encoding="utf-8"))
    upload_full(client, tmp_path, sync_spawn, sb)
    assert client.post("/api/full/again", json={"method": "pauses"}, headers=H).status_code == 200
    rep = fullvoice.load_report(job.project)
    assert {r["status"] for r in rep["scenes"]} == {"unchecked"} and all(r["coverage"] is None for r in rep["scenes"])


def test_voice_package_round_trip_keeps_confirmation(client, job, tmp_path, sync_spawn):
    """Laptop: submit + verify + confirm, download the voice package. Production computer: import
    into its own job copy -> still publishable (same files, same digest)."""
    from studio.production import voicepack
    sb = json.loads(job.entry().read_text(encoding="utf-8"))
    upload_full(client, tmp_path, sync_spawn, sb)
    assert client.post("/api/full/accept", json={}, headers=H).status_code == 200
    for sid in ("s01", "s02"):
        assert client.post(f"/api/scene/{sid}/verify", json={"verified": True}, headers=H).status_code == 200
    assert client.post("/api/declare", json={"name": "Tester", "confirm": True}, headers=H).status_code == 200
    r = client.get("/download/voice")
    assert r.status_code == 200
    pkg = tmp_path / "pkg.zip"
    pkg.write_bytes(r.content)
    # simulate the other computer: wipe this job's narration, import the package
    import shutil
    for d in ("audio", "raw", "fullvoice"):
        shutil.rmtree(job.project / d)
    res = voicepack.import_(job.entry(), pkg)
    assert res["publishable"] and res["same_as_exported"] and res["source"] == "ai"
    # a source project is never written
    from studio import config
    src_sb = config.data_root() / "projects" / "mini" / "storyboard.json"
    before = sorted(p.name for p in src_sb.parent.rglob("*"))
    with pytest.raises(SystemExit, match="never into a source project"):
        voicepack.import_(src_sb, pkg)
    assert sorted(p.name for p in src_sb.parent.rglob("*")) == before


def test_voice_package_rejects_tampering(client, job, tmp_path, sync_spawn):
    import zipfile
    from studio.production import voicepack
    sb = json.loads(job.entry().read_text(encoding="utf-8"))
    upload_full(client, tmp_path, sync_spawn, sb)
    client.post("/api/full/accept", json={}, headers=H)
    pkg = tmp_path / "p.zip"
    voicepack.export(job.entry(), pkg)
    before = provenance.load(job.project)
    # changed audio -> SHA mismatch, nothing imported
    bad = tmp_path / "bad.zip"
    with zipfile.ZipFile(pkg) as zi, zipfile.ZipFile(bad, "w") as zo:
        for i in zi.infolist():
            data = zi.read(i.filename)
            zo.writestr(i.filename, data + b"x" if i.filename == "audio/s01.wav" else data)
    with pytest.raises(SystemExit, match="SHA-256"):
        voicepack.import_(job.entry(), bad)
    # path outside the allowed names
    evil = tmp_path / "evil.zip"
    with zipfile.ZipFile(pkg) as zi, zipfile.ZipFile(evil, "w") as zo:
        m = json.loads(zi.read("manifest.json"))
        m["files"]["../../x.txt"] = "0"
        zo.writestr("manifest.json", json.dumps(m))
        for i in zi.infolist():
            if i.filename != "manifest.json":
                zo.writestr(i.filename, zi.read(i.filename))
        zo.writestr("../../x.txt", b"x")
    with pytest.raises(SystemExit, match="unexpected files"):
        voicepack.import_(job.entry(), evil)
    # other storyboard lines
    other = dict(sb, scenes=[dict(sb["scenes"][0], narration="వేరే"), sb["scenes"][1]])
    job.entry().write_text(json.dumps(other, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(SystemExit, match="different storyboard"):
        voicepack.import_(job.entry(), pkg)
    assert provenance.load(job.project) == before
