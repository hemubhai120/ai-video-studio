"""Tests for hardware profiles, the job runtime (lock, memory monitor, resume, clean)
and the Natural Earth manifest. Run: python3 -m pytest -q tests/test_runtime.py"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

from lib import studio as lib  # noqa: E402
from studio import geo, runtime  # noqa: E402


@pytest.fixture
def data_root(tmp_path, monkeypatch):
    monkeypatch.setenv("HKSTORIES_DATA", str(tmp_path / "data"))
    return tmp_path / "data"


@pytest.fixture
def laptop(monkeypatch):
    monkeypatch.setenv("HKSTORIES_PROFILE", "hp-15s-du3563tu")
    monkeypatch.setattr(lib, "_PROFILE_CACHE", None)
    yield lib.hardware_profile()
    monkeypatch.setattr(lib, "_PROFILE_CACHE", None)


@pytest.fixture
def no_profile(monkeypatch):
    monkeypatch.delenv("HKSTORIES_PROFILE", raising=False)
    monkeypatch.setattr(lib, "ROOT", REPO / "tests")  # no studio.local.json there
    monkeypatch.setattr(lib, "_PROFILE_CACHE", None)
    yield
    monkeypatch.setattr(lib, "_PROFILE_CACHE", None)


# ---------------------------------------------------------------- profiles
def test_profiles_are_valid_json_with_required_keys():
    for f in (REPO / "config" / "profiles").glob("*.json"):
        p = json.loads(f.read_text(encoding="utf-8"))
        assert p["name"] == f.stem
        for k in ("max_concurrent_jobs", "ffmpeg_threads", "hyperframes_workers", "memory", "local_image_generation"):
            assert k in p, (f.name, k)
        assert p["max_concurrent_jobs"] == 1


def test_laptop_profile_values(laptop):
    assert laptop["hardware"]["ram_gb"] == 8
    assert laptop["ffmpeg_threads"] <= 4 and laptop["hyperframes_workers"] == 1
    assert laptop["local_image_generation"] is False
    assert "PROVISIONAL" in laptop["status"]


def test_no_profile_leaves_ffmpeg_commands_unchanged(no_profile):
    cmd = ["ffmpeg", "-i", "a.mp4", "-c:v", "libx264", "out.mp4"]
    assert lib.ffmpeg_thread_args(cmd) == cmd
    assert lib.cap_whisper_model("medium") == "medium"


def test_laptop_profile_limits_ffmpeg_threads(laptop):
    out = lib.ffmpeg_thread_args(["ffmpeg", "-i", "a.mp4", "-c:v", "libx264", "out.mp4"])
    assert out[:5] == ["ffmpeg", "-filter_threads", "2", "-filter_complex_threads", "2"]
    assert out[-3:] == ["-threads", "4", "out.mp4"]
    assert lib.ffmpeg_thread_args(["ffprobe", "x"]) == ["ffprobe", "x"]


def test_laptop_profile_caps_whisper(laptop):
    assert lib.cap_whisper_model("large-v3") == "small"
    assert lib.cap_whisper_model("base") == "base"


def test_unknown_profile_is_an_error(monkeypatch):
    monkeypatch.setenv("HKSTORIES_PROFILE", "no-such-machine")
    monkeypatch.setattr(lib, "_PROFILE_CACHE", None)
    with pytest.raises(SystemExit):
        lib.hardware_profile()
    monkeypatch.setattr(lib, "_PROFILE_CACHE", None)


# ---------------------------------------------------------------- lock
def test_lock_is_exclusive_and_released(data_root):
    with runtime.JobLock("first"):
        assert runtime.job_running() is None  # held by this process: not "another" job
        child = subprocess.run([sys.executable, "-c",
                                "import sys; sys.path.insert(0, sys.argv[1]); from studio import runtime\n"
                                "with runtime.JobLock('second'): pass", str(REPO)],
                               capture_output=True, text=True, env={**os.environ})
        assert child.returncode != 0 and "another job is running" in child.stderr
    assert not (data_root / runtime.LOCK_NAME).exists()


def test_stale_lock_is_replaced(data_root):
    data_root.mkdir(parents=True, exist_ok=True)
    (data_root / runtime.LOCK_NAME).write_text(json.dumps({"pid": 999999, "create_time": 1, "what": "crashed"}))
    with runtime.JobLock("new"):
        assert json.loads((data_root / runtime.LOCK_NAME).read_text())["what"] == "new"


# ---------------------------------------------------------------- monitor
def test_run_monitored_records_success_and_failure(tmp_path):
    ok = runtime.run_monitored([sys.executable, "-c", "x = bytearray(50_000_000); print('hi')"], tmp_path / "ok.log")
    assert ok["status"] == "done" and ok["rc"] == 0 and "hi" in (tmp_path / "ok.log").read_text()
    bad = runtime.run_monitored([sys.executable, "-c", "raise SystemExit(3)"], tmp_path / "bad.log")
    assert bad["status"] == "failed" and bad["rc"] == 3


def test_run_monitored_stops_step_on_low_memory(tmp_path, monkeypatch):
    monkeypatch.setattr(runtime, "_mem_cfg", lambda: {"min_available_gb_to_start": 0, "warn_available_gb": 1e9,
                                                      "abort_available_gb": 1e9, "abort_after_seconds": 0.3,
                                                      "sample_seconds": 0.1})
    t0 = time.time()
    r = runtime.run_monitored([sys.executable, "-c", "import time; time.sleep(30)"], tmp_path / "x.log")
    assert r["status"] == "aborted_low_memory" and time.time() - t0 < 15 and r["low_memory_warning"]


# ---------------------------------------------------------------- resume
def _project(tmp_path: Path) -> Path:
    p = tmp_path / "proj"
    p.mkdir()
    (p / "storyboard.json").write_text(json.dumps({"slug": "t", "scenes": []}))
    (p / "claims.json").write_text("{}")
    return p / "storyboard.json"


def _fake_steps(marker: Path, fail_at: str | None):
    def step_cmd(step, sb):
        code = f"open(r'{marker}', 'a').write('{step}\\n')"
        if step == fail_at:
            code += "; raise SystemExit(1)"
        return [sys.executable, "-c", code]
    return step_cmd


def test_pipeline_resumes_from_failed_step(data_root, tmp_path):
    sb, marker = _project(tmp_path), tmp_path / "ran.txt"
    with pytest.raises(SystemExit):
        runtime.run_pipeline(sb, resume=False, step_cmd=_fake_steps(marker, "render"))
    st = json.loads((sb.parent / "jobs.json").read_text())
    assert st["steps"]["build"]["status"] == "done" and st["steps"]["render"]["status"] == "failed"
    marker.write_text("")
    runtime.run_pipeline(sb, resume=True, step_cmd=_fake_steps(marker, None))
    assert marker.read_text().split() == ["render", "qc", "pack"]  # earlier steps not repeated
    assert "completed" in json.loads((sb.parent / "jobs.json").read_text())


def test_pipeline_reruns_everything_when_storyboard_changes(data_root, tmp_path):
    sb, marker = _project(tmp_path), tmp_path / "ran.txt"
    runtime.run_pipeline(sb, resume=False, step_cmd=_fake_steps(marker, None))
    sb.write_text(json.dumps({"slug": "t", "scenes": [{"id": "s01"}]}))
    marker.write_text("")
    runtime.run_pipeline(sb, resume=True, step_cmd=_fake_steps(marker, None))
    assert marker.read_text().split() == runtime.STEPS


def test_pipeline_waits_when_not_enough_memory(data_root, tmp_path, monkeypatch):
    sb = _project(tmp_path)
    monkeypatch.setattr(runtime, "_mem_cfg", lambda: {"min_available_gb_to_start": 1e9, "warn_available_gb": 0,
                                                      "abort_available_gb": 0, "abort_after_seconds": 10,
                                                      "sample_seconds": 0.1})
    with pytest.raises(SystemExit, match="RAM available"):
        runtime.run_pipeline(sb, resume=False, step_cmd=_fake_steps(tmp_path / "m", None))
    assert json.loads((sb.parent / "jobs.json").read_text())["steps"]["check"]["status"] == "waiting_for_memory"


# ---------------------------------------------------------------- clean
def test_clean_is_dry_run_by_default_and_refuses_outside_roots(tmp_path, data_root):
    root = tmp_path / "root"
    work = root / "renders" / "x" / "work"
    work.mkdir(parents=True)
    (work / "a.mp4").write_bytes(b"0" * 1000)
    outside = tmp_path / "precious"
    outside.mkdir()
    (outside / "keep.txt").write_text("keep")
    link = root / "renders" / "y-work-link"
    try:
        link.symlink_to(outside, target_is_directory=True)
        targets = [work, outside, link]
    except OSError:  # Windows without Developer Mode cannot create symlinks
        targets = [work, outside]

    r = runtime.clean(targets, yes=False, roots=[root.resolve()])
    assert work.exists() and len(r["would_delete"]) == 1 and len(r["refused"]) == len(targets) - 1
    runtime.clean(targets, yes=True, roots=[root.resolve()])
    assert not work.exists() and (outside / "keep.txt").exists()
    if link in targets:
        assert link.is_symlink()


def test_stale_tmp_dirs_only_matches_own_prefixes_and_age(tmp_path):
    old, new, other = tmp_path / "studio_abc", tmp_path / "studio_cc_new", tmp_path / "someone_else"
    for d in (old, new, other):
        d.mkdir()
    past = time.time() - 48 * 3600
    os.utime(old, (past, past))
    os.utime(other, (past, past))
    assert runtime.stale_tmp_dirs(24, tmp_path) == [old]


# ---------------------------------------------------------------- geo
def test_natural_earth_manifest_is_pinned_and_public_domain():
    m = geo.manifest()
    assert "v5.1.2" in m["base_url"] and "Public domain" in m["licence"]
    names = {f["name"] for f in m["files"]}
    assert "ne_10m_admin_0_countries_ind.geojson" in names  # India point of view
    for f in m["files"]:
        assert len(f["sha256"]) == 64 and f["bytes"] > 0


def test_geo_verify_detects_missing_and_bad_files(tmp_path):
    m = geo.manifest()
    first = m["files"][0]
    (tmp_path / first["name"]).write_bytes(b"not the real file")
    res = {r["name"]: r for r in geo.verify(tmp_path)}
    assert res[first["name"]]["present"] and not res[first["name"]]["ok"]
    assert not res[m["files"][1]["name"]]["present"]


def test_ffmpeg_accepts_injected_thread_options(laptop, tmp_path):
    """Real encode through Phase 1's run() with the laptop profile's thread limits."""
    out = tmp_path / "t.mp4"
    lib.run(["ffmpeg", "-f", "lavfi", "-i", "testsrc2=s=320x240:r=30:d=1", "-vf", "scale=160:120",
             "-c:v", "libx264", "-preset", "veryfast", str(out)])
    assert lib.duration(out) > 0.9


def test_produce_log_goes_to_data_root_not_project(data_root, tmp_path, monkeypatch):
    proj = tmp_path / "repo_project"
    proj.mkdir()
    (proj / "project.json").write_text("{}")
    seen = {}
    monkeypatch.setattr(runtime, "run_monitored", lambda cmd, log, env=None, cwd=None: seen.update(log=log) or
                        {"status": "done", "wall_s": 0, "peak_rss_gb": 0, "log": str(log)})
    runtime.produce_monitored(proj / "project.json")
    assert data_root.resolve() in Path(seen["log"]).resolve().parents and not (proj / "logs").exists()


# ---------------------------------------------------------------- Windows portability
def test_subtitle_burn_with_special_characters_in_path(tmp_path):
    """Phase 1 subs_filter must survive ':' (every Windows drive letter), ',', '[', ']', ';', ' and spaces."""
    name = "dir, [x]; it's" + ("" if sys.platform == "win32" else " a:b")
    d = tmp_path / name
    d.mkdir()
    srt = d / "t.srt"
    srt.write_text("1\n00:00:00,000 --> 00:00:01,000\nపరీక్ష\n", encoding="utf-8")
    out = d / "o.mp4"
    lib.run(["ffmpeg", "-f", "lavfi", "-i", "color=s=320x240:d=1", "-vf", lib.subs_filter(srt),
             "-frames:v", "1", str(out)])
    assert out.exists() and out.stat().st_size > 0


def test_escape_uses_forward_slashes_and_two_levels():
    esc = lib.ass_escape_path(Path("/x/a:b/c,d.ass"))
    # ':' -> \: (option level) -> \\: (graph level escapes that backslash); ',' needs only the graph level
    assert esc.endswith(r"/x/a\\:b/c\,d.ass"), esc


def test_ass_escape_two_levels_exact():
    # Windows drive colon, space, comma, apostrophe, brackets, semicolon, forward slashes
    assert lib.ass_escape("C:/Users/A B/data/x,y'z [1];.ass") == \
        r"C\\:/Users/A B/data/x\,y\\\'z \[1\]\;.ass"
    assert lib.ass_escape("/x/a:b/c,d.ass") == r"/x/a\\:b/c\,d.ass"


@pytest.mark.skipif(os.name == "nt", reason="POSIX absolute path")
def test_escape_posix_absolute_path_exact():
    assert lib.ass_escape_path(Path("/x/a:b/c,d.ass")) == r"/x/a\\:b/c\,d.ass"
    assert lib.ffmpeg_abs_path("/x/a:b/../c,d.ass") == "/x/c,d.ass"


def test_windows_branch_keeps_every_segment():
    """Regression (Windows validation on 5a4fee2): resolve() lost '/x/' because ntpath.join
    treats the segment 'a:b' as a drive. The Windows branch must keep every segment."""
    import ntpath
    rooted = lib.ffmpeg_abs_path("/x/a:b/c,d.ass", windows=True, pathmod=ntpath)
    assert rooted.endswith("/x/a:b/c,d.ass"), rooted            # Windows adds the current drive (C:)
    assert lib.ass_escape(rooted).endswith(r"/x/a\\:b/c\,d.ass")


def test_windows_drive_paths():
    import ntpath
    p = r"C:\Users\A B\HKstories-data-test\jobs\x,y.ass"
    assert lib.ffmpeg_abs_path(p, windows=True, pathmod=ntpath) == "C:/Users/A B/HKstories-data-test/jobs/x,y.ass"
    assert lib.ass_escape(lib.ffmpeg_abs_path(p, windows=True, pathmod=ntpath)) == \
        r"C\\:/Users/A B/HKstories-data-test/jobs/x\,y.ass"
    assert lib.ffmpeg_abs_path("D:/a/../b/s.ass", windows=True, pathmod=ntpath) == "D:/b/s.ass"


@pytest.mark.skipif(os.name != "nt", reason="real Windows paths")
def test_escape_real_windows_drive_path():
    drive = os.path.splitdrive(os.getcwd())[0]                  # e.g. "C:"
    assert lib.ass_escape_path(drive + r"\Users\A B\x,y.ass") == \
        drive[0] + r"\\:/Users/A B/x\,y.ass"
    assert lib.ass_escape_path(Path("/x/a:b/c,d.ass")) == drive[0] + r"\\:/x/a\\:b/c\,d.ass"


def test_local_config_with_utf8_bom_is_accepted(tmp_path, monkeypatch):
    """Windows PowerShell 5.1 / Notepad write UTF-8 with a BOM."""
    (tmp_path / "config" / "profiles").mkdir(parents=True)
    src = REPO / "config" / "profiles" / "hp-15s-du3563tu.json"
    (tmp_path / "config" / "profiles" / src.name).write_bytes(b"\xef\xbb\xbf" + src.read_bytes())
    (tmp_path / "studio.local.json").write_bytes(b'\xef\xbb\xbf{"profile": "hp-15s-du3563tu"}')
    monkeypatch.delenv("HKSTORIES_PROFILE", raising=False)
    monkeypatch.setattr(lib, "ROOT", tmp_path)
    monkeypatch.setattr(lib, "_PROFILE_CACHE", None)
    assert lib.hardware_profile()["name"] == "hp-15s-du3563tu"
    monkeypatch.setattr(lib, "_PROFILE_CACHE", None)


def test_child_processes_get_utf8_output(tmp_path):
    r = runtime.run_monitored([sys.executable, "-c", "print('తెలుగు')"], tmp_path / "u.log")
    assert r["status"] == "done" and "తెలుగు" in (tmp_path / "u.log").read_text(encoding="utf-8")
