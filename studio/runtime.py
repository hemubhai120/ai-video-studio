"""Job runtime for small machines: one job at a time, memory monitoring, resumable
steps and safe cleanup. Used by `python -m studio all|resume|produce|clean|bench`.

  * One job at a time — a lock file in the data root (`.studio-job.lock`). A lock left
    by a crashed run (its process is gone) is detected and replaced.
  * Memory — before each step the available RAM is checked against the hardware
    profile's `min_available_gb_to_start`; while a step runs, the RAM of its whole
    process tree and the system's available RAM are sampled. Below
    `abort_available_gb` for `abort_after_seconds` the step is stopped (so Windows does
    not freeze swapping) and marked `aborted_low_memory`; `resume` continues later.
  * Recovery — every step's state is written to `<project>/jobs.json` (atomic write)
    with timings, peak RAM and a log file. `resume` skips steps already done for the
    same storyboard + claims; if those inputs changed, all steps run again (each step
    reuses its own cached outputs, so this is cheap).
  * Cleanup — only render `work/` folders inside the data root or output/, and the
    pipeline's own temp folders (studio_*, studio_cc_*) older than a set age. Dry run
    unless `--yes`; symlinks are never followed; nothing runs while a job holds the lock.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import psutil

from studio import config

STEPS = ["check", "images", "build", "render", "qc", "pack"]
LOCK_NAME = ".studio-job.lock"
TMP_PREFIXES = ("studio_cc_", "studio_")
GB = 1024 ** 3
# Child processes write their output to log files; on Windows Python would otherwise use
# the ANSI code page (cp1252) there and fail on Telugu text.
UTF8_ENV = {"PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def available_gb() -> float:
    return psutil.virtual_memory().available / GB


def wait_for_memory(need_gb: float, wait_s: float = 60, poll_s: float = 2.0) -> tuple[bool, float]:
    """Wait up to wait_s for at least need_gb of free RAM (Windows needs a moment to give
    memory back after a heavy step). Returns (ok, available_gb). Never starts anything."""
    deadline = time.time() + max(0.0, wait_s)
    av = available_gb()
    while av < need_gb and time.time() < deadline:
        time.sleep(poll_s)
        av = available_gb()
    return av >= need_gb, av


def _mem_cfg() -> dict:
    m = {"min_available_gb_to_start": 0, "warn_available_gb": 0, "abort_available_gb": 0,
         "abort_after_seconds": 10, "sample_seconds": 1.0}
    m.update(config.profile().get("memory") or {})
    return m


# --------------------------------------------------------------------------- lock
class JobLock:
    """Exclusive job lock in the data root. Stale locks (dead pid) are replaced."""

    def __init__(self, what: str, root: Path | None = None):
        self.path = (root or config.data_root()) / LOCK_NAME
        self.what = what

    def holder(self) -> dict | None:
        try:
            info = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        pid = int(info.get("pid", -1))
        if pid > 0 and psutil.pid_exists(pid) and pid != os.getpid():
            try:
                if abs(psutil.Process(pid).create_time() - float(info.get("create_time", 0))) < 2:
                    return info
            except psutil.Error:
                pass
        return None  # stale

    def __enter__(self) -> "JobLock":
        for _ in range(2):
            try:
                fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except FileExistsError:
                h = self.holder()
                if h:
                    raise SystemExit(f"[job] another job is running: {h.get('what')} (pid {h.get('pid')}, "
                                     f"since {h.get('started')}). One job at a time — wait for it to finish.")
                print(f"[job] removing stale lock {self.path}")
                self.path.unlink(missing_ok=True)
                continue
            info = {"pid": os.getpid(), "create_time": psutil.Process().create_time(),
                    "what": self.what, "started": _now()}
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(info, f)
            return self
        raise SystemExit(f"[job] could not take the job lock {self.path}")

    def __exit__(self, *exc) -> None:
        self.path.unlink(missing_ok=True)


def job_running(root: Path | None = None) -> dict | None:
    lk = JobLock("probe", root)
    return lk.holder() if lk.path.exists() else None


# --------------------------------------------------------------------------- monitor
def _tree_rss(proc: psutil.Process) -> int:
    total = 0
    try:
        procs = [proc, *proc.children(recursive=True)]
    except psutil.Error:
        return 0
    for p in procs:
        try:
            total += p.memory_info().rss
        except psutil.Error:
            pass
    return total


def _kill_tree(proc: psutil.Process) -> None:
    try:
        kids = proc.children(recursive=True)
    except psutil.Error:
        kids = []
    for p in [*kids, proc]:
        try:
            p.terminate()
        except psutil.Error:
            pass
    _, alive = psutil.wait_procs([*kids, proc], timeout=5)
    for p in alive:
        try:
            p.kill()
        except psutil.Error:
            pass


def run_monitored(cmd: list[str], log_path: Path, env: dict | None = None, cwd: Path | None = None) -> dict:
    """Run cmd with stdout+stderr to log_path while sampling memory. Returns a result
    dict: status (done | failed | aborted_low_memory), rc, wall_s, peak_rss_gb,
    min_available_gb, low_memory_warning."""
    m = _mem_cfg()
    log_path.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    peak, min_avail, warned, low_since, aborted = 0, available_gb(), False, None, False
    with open(log_path, "w", encoding="utf-8", errors="replace") as logf:
        popen = subprocess.Popen([str(c) for c in cmd], stdout=logf, stderr=subprocess.STDOUT,
                                 env={**os.environ, **UTF8_ENV, **(env or {})}, cwd=cwd)
        proc = psutil.Process(popen.pid)
        while popen.poll() is None:
            peak = max(peak, _tree_rss(proc))
            av = available_gb()
            min_avail = min(min_avail, av)
            if m["warn_available_gb"] and av < m["warn_available_gb"] and not warned:
                warned = True
                print(f"[job] warning: only {av:.2f} GB RAM available (close other apps)", flush=True)
            if m["abort_available_gb"] and av < m["abort_available_gb"]:
                low_since = low_since or time.time()
                if time.time() - low_since >= m["abort_after_seconds"]:
                    print(f"[job] available RAM below {m['abort_available_gb']} GB for "
                          f"{m['abort_after_seconds']} s — stopping this step; run `resume` later", flush=True)
                    _kill_tree(proc)
                    aborted = True
                    break
            else:
                low_since = None
            time.sleep(m["sample_seconds"])
        rc = popen.wait()
    status = "aborted_low_memory" if aborted else ("done" if rc == 0 else "failed")
    return {"status": status, "rc": rc, "wall_s": round(time.time() - t0, 1), "peak_rss_gb": round(peak / GB, 2),
            "min_available_gb": round(min_avail, 2), "low_memory_warning": warned, "log": str(log_path)}


# --------------------------------------------------------------------------- job state
def _write_json_atomic(path: Path, data: dict) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def inputs_hash(sb_path: Path) -> str:
    h = hashlib.sha256()
    for f in (sb_path, sb_path.parent / "claims.json"):
        if f.exists():
            h.update(f.read_bytes())
    return h.hexdigest()


def load_state(sb_path: Path) -> dict:
    f = sb_path.parent / "jobs.json"
    if f.exists():
        try:
            return json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            pass
    return {}


def _step_cmd(step: str, sb_path: Path) -> list[str]:
    return [sys.executable, "-m", "studio", step, str(sb_path)]


def run_pipeline(sb_path: Path, resume: bool = True, from_step: str | None = None,
                 steps: list[str] | None = None, step_cmd=_step_cmd) -> dict:
    """Run the Mode 2 steps with state in <project>/jobs.json (see module doc)."""
    steps = steps or STEPS
    if from_step and from_step not in steps:
        raise SystemExit(f"unknown step '{from_step}' (steps: {', '.join(steps)})")
    sb_path = Path(sb_path).resolve()
    state_f = sb_path.parent / "jobs.json"
    prof = config.profile()
    m = _mem_cfg()
    with JobLock(f"pipeline {sb_path.parent.name}"):
        state = load_state(sb_path) if resume else {}
        h = inputs_hash(sb_path)
        if state and state.get("inputs_sha256") != h:
            print("[job] storyboard/claims changed since the last run — running all steps again")
            state = {}
        state.setdefault("steps", {})
        state.update({"inputs_sha256": h, "profile": prof.get("name", "default"), "updated": _now()})
        env = {"HKSTORIES_PROFILE": prof["name"]} if prof.get("name") else {}
        forced = steps.index(from_step) if from_step else len(steps)
        for i, step in enumerate(steps):
            st = state["steps"].get(step, {})
            if st.get("status") == "done" and i < forced:
                print(f"[job] {step}: done earlier, skip")
                continue
            av = available_gb()
            if av < m["min_available_gb_to_start"]:
                state["steps"][step] = {"status": "waiting_for_memory", "available_gb": round(av, 2), "at": _now()}
                _write_json_atomic(state_f, state)
                raise SystemExit(f"[job] {step}: only {av:.2f} GB RAM available, profile needs "
                                 f"{m['min_available_gb_to_start']} GB to start — close other apps, then `resume`")
            state["steps"][step] = {"status": "running", "started": _now()}
            _write_json_atomic(state_f, state)
            print(f"[job] {step}: running (log: logs/{step}.log)", flush=True)
            r = run_monitored(step_cmd(step, sb_path), sb_path.parent / "logs" / f"{step}.log", env=env,
                              cwd=config.REPO)
            state["steps"][step] = {**state["steps"][step], **r, "finished": _now()}
            _write_json_atomic(state_f, state)
            print(f"[job] {step}: {r['status']} in {r['wall_s']} s, peak {r['peak_rss_gb']} GB, "
                  f"min available {r['min_available_gb']} GB", flush=True)
            if r["status"] != "done":
                tail = Path(r["log"]).read_text(encoding="utf-8", errors="replace").splitlines()[-15:]
                print("\n".join("    " + t for t in tail))
                raise SystemExit(f"[job] stopped at '{step}' ({r['status']}). Fix the cause, then: "
                                 f"python -m studio resume {sb_path}")
        state["completed"] = _now()
        _write_json_atomic(state_f, state)
        return state


def produce_monitored(project_json: Path, extra: list[str] | None = None, log_path: Path | None = None) -> dict:
    """Phase 1 scripts/produce.py under the lock + memory monitor (any project.json).
    The log goes to <data root>/logs/, never into the project folder (which may be in git)."""
    project_json = Path(project_json).resolve()
    prof = config.profile()
    env = {"HKSTORIES_PROFILE": prof["name"]} if prof.get("name") else {}
    with JobLock(f"produce {project_json.parent.name}"):
        r = run_monitored([sys.executable, str(config.REPO / "scripts" / "produce.py"), str(project_json),
                           *(extra or [])], log_path or config.sub("logs") / f"produce_{project_json.parent.name}.log",
                          env=env, cwd=config.REPO)
    print(f"[job] produce: {r['status']} in {r['wall_s']} s, peak {r['peak_rss_gb']} GB (log: {r['log']})")
    return r


# --------------------------------------------------------------------------- cleanup
def _inside(p: Path, roots: list[Path]) -> bool:
    rp = p.resolve()
    return any(rp == r or r in rp.parents for r in roots)


def _size(p: Path) -> int:
    total = 0
    for dp, _, files in os.walk(p, followlinks=False):
        for f in files:
            fp = Path(dp) / f
            if not fp.is_symlink():
                try:
                    total += fp.stat().st_size
                except OSError:
                    pass
    return total


def _remove(p: Path) -> None:
    if p.is_symlink() or p.is_file():
        p.unlink()
    else:
        shutil.rmtree(p)  # rmtree does not follow symlinks inside the tree


def clean(targets: list[Path], yes: bool, roots: list[Path]) -> dict:
    """Delete the given paths if they are inside one of roots. Dry run unless yes."""
    if job_running():
        raise SystemExit("[clean] a job is running — not cleaning now")
    done, skipped, freed = [], [], 0
    for t in targets:
        if not t.exists() and not t.is_symlink():
            continue
        if t.is_symlink() or not _inside(t, roots):
            skipped.append(str(t))
            continue
        size = _size(t) if t.is_dir() else t.stat().st_size
        freed += size
        if yes:
            _remove(t)
        done.append(f"{t} ({size / 1e6:.1f} MB)")
    verb = "deleted" if yes else "would delete (dry run, add --yes)"
    for d in done:
        print(f"[clean] {verb}: {d}")
    for s in skipped:
        print(f"[clean] refused (outside the data root/output, or a symlink): {s}")
    print(f"[clean] {'freed' if yes else 'would free'} {freed / 1e6:.1f} MB")
    return {"deleted" if yes else "would_delete": done, "refused": skipped, "bytes": freed}


def project_work_dirs(sb_or_project: Path) -> list[Path]:
    p = Path(sb_or_project).resolve()
    pj = p if p.name == "project.json" else p.parent / "project.json"
    out: list[Path] = []
    if pj.exists():
        cfg = json.loads(pj.read_text(encoding="utf-8"))
        od = cfg.get("output_dir") or f"output/{cfg.get('slug') or pj.parent.name}"
        out.append((config.REPO / od).resolve() / "work")
    return out


def clean_roots() -> list[Path]:
    return [config.data_root().resolve(), (config.REPO / "output").resolve()]


def stale_tmp_dirs(max_age_hours: float | None = None, tmp: Path | None = None) -> list[Path]:
    if max_age_hours is None:
        max_age_hours = float((config.profile().get("cleanup") or {}).get("tmp_max_age_hours", 24))
    tmp = Path(tmp or tempfile.gettempdir())
    cutoff = time.time() - max_age_hours * 3600
    out = []
    for p in tmp.iterdir():
        if p.is_dir() and not p.is_symlink() and p.name.startswith(TMP_PREFIXES):
            try:
                if p.stat().st_mtime < cutoff:
                    out.append(p)
            except OSError:
                pass
    return out
