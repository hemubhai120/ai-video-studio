"""Part A: validation is step-by-step, honest about skipped/aborted steps, checks free RAM
first, never continues after a problem, and the unit tests do not depend on this machine."""
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

from lib import studio as lib  # noqa: E402
from studio import bench, config, runtime, validate  # noqa: E402


# ------------------------------------------------------------- isolation (the laptop failure)
def test_tests_ignore_the_machines_studio_local_json(tmp_path, monkeypatch):
    (tmp_path / "studio.local.json").write_text('{"profile": "hp-15s-du3563tu"}', encoding="utf-8")
    monkeypatch.setattr(lib, "ROOT", tmp_path)
    monkeypatch.setattr(lib, "_PROFILE_CACHE", None)
    assert config.profile() == {}          # conftest sets HKSTORIES_PROFILE=none
    assert "data_root" in str(config.data_root())  # a temp data root, never the real one


def _sb(tmp_path: Path) -> Path:
    d = tmp_path / "proj"
    d.mkdir()
    (d / "storyboard.json").write_text('{"slug": "t"}', encoding="utf-8")
    (d / "claims.json").write_text("{}", encoding="utf-8")
    return d / "storyboard.json"


def _ok_step(step, sb):
    return [sys.executable, "-c", "pass"]


def test_pipeline_tests_pass_with_little_free_ram(tmp_path, monkeypatch):
    """Regression: on the 8 GB laptop these pipeline tests failed with
    'only X GB RAM available, profile needs 2.5 GB' because they read the laptop profile."""
    monkeypatch.setattr(runtime, "available_gb", lambda: 0.3)
    st = runtime.run_pipeline(_sb(tmp_path), resume=False, steps=["check", "build"], step_cmd=_ok_step)
    assert st["steps"]["build"]["status"] == "done"


def test_laptop_profile_still_refuses_to_start_with_little_free_ram(tmp_path, monkeypatch):
    monkeypatch.setenv("HKSTORIES_PROFILE", "hp-15s-du3563tu")
    monkeypatch.setattr(lib, "_PROFILE_CACHE", None)
    monkeypatch.setattr(runtime, "available_gb", lambda: 0.3)
    with pytest.raises(SystemExit, match="only 0.30 GB RAM available"):
        runtime.run_pipeline(_sb(tmp_path), resume=False, steps=["check"], step_cmd=_ok_step)


def test_wait_for_memory(monkeypatch):
    vals = iter([0.5, 1.0, 3.0])
    monkeypatch.setattr(runtime, "available_gb", lambda: next(vals))
    assert runtime.wait_for_memory(2.5, wait_s=5, poll_s=0) == (True, 3.0)
    monkeypatch.setattr(runtime, "available_gb", lambda: 0.4)
    assert runtime.wait_for_memory(2.5, wait_s=0) == (False, 0.4)


# ------------------------------------------------------------- verdicts
def test_verdict_rules():
    done = {s: "done" for s in validate.STEPS}
    assert validate.verdict(done) == "PASSED"
    assert validate.verdict({**done, "bench": "aborted_low_memory"}) == "INCOMPLETE"
    assert validate.verdict({**done, "sample": "not_run_insufficient_ram"}) == "INCOMPLETE"
    assert validate.verdict({"unit": "done"}) == "INCOMPLETE"          # other steps not requested
    assert validate.verdict({**done, "unit": "failed"}) == "FAILED"


def test_parse_steps_accepts_old_names_and_keeps_order():
    assert validate.parse_steps("sample,unit_tests,env") == ["env", "unit", "sample"]
    with pytest.raises(SystemExit):
        validate.parse_steps("everything")


@pytest.fixture
def fake_steps(monkeypatch):
    calls = []

    def fake(step, out_dir, env):
        calls.append(step)
        return {"status": fake.results.get(step, "done"), "wall_s": 1.0}
    fake.results = {}
    monkeypatch.setattr(validate, "_run_step", fake)
    monkeypatch.setattr(validate.bench, "machine_info", lambda: {"cpu": "test"})
    monkeypatch.setattr(validate, "context", lambda: {"commit": "abc1234", "branch": "b", "profile": "default",
                                                      "machine_id": "m1"})
    return fake, calls


def _report():
    f = sorted(config.sub("validation").glob("validation_*.json"))[-1]
    return json.loads(f.read_text(encoding="utf-8"))


def test_all_steps_done_is_passed(fake_steps):
    fake, calls = fake_steps
    assert validate.run() == 0 and calls == validate.STEPS and _report()["verdict"] == "PASSED"


def test_single_step_run_is_never_passed(fake_steps):
    fake, calls = fake_steps
    assert validate.run(["unit"]) == 2 and calls == ["unit"]
    r = _report()
    assert r["verdict"] == "INCOMPLETE" and r["steps"]["unit"]["status"] == "done"
    assert "PASSED requires all five steps" in next(config.sub("validation").glob("validation_*.md")).read_text(
        encoding="utf-8")


def test_stops_after_failed_step_and_does_not_continue(fake_steps):
    fake, calls = fake_steps
    fake.results = {"unit": "failed"}
    assert validate.run() == 1
    assert calls == ["env", "unit"]
    r = _report()
    assert r["verdict"] == "FAILED" and r["stopped_by"] == ["unit", "failed"]
    assert [r["steps"][s]["status"] for s in ("bench", "selftest", "sample")] == ["not_run"] * 3


def test_aborted_step_stops_the_run_and_is_incomplete(fake_steps):
    fake, calls = fake_steps
    fake.results = {"bench": "aborted_low_memory"}
    assert validate.run() == 2 and calls == ["env", "unit", "bench"]
    assert _report()["verdict"] == "INCOMPLETE"


def test_step_not_started_without_enough_free_ram(fake_steps, monkeypatch):
    fake, calls = fake_steps
    monkeypatch.setattr(validate, "needs_gb", lambda step: 2.5 if step == "bench" else 0)
    monkeypatch.setattr(runtime, "wait_for_memory", lambda need, wait_s: (False, 1.1))
    assert validate.run() == 2
    assert calls == ["env", "unit"]                       # bench NOT started, nothing after it
    r = _report()
    assert r["steps"]["bench"]["status"] == "not_run_insufficient_ram"
    assert r["steps"]["bench"]["available_gb"] == 1.1 and r["steps"]["selftest"]["status"] == "not_run"


def test_laptop_profile_ram_needs():
    prof = json.loads((REPO / "config" / "profiles" / "hp-15s-du3563tu.json").read_text(encoding="utf-8"))
    v = prof["validation"]["min_available_gb"]
    assert v["unit"] < v["bench"] == v["selftest"] == v["sample"] == 2.5


def test_status_combines_separate_runs(fake_steps, monkeypatch):
    fake, calls = fake_steps
    for s in validate.STEPS:            # five separate one-step runs
        validate.run([s])
    assert validate.status() == 0
    # a newer commit makes the old results stale -> not PASSED
    monkeypatch.setattr(validate, "context", lambda: {"commit": "def5678", "branch": "b", "profile": "default",
                                                      "machine_id": "m1"})
    assert validate.status() == 2


def test_status_failed_when_latest_step_failed(fake_steps):
    fake, calls = fake_steps
    for s in validate.STEPS:
        validate.run([s])
    fake.results = {"sample": "failed"}
    validate.run(["sample"])
    assert validate.status() == 1


# ------------------------------------------------------------- bench stops at the first problem
def test_bench_stops_after_first_failed_job(monkeypatch):
    seen = []

    def fake_run(cmd, log, env=None, cwd=None):
        seen.append(log.stem)
        return {"status": "aborted_low_memory", "rc": -1, "wall_s": 1.0, "peak_rss_gb": 0.1,
                "min_available_gb": 0.5, "low_memory_warning": True, "log": str(log)}
    monkeypatch.setattr(bench.runtime, "run_monitored", fake_run)
    monkeypatch.setattr(bench, "machine_info", lambda: {"profile": "default"})
    with pytest.raises(SystemExit, match="INCOMPLETE"):
        bench.run()
    assert len(seen) == 1
    rep = json.loads(sorted(config.sub("bench").glob("bench_*.json"))[-1].read_text(encoding="utf-8"))
    assert [r["status"] for r in rep["results"].values()][1:] == ["not_run"] * (len(rep["results"]) - 1)


def test_bench_step_reports_insufficient_ram_not_failure(monkeypatch):
    def fake_monitored(cmd, log, env=None, cwd=None):
        rep = {"results": {"phase1_sample_10s": {"status": "not_run_insufficient_ram"},
                           "kenburns": {"status": "not_run"}}}
        (config.sub("bench") / "bench_default_x.json").write_text(json.dumps(rep), encoding="utf-8")
        return {"status": "failed", "rc": 1, "wall_s": 60.0, "log": str(log)}
    monkeypatch.setattr(validate.runtime, "run_monitored", fake_monitored)
    r = validate._run_step("bench", config.sub("v"), {})
    assert r["status"] == "not_run_insufficient_ram" and "not_run_insufficient_ram" in r["summary"]
