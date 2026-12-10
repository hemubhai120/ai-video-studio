"""M1 browser UI (studio/ui/server.py) and recorded-voice handling. Temporary data root (conftest)."""
import hashlib
import io
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from studio import config, jobs  # noqa: E402
from studio.production import provenance, voice  # noqa: E402
from studio.ui import server  # noqa: E402

PORT = 8765
H = {"X-HKstories": "1"}


def tree_hash(root: Path) -> dict:
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


def tone(path: Path, seconds: float = 1.5, lead: float = 0.8, gap: float = 0.0, volume: float = 0.3) -> Path:
    """Test audio: silence, a tone, (optional long pause + tone), silence. Never a voice."""
    parts = [f"anullsrc=r=48000:cl=mono:d={lead}", f"sine=f=300:r=48000:d={seconds}"]
    if gap:
        parts += [f"anullsrc=r=48000:cl=mono:d={gap}", f"sine=f=300:r=48000:d={seconds}"]
    parts.append(f"anullsrc=r=48000:cl=mono:d={lead}")
    inputs = sum((["-f", "lavfi", "-i", p] for p in parts), [])
    n = len(parts)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex",
                    "".join(f"[{i}]" for i in range(n)) + f"concat=n={n}:v=0:a=1,volume={volume}", str(path)],
                   check=True)
    return path


@pytest.fixture
def source():
    d = config.data_root() / "projects" / "mini"
    (d / "images").mkdir(parents=True)
    (d / "audio").mkdir()
    (d / "cards").mkdir()
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=blue:s=64x64",
                    "-frames:v", "1", str(d / "images" / "s01.png")], check=True)
    for sid in ("s01", "s02"):                       # placeholder voice in the source (must not be copied)
        tone(d / "audio" / f"{sid}.wav", 1.0)
    (d / "audio" / "voice.meta.json").write_text(json.dumps({"engine": "espeak", "publishable": False}))
    sb = {"slug": "mini-short", "title": "మినీ", "format": "shorts", "language": "te", "target_duration_s": 20,
          "scenes": [
              {"id": "s01", "beat": "hook", "narration": "మూడు గుండెలు ఉన్నాయి.", "emphasis": ["మూడు గుండెలు"],
               "claims": [], "visual": {"source": "generated", "asset": "images/s01.png"}},
              {"id": "s02", "beat": "cta", "narration": "కామెంట్ చేయండి.", "emphasis": [], "claims": [],
               "visual": {"source": "card", "asset": "cards/s02.mp4", "background": "images/s01.png"}}]}
    (d / "storyboard.json").write_text(json.dumps(sb, ensure_ascii=False), encoding="utf-8")
    (d / "claims.json").write_text("[]")
    (d / "project.json").write_text(json.dumps({"slug": "mini-short", "output_dir": "x"}))
    (d / "publish.json").write_text(json.dumps({
        "title": "ఆక్టోపస్ రహస్యాలు", "primary_keyword": "ఆక్టోపస్", "description": "వివరణ ఆక్టోపస్ ?",
        "tags": ["a", "b"], "hashtags": ["#Shorts"], "instagram_caption": "cap", "instagram_hashtags": ["#x"],
        "thumbnail_text": "3 గుండెలు!"}, ensure_ascii=False), encoding="utf-8")
    return d


@pytest.fixture
def client():
    return TestClient(server.create_app(PORT), base_url=f"http://127.0.0.1:{PORT}")


@pytest.fixture
def job(client, source):
    r = client.post("/api/job", json={"source": "mini"}, headers=H)
    assert r.status_code == 200, r.text
    return jobs.current_job()


def record_all(client, tmp_path, test=False, confirm=True, source="uploaded", seconds=1.5):
    """Upload a take for both scenes; with confirm=True also verify each and declare (own voice)."""
    for sid in ("s01", "s02"):
        f = tone(tmp_path / f"{sid}.wav", seconds)
        r = client.post(f"/api/scene/{sid}/audio", files={"file": (f"{sid}.wav", f.read_bytes(), "audio/wav")},
                        data={"source": source, "test": "1" if test else "0"}, headers=H)
        assert r.status_code == 200, r.text
    if confirm and not test:
        for sid in ("s01", "s02"):
            assert client.post(f"/api/scene/{sid}/verify", json={"verified": True}, headers=H).status_code == 200
        r = client.post("/api/declare", json={"name": "Tester", "confirm": True}, headers=H)
        assert r.status_code == 200, r.text


def fake_render(job: jobs.Job, preview: bool | None = None, qc: str = "pass", video: bytes = b"VIDEO"):
    """What build+render would leave behind; the narration digest is taken from the current files."""
    slug = job.render_slug()
    (job.render / f"{slug}.mp4").write_bytes(video)
    (job.render / f"{slug}_thumbnail.jpg").write_bytes(b"JPG")
    pdir = job.project
    ev = provenance.evaluate(pdir, ["s01", "s02"])
    if preview is None:
        preview = not ev["publishable"]
    (pdir / "timing.json").write_text(json.dumps({"technical_preview": preview,
                                                  "voice": {"digest": ev["digest"], "publishable": ev["publishable"]}}))
    (pdir / "qc_report.json").write_text(json.dumps({"result": qc, "issues": []}))
    job.data["final"] = {"sha256": jobs.sha256(job.final_video())}
    job.set_state("rendered")


# ------------------------------------------------------------------ safety: localhost only
def test_foreign_host_origin_and_missing_header_are_refused(client, source):
    assert client.get("/api/state", headers={"Host": "evil.example:8765"}).status_code == 403
    assert client.post("/api/job", json={"source": "mini"}).status_code == 403            # no X-HKstories
    r = client.post("/api/job", json={"source": "mini"}, headers={**H, "Origin": "http://evil.example"})
    assert r.status_code == 403
    assert not (config.data_root() / "jobs" / "active").exists() or not jobs.list_jobs()
    assert client.get("/api/state").status_code == 200
    assert client.get("/", headers={"Host": f"localhost:{PORT}"}).status_code == 200


def test_ui_binds_loopback_only(monkeypatch):
    seen = {}
    import uvicorn
    monkeypatch.setattr(uvicorn, "run", lambda app, host, port, **kw: seen.update(host=host, port=port))
    server.main(["--no-browser", "--port", "8799"])
    assert seen == {"host": "127.0.0.1", "port": 8799}


# ------------------------------------------------------------------ job from a project
def test_new_job_is_a_copy_without_the_placeholder_voice(client, source):
    before = tree_hash(source)
    st = client.get("/api/state").json()
    assert [s["name"] for s in st["sources"]] == ["mini"] and st["job"] is None
    assert client.post("/api/job", json={"source": "mini"}, headers=H).status_code == 200
    j = jobs.current_job()
    assert tree_hash(source) == before                                  # original untouched
    assert not (j.project / "audio").exists()                           # espeak placeholder not copied
    assert (j.project / "images" / "s01.png").exists()                  # illustrations reused
    assert (j.project / "script_recording.md").exists()
    assert j.data["excluded"] and "audio" in j.data["excluded"]
    # one job at a time
    r = client.post("/api/job", json={"source": "mini"}, headers=H)
    assert r.status_code == 409 and "One video at a time" in r.json()["error"]
    s = client.get("/api/state").json()["job"]
    assert s["recorded"] == 0 and s["total"] == 2 and s["estimate_s"] is None
    assert client.post("/api/job", json={"source": "../../etc"}, headers=H).status_code == 400


# ------------------------------------------------------------------ recording
def test_upload_cleans_each_scene_publishable_only_after_verify_and_declaration(client, job, tmp_path, source):
    before = tree_hash(source)
    f = tone(tmp_path / "a.wav", seconds=1.5, lead=1.0)
    r = client.post("/api/scene/s01/audio", files={"file": ("take.wav", f.read_bytes(), "audio/wav")}, headers=H)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["raw_seconds"] > 3.4 and 1.3 < d["seconds"] < 2.0             # silence trimmed
    assert (job.project / "raw" / "s01.wav").exists() and (job.project / "audio" / "s01.wav").exists()
    meta = json.loads((job.project / "audio" / "voice.meta.json").read_text())
    assert meta["engine"] == "record" and meta["publishable"] is False and meta["missing"] == ["s02"]
    assert d["state"] == "uploaded"
    r = client.post("/api/run", headers=H)
    assert r.status_code == 400 and "s02" in r.json()["error"]
    # re-record s01 as a different format: the old take is replaced, not kept beside it
    m4a = tmp_path / "b.m4a"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(f), "-c:a", "aac", str(m4a)], check=True)
    assert client.post("/api/scene/s01/audio", files={"file": ("x.m4a", m4a.read_bytes())}, headers=H).status_code == 200
    assert sorted(p.name for p in (job.project / "raw").iterdir()) == ["s01.m4a"]
    f2 = tone(tmp_path / "c.wav")
    assert client.post("/api/scene/s02/audio", files={"file": ("c.wav", f2.read_bytes())}, headers=H).status_code == 200
    meta = json.loads((job.project / "audio" / "voice.meta.json").read_text())
    assert meta["publishable"] is False and meta["missing"] == []          # uploaded, but not verified by you
    s = client.get("/api/state").json()["job"]
    assert s["recorded"] == 2 and s["estimate_s"] >= 5.0
    assert [r["state"] for r in s["scenes"]] == ["uploaded", "uploaded"] and s["voice"]["verified"] == 0
    # the declaration needs every line verified first
    r = client.post("/api/declare", json={"name": "Tester", "confirm": True}, headers=H)
    assert r.status_code == 400 and "verified" in r.json()["error"]
    for sid in ("s01", "s02"):
        assert client.post(f"/api/scene/{sid}/verify", json={"verified": True}, headers=H).json()["state"] == "verified"
    assert json.loads((job.project / "audio" / "voice.meta.json").read_text())["publishable"] is False
    assert client.post("/api/declare", json={"name": "Tester", "confirm": False}, headers=H).status_code == 400
    assert client.post("/api/declare", json={"name": " ", "confirm": True}, headers=H).status_code == 400
    assert client.post("/api/declare", json={"name": "Tester", "confirm": True}, headers=H).status_code == 200
    meta = json.loads((job.project / "audio" / "voice.meta.json").read_text())
    assert meta["publishable"] is True
    v = client.get("/api/state").json()["job"]["voice"]
    assert v["publishable"] and v["declaration"]["name"] == "Tester" and "own voice" in v["statement"]
    assert client.get("/api/scene/s01/audio").headers["content-type"] == "audio/wav"
    assert client.get("/api/scene/s01/image").status_code == 200
    assert client.get("/api/scene/s02/image").status_code == 200          # card -> its background
    assert tree_hash(source) == before


def test_upload_rejects_bad_files(client, job, tmp_path):
    assert client.post("/api/scene/s01/audio", files={"file": ("x.exe", b"MZ" * 1000)}, headers=H).status_code == 400
    assert client.post("/api/scene/s01/audio", files={"file": ("x.wav", b"RIFF")}, headers=H).status_code == 400
    r = client.post("/api/scene/s01/audio", files={"file": ("x.wav", b"not audio" * 500)}, headers=H)
    assert r.status_code == 400 and "Could not read" in r.json()["error"]
    assert not list((job.project / "raw").glob("s01.*"))
    assert client.post("/api/scene/s99/audio", files={"file": ("x.wav", b"x" * 2000)}, headers=H).status_code == 404


def test_clean_shortens_long_pauses_and_warns(tmp_path):
    pdir = tmp_path / "p"
    (pdir / "raw").mkdir(parents=True)
    tone(pdir / "raw" / "s01.wav", seconds=1.0, lead=0.5, gap=2.5)
    r = voice.clean_scene(pdir, "s01", suggested=1.0)
    assert r["raw_seconds"] > 5.4
    assert r["seconds"] < 3.0                    # two 1 s tones; the 2.5 s pause becomes about 0.75 s
    assert any("longer than the suggested" in w for w in r["warnings"])
    tone(pdir / "raw" / "s02.wav", seconds=1.0, volume=0.002)
    assert any("quiet" in w for w in voice.clean_scene(pdir, "s02")["warnings"])


def test_espeak_meta_never_publishable(tmp_path):
    voice._write_meta(tmp_path, "espeak", {"seconds_per_scene": {}})
    assert json.loads((tmp_path / "audio" / "voice.meta.json").read_text())["publishable"] is False


# ------------------------------------------------------------------ run / progress
def test_run_starts_the_job_pipeline_in_a_separate_process(client, job, tmp_path, monkeypatch):
    record_all(client, tmp_path)
    seen = {}

    class FakeProc:
        def __init__(self, cmd, **kw):
            seen["cmd"] = cmd
            kw["stdout"].write("[job] check: running\n")

        def poll(self):
            return 1

    monkeypatch.setattr(server, "_spawn", FakeProc)
    r = client.post("/api/run", headers=H)
    assert r.status_code == 200, r.text
    assert seen["cmd"][1:] == ["-m", "studio", "job", "resume", "--id", job.id, "--from", "build"]
    p = client.get("/api/progress").json()
    assert p["running"] is False and p["returncode"] == 1 and "error" in p
    assert "[job] check: running" in p["log"]


# ------------------------------------------------------------------ publish / approve / download
def test_publish_edit_approve_and_download(client, job, tmp_path):
    record_all(client, tmp_path)
    fake_render(job)
    assert client.post("/api/deliver", json={"to": str(tmp_path / "x")}, headers=H).status_code == 400   # not approved
    assert client.post("/api/publish", json={"title": ""}, headers=H).status_code == 400
    assert client.post("/api/publish", json={"tags": "a,b"}, headers=H).status_code == 400
    assert client.post("/api/publish", json={"title": "x" * 101}, headers=H).status_code == 400
    r = client.post("/api/publish", json={"title": "ఆక్టోపస్ కొత్త శీర్షిక", "tags": ["ఆక్టోపస్", " ", "octopus"],
                                          "unknown": "ignored"}, headers=H)
    assert r.status_code == 200 and r.json()["seo"]["max"] == 100
    meta = json.loads((job.project / "publish.json").read_text(encoding="utf-8"))
    assert meta["title"] == "ఆక్టోపస్ కొత్త శీర్షిక" and meta["tags"] == ["ఆక్టోపస్", "octopus"] and "unknown" not in meta
    assert (job.render / "publish" / "youtube.txt").read_text(encoding="utf-8").startswith("ఆక్టోపస్ కొత్త")
    # approval needs a name and the "watched" tick
    assert client.post("/api/approve", json={"name": "", "watched": True}, headers=H).status_code == 400
    assert client.post("/api/approve", json={"name": "Tester", "watched": False}, headers=H).status_code == 400
    r = client.post("/api/approve", json={"name": "Tester", "watched": True}, headers=H)
    assert r.status_code == 200 and r.json()["approval"]["approved_by"] == "Tester"
    assert client.get("/api/state").json()["job"]["approval"]["approved_by"] == "Tester"
    # editing the texts afterwards cancels the approval: downloads are labelled preview again
    client.post("/api/publish", json={"title": "ఆక్టోపస్ మళ్లీ"}, headers=H)
    assert client.get("/api/state").json()["job"]["approval"] is None
    assert "PREVIEW-NOT-FOR-UPLOAD" in client.get("/download/video").headers["content-disposition"]
    r = client.post("/api/approve", json={"name": "Tester", "watched": True}, headers=H)
    assert r.status_code == 200
    pack = json.loads((job.render / "publish" / "publish_pack.json").read_text(encoding="utf-8"))
    assert pack["status"] == "approved" and pack["voice"]["confirmed_by"] == "Tester"
    assert pack["approval"]["own_voice_confirmed_by"] == "Tester"
    assert not (job.render / "publish" / "NOT_FOR_UPLOAD.txt").exists()
    # downloads
    v = client.get("/download/video")
    assert v.status_code == 200 and v.content == b"VIDEO"
    assert 'filename="mini-short.mp4"' in v.headers["content-disposition"]
    assert client.get("/video", headers={"Range": "bytes=1-2"}).status_code == 206
    resp = client.get("/download/pack")
    assert "PREVIEW" not in resp.headers["content-disposition"]
    z = zipfile.ZipFile(io.BytesIO(resp.content))
    names = set(z.namelist())
    assert {"mini-short.mp4", "mini-short_thumbnail.jpg", "youtube.txt", "instagram.txt", "checklist.md",
            "publish_pack.json"} <= names and "NOT_FOR_UPLOAD.txt" not in names
    # verified delivery to a folder
    out = tmp_path / "Downloads"
    r = client.post("/api/deliver", json={"to": str(out)}, headers=H)
    assert r.status_code == 200 and r.json()["verified"] is True
    assert (out / "mini-short.mp4").read_bytes() == b"VIDEO"
    assert jobs.current_job().state == "delivered"


def test_preview_or_failed_qc_cannot_be_approved(client, job, tmp_path):
    record_all(client, tmp_path)
    fake_render(job, preview=True)
    r = client.post("/api/approve", json={"name": "Tester", "watched": True}, headers=H)
    assert r.status_code == 400 and "TECHNICAL PREVIEW" in r.json()["error"]
    fake_render(jobs.current_job(), preview=False, qc="fail")
    r = client.post("/api/approve", json={"name": "Tester", "watched": True}, headers=H)
    assert r.status_code == 400 and "QC" in r.json()["error"]


def test_no_job_and_no_video_answers(client, source):
    assert client.get("/api/progress").status_code == 409
    assert client.post("/api/run", headers=H).status_code == 409
    client.post("/api/job", json={"source": "mini"}, headers=H)
    assert client.get("/video").status_code == 404
    assert client.get("/download/pack").status_code == 404
    assert client.get("/static/../server.py").status_code == 404
    assert client.get("/fonts/NotoSansTelugu-Regular.ttf").status_code == 200


# ------------------------------------------------------------------ safeguard: test audio vs your own voice
def test_test_audio_is_labelled_and_can_never_be_verified_or_published(client, job, tmp_path, monkeypatch):
    record_all(client, tmp_path, test=True)
    st = client.get("/api/state").json()["job"]
    assert [r["state"] for r in st["scenes"]] == ["test", "test"]
    assert st["voice"]["has_test_audio"] and not st["voice"]["publishable"]
    r = client.post("/api/scene/s01/verify", json={"verified": True}, headers=H)
    assert r.status_code == 400 and "TEST" in r.json()["error"]
    assert client.post("/api/declare", json={"name": "Tester", "confirm": True}, headers=H).status_code == 400
    assert json.loads((job.project / "audio" / "voice.meta.json").read_text())["publishable"] is False

    class FakeProc:
        def __init__(self, cmd, **kw):
            pass

        def poll(self):
            return 0
    monkeypatch.setattr(server, "_spawn", FakeProc)
    r = client.post("/api/run", headers=H)                 # a run is allowed, but only as a preview
    assert r.status_code == 200 and r.json()["preview"] is True
    # what the render leaves behind: a preview pack
    fake_render(job)
    from studio.publishing import pack
    p = pack.build(job.entry())
    assert p["technical_preview"] and p["status"] == "PREVIEW — NOT FOR UPLOAD"
    assert p["voice"]["status"] == "TEST / PLACEHOLDER AUDIO"
    assert (job.render / "publish" / "NOT_FOR_UPLOAD.txt").exists()
    assert "PREVIEW — NOT FOR UPLOAD" in (job.render / "publish" / "checklist.md").read_text(encoding="utf-8")
    r = client.post("/api/approve", json={"name": "Tester", "watched": True}, headers=H)
    assert r.status_code == 400
    # downloads are clearly named; the zip carries the marker file; deliver refuses
    assert "PREVIEW-NOT-FOR-UPLOAD.mp4" in client.get("/download/video").headers["content-disposition"]
    resp = client.get("/download/pack")
    assert "PREVIEW-NOT-FOR-UPLOAD.zip" in resp.headers["content-disposition"]
    names = zipfile.ZipFile(io.BytesIO(resp.content)).namelist()
    assert "mini-short_PREVIEW-NOT-FOR-UPLOAD.mp4" in names and "mini-short.mp4" not in names
    assert "NOT_FOR_UPLOAD.txt" in names
    assert client.post("/api/deliver", json={"to": str(tmp_path / "out")}, headers=H).status_code == 400
    assert not (tmp_path / "out").exists()


def test_video_built_with_test_audio_cannot_be_approved_after_replacing_the_takes(client, job, tmp_path):
    record_all(client, tmp_path, test=True)
    fake_render(job)                                   # rendered from the TEST takes
    record_all(client, tmp_path, seconds=1.8)          # your own takes now, verified + confirmed
    assert client.get("/api/state").json()["job"]["voice"]["publishable"] is True
    r = client.post("/api/approve", json={"name": "Tester", "watched": True}, headers=H)
    assert r.status_code == 400 and "produce it again" in r.json()["error"]
    # same audio bytes as the test takes still need a new (non-preview) build
    record_all(client, tmp_path, test=True)
    fake_render(job)
    record_all(client, tmp_path)
    r = client.post("/api/approve", json={"name": "Tester", "watched": True}, headers=H)
    assert r.status_code == 400 and "produce it again" in r.json()["error"]


def test_any_change_cancels_verification_and_declaration(client, job, tmp_path):
    record_all(client, tmp_path)
    pdir = job.project
    assert provenance.evaluate(pdir, ["s01", "s02"])["publishable"]
    # re-recording a line
    f = tone(tmp_path / "new.wav", seconds=1.2)
    client.post("/api/scene/s02/audio", files={"file": ("n.wav", f.read_bytes())}, data={"source": "recorded"},
                headers=H)
    ev = provenance.evaluate(pdir, ["s01", "s02"])
    assert ev["states"] == {"s01": "verified", "s02": "recorded"} and ev["declaration"] is None
    assert not ev["publishable"]
    # un-verifying a line
    client.post("/api/scene/s02/verify", json={"verified": True}, headers=H)
    client.post("/api/declare", json={"name": "Tester", "confirm": True}, headers=H)
    client.post("/api/scene/s01/verify", json={"verified": False}, headers=H)
    assert not provenance.evaluate(pdir, ["s01", "s02"])["publishable"]
    # a narration file changed or copied in by hand (no record) is never publishable
    client.post("/api/scene/s01/verify", json={"verified": True}, headers=H)
    client.post("/api/declare", json={"name": "Tester", "confirm": True}, headers=H)
    shutil.copyfile(tmp_path / "new.wav", pdir / "audio" / "s01.wav")
    assert provenance.evaluate(pdir, ["s01", "s02"])["states"]["s01"] == "changed"
    data = provenance.load(pdir)
    data["scenes"].pop("s01")
    provenance.save(pdir, data)
    ev = provenance.evaluate(pdir, ["s01", "s02"])
    assert ev["states"]["s01"] == "unknown" and not ev["publishable"]


def test_placeholder_and_command_line_takes(tmp_path):
    pdir = tmp_path / "p"
    (pdir / "audio").mkdir(parents=True)
    (pdir / "raw").mkdir()
    tone(pdir / "audio" / "s01.wav", 1.0)
    provenance.record_take(pdir, "s01", "placeholder", None)        # what voice.synth (espeak) records
    assert provenance.status(pdir, ["s01"]) == {"s01": "placeholder"}
    with pytest.raises(SystemExit):
        provenance.verify(pdir, "s01")
    # voice prep on the command line: a 'file' take, unverified until the speaker confirms
    tone(pdir / "raw" / "s01.wav", 1.0)
    voice.clean_scene(pdir, "s01")
    assert provenance.status(pdir, ["s01"]) == {"s01": "file"}
    assert not provenance.evaluate(pdir, ["s01"])["publishable"]


def test_command_line_confirmation(tmp_path, source):
    j = jobs.new_job("cli", from_dir=source, exclude={"audio"})
    sbp = j.entry()
    (j.project / "raw").mkdir(exist_ok=True)
    for sid in ("s01", "s02"):
        tone(j.project / "raw" / f"{sid}.wav")
    voice.prep(sbp)
    answers = iter(["yes", "no"])
    with pytest.raises(SystemExit):
        voice.confirm_cli(sbp, "Tester", answer=lambda _q: next(answers))
    assert provenance.status(j.project, ["s01", "s02"]) == {"s01": "verified", "s02": "file"}
    answers = iter(["yes", "nope"])
    with pytest.raises(SystemExit):
        voice.confirm_cli(sbp, "Tester", answer=lambda _q: next(answers))
    answers = iter(["I CONFIRM"])                      # both lines verified already: only the statement
    d = voice.confirm_cli(sbp, "Tester", answer=lambda _q: next(answers))
    assert d["name"] == "Tester"
    assert json.loads((j.project / "audio" / "voice.meta.json").read_text())["publishable"] is True


def test_recording_guide_lists_every_line_format_and_advice(client, job):
    r = client.get("/guide")
    assert r.status_code == 200
    g = r.content.decode("utf-8")
    for text in ("ఉన్నాయి.", "కామెంట్ చేయండి.", "Recording format", "48 kHz", "mono",
                 "15–20 cm", "clipping", "Voice and pronunciation", "same way every time", "verified",
                 "cannot recognise voices", "TEST", "raw/s01.wav", "raw/s02.wav", "**మూడు గుండెలు**"):
        assert text in g, text


def test_command_line_deliver_refuses_unapproved_mode_b_video(client, job, tmp_path):
    record_all(client, tmp_path, test=True)
    fake_render(job)
    from studio.publishing import pack
    pack.build(job.entry())
    j = jobs.current_job()
    assert jobs.publish_approved(j) is False
    with pytest.raises(SystemExit, match="NOT approved"):
        jobs.deliver(j, tmp_path / "out")
    assert not (tmp_path / "out").exists()
    rec = jobs.deliver(j, tmp_path / "out", preview=True)          # explicit preview copy, clearly named
    assert rec["preview"] and rec["verified"]
    assert (tmp_path / "out" / "mini-short_PREVIEW-NOT-FOR-UPLOAD.mp4").exists()
    assert not (tmp_path / "out" / "mini-short.mp4").exists()
    assert (tmp_path / "out" / "NOT_FOR_UPLOAD.txt").exists()


def test_command_line_deliver_of_approved_video_keeps_its_name(client, job, tmp_path):
    record_all(client, tmp_path)
    fake_render(job)
    assert client.post("/api/approve", json={"name": "Tester", "watched": True}, headers=H).status_code == 200
    j = jobs.current_job()
    assert jobs.publish_approved(j) is True
    rec = jobs.deliver(j, tmp_path / "out")
    assert not rec["preview"] and (tmp_path / "out" / "mini-short.mp4").exists()


def test_windows_connection_reset_noise_is_filtered():
    import logging
    from studio.ui.server import _QuietConnectionReset
    f = _QuietConnectionReset()
    def rec(msg, exc):
        return logging.LogRecord("asyncio", logging.ERROR, __file__, 1, msg, None,
                                 (type(exc), exc, None) if exc else None)
    noise = rec("Exception in callback _ProactorBasePipeTransport._call_connection_lost(None)",
                ConnectionResetError(10054, "forcibly closed"))
    assert f.filter(noise) is False
    assert f.filter(rec("Exception in callback something_else()", ConnectionResetError())) is True
    assert f.filter(rec("Exception in callback _ProactorBasePipeTransport._call_connection_lost(None)",
                        ValueError("x"))) is True
