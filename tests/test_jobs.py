"""Part B: one-video-at-a-time jobs. Every test runs in a temporary data root (conftest)."""
import hashlib
import json
import os
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from studio import config, jobs, runtime  # noqa: E402


def tree_hash(root: Path) -> dict:
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


@pytest.fixture
def source(tmp_path):
    """A legacy Phase 1 project folder (must never change)."""
    d = config.data_root() / "projects" / "demo"
    (d / "images").mkdir(parents=True)
    (d / "logs").mkdir()
    (d / "rejected").mkdir()
    (d / "images" / "a.png").write_bytes(b"img")
    (d / "logs" / "old.log").write_text("x")
    (d / "rejected" / "bad.png").write_bytes(b"bad")
    (d / "jobs.json").write_text("{}")
    (d / "project.json").write_text(json.dumps({"slug": "demo", "output_dir": "output/demo", "scenes": []}))
    return d


def fake_produce(monkeypatch, ok=True, payload=b"FINAL-VIDEO"):
    def produce(pj, extra=None, log_path=None):
        assert log_path and jobs.job_of(log_path) is not None   # the log stays inside the job
        cfg = json.loads(Path(pj).read_text())
        out = Path(cfg["output_dir"])
        (out / "work").mkdir(parents=True, exist_ok=True)
        (out / "work" / "inter.mp4").write_bytes(b"x" * 1000)
        if ok:
            (out / f"{cfg['slug']}.mp4").write_bytes(payload)
            (out / f"{cfg['slug']}_thumbnail.jpg").write_bytes(b"jpg")
        return {"status": "done" if ok else "failed"}
    monkeypatch.setattr(runtime, "produce_monitored", produce)


@pytest.fixture
def rendered(source, monkeypatch):
    fake_produce(monkeypatch)
    j = jobs.new_job("Demo Video", from_dir=source)
    return jobs.run(j)


# ------------------------------------------------------------------ creation / one job at a time
def test_new_job_copies_source_without_changing_it(source):
    before = tree_hash(source)
    j = jobs.new_job("demo", from_dir=source)
    assert tree_hash(source) == before
    assert j.data["mode"] == "phase1" and (j.project / "images" / "a.png").exists()
    for excluded in ("logs", "rejected", "jobs.json"):
        assert not (j.project / excluded).exists()
    assert json.loads((j.project / "project.json").read_text())["output_dir"] == str(j.dir / "render")
    assert j.dir.parent == jobs.active_root().resolve()


def test_only_one_active_job(source):
    j = jobs.new_job("one", from_dir=source)
    with pytest.raises(SystemExit, match="still active"):
        jobs.new_job("two", from_dir=source)
    jobs.park(j)
    j2 = jobs.new_job("two", from_dir=source)
    with pytest.raises(SystemExit, match="is active"):
        jobs.park(jobs.current_job(j.id), False)
    assert jobs.current_job().id == j2.id


def test_new_job_refuses_when_disk_is_low(source, monkeypatch):
    monkeypatch.setattr(jobs, "free_disk_gb", lambda p=None: 1.0)
    with pytest.raises(SystemExit, match="free disk"):
        jobs.new_job("x", from_dir=source)


def test_render_dir_inside_job_and_legacy_outside(source):
    j = jobs.new_job("demo", from_dir=source)
    assert jobs.render_dir_for(j.project, "demo") == j.render
    assert jobs.render_dir_for(source, "demo") == config.data_root() / "renders" / "demo"


# ------------------------------------------------------------------ run / resume / auto cleanup
def test_run_records_final_hash_and_removes_intermediates(rendered):
    j = rendered
    assert j.state == "rendered"
    assert j.data["final"]["sha256"] == hashlib.sha256(b"FINAL-VIDEO").hexdigest()
    assert not (j.render / "work").exists()                  # intermediates removed automatically
    assert j.final_video().exists() and (j.project / "images" / "a.png").exists()


def test_failed_run_can_be_resumed(source, monkeypatch):
    fake_produce(monkeypatch, ok=False)
    j = jobs.new_job("demo", from_dir=source)
    with pytest.raises(SystemExit, match="render failed"):
        jobs.run(j)
    assert jobs.current_job().state == "failed"
    fake_produce(monkeypatch, ok=True)
    assert jobs.run(jobs.current_job()).state == "rendered"


# ------------------------------------------------------------------ delivery + confirmation
def test_deliver_verifies_sha256_and_never_overwrites(rendered, tmp_path):
    dest = tmp_path / "Downloads"
    dest.mkdir()
    (dest / "demo.mp4").write_bytes(b"someone else's video")
    rec = jobs.deliver(rendered, dest)
    assert rec["verified"] and Path(rec["path"]).name == "demo (2).mp4"
    assert (dest / "demo.mp4").read_bytes() == b"someone else's video"
    assert jobs.current_job().state == "delivered"


def test_corrupted_copy_is_not_a_delivery(rendered, tmp_path, monkeypatch):
    real = jobs.shutil.copyfile

    def bad_copy(a, b):
        real(a, b)
        if str(b).endswith(".mp4.part"):
            Path(b).write_bytes(b"truncated")
    monkeypatch.setattr(jobs.shutil, "copyfile", bad_copy)
    with pytest.raises(SystemExit, match="VERIFY FAILED"):
        jobs.deliver(rendered, tmp_path / "out")
    j = jobs.current_job()
    assert j.state == "rendered" and not j.verified_deliveries()
    with pytest.raises(SystemExit):
        jobs.confirm(j, j.id)


def test_deliver_into_the_job_is_refused(rendered):
    with pytest.raises(SystemExit, match="outside the job"):
        jobs.deliver(rendered, rendered.dir / "x")


def test_confirm_needs_the_exact_answer_and_a_reachable_verified_copy(rendered, tmp_path):
    rec = jobs.deliver(rendered, tmp_path / "out")
    j = jobs.current_job()
    with pytest.raises(SystemExit, match="not confirmed"):
        jobs.confirm(j, "yes")
    Path(rec["path"]).unlink()                               # the copy was moved away / drive unplugged
    with pytest.raises(SystemExit, match="no delivered copy"):
        jobs.confirm(jobs.current_job(), j.id)
    jobs.deliver(jobs.current_job(), tmp_path / "out")
    assert jobs.confirm(jobs.current_job(), j.id).state == "confirmed"


# ------------------------------------------------------------------ cleanup safety
def test_final_video_is_never_deleted_before_confirmation(rendered, tmp_path):
    with pytest.raises(SystemExit, match="only deleted after a verified delivery"):
        jobs.clean_job(rendered, "all", yes=True)
    jobs.deliver(rendered, tmp_path / "out")
    with pytest.raises(SystemExit, match="only deleted after"):
        jobs.clean_job(jobs.current_job(), "all", yes=True)
    assert jobs.current_job().final_video().exists()


def test_dry_run_deletes_nothing(rendered, tmp_path):
    jobs.deliver(rendered, tmp_path / "out")
    j = jobs.confirm(jobs.current_job(), rendered.id)
    before = tree_hash(j.dir)
    r = jobs.clean_job(j, "all", yes=False)
    assert r["dry_run"] and r["bytes"] > 0 and tree_hash(j.dir) == before


def test_confirmed_clean_deletes_only_this_job(rendered, tmp_path, source):
    dr = config.data_root()
    keep = jobs.keep(rendered.project / "images" / "a.png", "characters")
    lib = dr / "library" / "geo" / "map.geojson"
    lib.parent.mkdir(parents=True)
    lib.write_text("{}")
    model = dr / "models" / "m.bin"
    model.parent.mkdir(parents=True)
    model.write_bytes(b"w")
    protected_before = {p: tree_hash(p) for p in (dr / "keep", dr / "library", dr / "models", source)}
    rec = jobs.deliver(rendered, tmp_path / "out")
    j = jobs.confirm(jobs.current_job(), rendered.id)
    r = jobs.clean_job(j, "all", yes=True)
    assert not j.dir.exists() and r["bytes"] > 0 and not r["in_use"]
    assert {p: tree_hash(p) for p in protected_before} == protected_before
    assert keep.read_bytes() == b"img" and Path(rec["path"]).read_bytes() == b"FINAL-VIDEO"
    rep = json.loads((jobs.reports_root() / f"{rendered.id}.json").read_text())
    assert rep["state"] == "cleaned" and rep["deliveries"][0]["verified"] and "project.json" not in rep["scripts"]


def test_clean_refuses_while_a_job_process_runs(rendered, monkeypatch):
    monkeypatch.setattr(runtime, "job_running", lambda root=None: {"pid": 123, "what": "pipeline"})
    with pytest.raises(SystemExit, match="running"):
        jobs.clean_job(rendered, "work", yes=True)


@pytest.mark.skipif(sys.platform == "win32", reason="symlinks need admin rights on Windows")
def test_links_inside_a_job_are_not_followed(rendered, tmp_path):
    outside = tmp_path / "precious"
    outside.mkdir()
    (outside / "keep.txt").write_text("mine")
    os.symlink(outside, rendered.dir / "render" / "work", target_is_directory=True)
    r = jobs.clean_job(rendered, "work", yes=True)
    assert (outside / "keep.txt").read_text() == "mine" and r["refused"]


def test_file_in_use_is_skipped_not_forced(rendered, tmp_path, monkeypatch):
    jobs.deliver(rendered, tmp_path / "out")
    j = jobs.confirm(jobs.current_job(), rendered.id)
    locked = j.project / "images" / "a.png"
    real_unlink = Path.unlink

    def unlink(self, *a, **k):
        if self == locked:
            raise PermissionError(13, "The process cannot access the file because it is being used")
        return real_unlink(self, *a, **k)
    monkeypatch.setattr(Path, "unlink", unlink)
    r = jobs.clean_job(j, "all", yes=True)
    assert locked.exists() and any("a.png" in x for x in r["in_use"])
    assert not j.final_video().exists()


def test_work_clean_keeps_final_and_inputs(rendered):
    (rendered.project / "clips").mkdir()
    (rendered.project / "clips" / "c.mp4").write_bytes(b"c")
    jobs.clean_job(rendered, "work", yes=True)
    assert not (rendered.project / "clips").exists()
    assert rendered.final_video().exists() and (rendered.project / "images" / "a.png").exists()


# ------------------------------------------------------------------ reports / keep / legacy
def test_reports_keep_only_the_newest_20():
    r = jobs.reports_root()
    for i in range(25):
        for ext in (".json", ".md"):
            (r / f"20260101-0000{i:02d}-job{ext}").write_text("{}")
    (r / "notes.txt").write_text("mine")
    jobs.rotate_reports()
    left = sorted(p.stem for p in r.glob("*.json"))
    assert len(left) == 20 and left[0] == "20260101-000005-job" and (r / "notes.txt").exists()


def test_keep_never_overwrites(tmp_path):
    f = tmp_path / "karna_reference.png"
    f.write_bytes(b"1")
    a = jobs.keep(f, "characters")
    f.write_bytes(b"2")
    b = jobs.keep(f, "characters")
    assert a.read_bytes() == b"1" and b.read_bytes() == b"2" and a != b


def test_legacy_clean_only_lists(source, capsys):
    before = tree_hash(source)
    assert jobs.main_clean(["--legacy", "--yes"])
    assert tree_hash(source) == before and "NOT deleted" in capsys.readouterr().out


def test_pack_does_not_duplicate_the_video(tmp_path):
    from studio.publishing import pack
    pdir = tmp_path / "p"
    rdir = tmp_path / "r"
    (pdir / "subs").mkdir(parents=True)
    rdir.mkdir()
    (rdir / "s.mp4").write_bytes(b"v" * 1000)
    (pdir / "storyboard.json").write_text(json.dumps({"slug": "s", "language": "te", "format": "shorts"}))
    (pdir / "project.json").write_text(json.dumps({"output_dir": str(rdir)}))
    (pdir / "publish.json").write_text(json.dumps({"title": "t", "description": "d?", "instagram_caption": "c"}))
    p = pack.build(pdir / "storyboard.json")
    assert not (rdir / "publish" / "s.mp4").exists() and p["files"]["video"] == str(rdir / "s.mp4")
    assert p["sha256"]["video"] == hashlib.sha256(b"v" * 1000).hexdigest()


# ------------------------------------------------------------------ HyperFrames render history
def _hf_entry(root: Path, name: str, project_dir: Path) -> Path:
    e = root / "history" / name
    (e / "blobs").mkdir(parents=True)
    (e / "blobs" / "b").write_bytes(b"x" * 100)
    (e / "project.json").write_text(json.dumps({"dir": str(project_dir)}))
    return e


def test_job_cleanup_removes_only_this_jobs_hyperframes_history(source, monkeypatch, tmp_path):
    hf = tmp_path / "hfcache"
    monkeypatch.setenv("HYPERFRAMES_CACHE_DIR", str(hf))
    (hf / "chrome").mkdir(parents=True)
    (hf / "chrome" / "chrome.exe").write_bytes(b"browser")
    seen = {}

    def produce(pj, extra=None, log_path=None):
        seen["hf_root"] = os.environ.get("HKSTORIES_HF_BUILD_ROOT")
        cfg = json.loads(Path(pj).read_text())
        out = Path(cfg["output_dir"])
        _hf_entry(hf, "job-card", Path(seen["hf_root"]) / "title-card-youtube")
        (out / f"{cfg['slug']}.mp4").write_bytes(b"V")
        return {"status": "done"}
    monkeypatch.setattr(runtime, "produce_monitored", produce)
    other = _hf_entry(hf, "someone-elses", tmp_path / "my-own-hf-project")
    j = jobs.run(jobs.new_job("demo", from_dir=source))
    assert seen["hf_root"] == str(j.render / "work" / "hf") and "HKSTORIES_HF_BUILD_ROOT" not in os.environ
    assert not (hf / "history" / "job-card").exists()          # removed with the job's intermediates
    assert other.exists() and (hf / "chrome" / "chrome.exe").exists()


def test_manual_hf_history_clean_is_dry_run_and_scoped(monkeypatch, tmp_path):
    hf = tmp_path / "hfcache"
    monkeypatch.setenv("HYPERFRAMES_CACHE_DIR", str(hf))
    ours = _hf_entry(hf, "ours", REPO / "output" / ".hf" / "title-card-youtube")
    theirs = _hf_entry(hf, "theirs", tmp_path / "elsewhere")
    assert jobs.main_clean(["--hf-history"]) and ours.exists()
    jobs.main_clean(["--hf-history", "--yes"])
    assert not ours.exists() and theirs.exists()


def test_prune_only_named_entries(monkeypatch, tmp_path):
    hf = tmp_path / "hfcache"
    monkeypatch.setenv("HYPERFRAMES_CACHE_DIR", str(hf))
    old = _hf_entry(hf, "old", REPO / "output" / ".hf" / "title-card-youtube")
    new = _hf_entry(hf, "new", REPO / "output" / ".hf" / "title-card-youtube")
    jobs.prune_hf_history([REPO / "output" / ".hf"], yes=True, only={"new"})
    assert old.exists() and not new.exists()
