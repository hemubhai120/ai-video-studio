"""Validate this machine, one step at a time, and write a report to send back.

  python -m studio validate                       all five steps, in order
  python -m studio validate --only unit           any subset: env,unit,bench,selftest,sample
  python -m studio validate status                combined verdict from the latest result of each step

Steps (never in parallel; each heavy step under the memory monitor):
  env       tool versions, FFmpeg features, Node >= 22.19, Telugu shaping (real render), fonts,
            HyperFrames + Chrome, Natural Earth checksums, Python packages, Git Bash, eSpeak NG
  unit      python -m pytest -q tests  (tests are isolated from this machine's profile and RAM)
  bench     python -m studio bench (3 jobs)
  selftest  bash scripts/test_studio.sh (Git Bash on Windows)
  sample    the 10 s sample rendered with the hardware profile into the data root

Rules:
  * Before each step the free RAM is checked against the profile ("validation" ->
    "min_available_gb"); if it stays too low the step is NOT run ("not_run_insufficient_ram").
  * The run stops at the first step that is failed, aborted or not run. Nothing is retried
    or continued automatically; later steps are reported as "not_run".
  * Verdict: PASSED only when all five steps finished "done" (in this run, or for `status`
    as the latest results on the same commit, profile and machine); FAILED when a step
    failed; otherwise INCOMPLETE. Exit code 0 / 1 / 2.

Writes <data root>/validation/validation_<time>.md/.json and one result file per step in
validation/steps/. Home-folder paths and the user name are redacted. Nothing is uploaded.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from studio import bench, config, runtime

GIT_BASH = [r"C:\Program Files\Git\bin\bash.exe", r"C:\Program Files (x86)\Git\bin\bash.exe"]
ESPEAK_DIRS = [r"C:\Program Files\eSpeak NG", r"C:\Program Files (x86)\eSpeak NG"]


def _redact(text: str) -> str:
    home = str(Path.home())
    for h in {home, home.replace("\\", "/"), Path(home).as_posix()}:
        text = text.replace(h, "~")
    user = os.environ.get("USERNAME") or os.environ.get("USER")
    if user and len(user) > 2:
        text = re.sub(rf"(?i)\b{re.escape(user)}\b", "<user>", text)
    return text


def _cmd(args: list[str], timeout: int = 60) -> tuple[int, str]:
    try:
        p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=timeout, cwd=config.REPO)
        return p.returncode, (p.stdout + p.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return -1, str(e)


def find_bash() -> str | None:
    if sys.platform == "win32":
        for b in GIT_BASH:
            if Path(b).exists():
                return b
        return None  # do not use WSL's bash.exe: it would run Linux tools, not this install
    return shutil.which("bash")


def environment() -> dict:
    env: dict = {"machine": bench.machine_info()}
    checks = []

    def add(name, ok, detail, level="fail"):
        checks.append({"check": name, "result": "PASS" if ok else ("WARN" if level == "warn" else "FAIL"),
                       "detail": _redact(detail)[:300]})

    for tool in ("ffmpeg", "ffprobe", "node", "git"):
        rc, out = _cmd([tool, "-version" if tool.startswith("ff") else "--version"])
        add(tool, rc == 0, out.splitlines()[0] if out else "not found")
    rc, out = _cmd(["node", "-e", "const [a,b]=process.versions.node.split('.').map(Number);"
                    "console.log(process.version);process.exit(a>22||(a===22&&b>=19)?0:1)"])
    add("Node.js >= 22.19 (HyperFrames)", rc == 0, out or "node not found")
    rc, conf = _cmd(["ffmpeg", "-hide_banner", "-buildconf"])
    for lib in ("libass", "libharfbuzz", "libfreetype", "libx264"):
        add(f"ffmpeg --enable-{lib}", f"enable-{lib}" in conf,
            "present" if f"enable-{lib}" in conf else "missing: Telugu subtitle burn-in / H.264 need it")
    rc, out = _cmd([sys.executable, "-m", "studio", "windeps", "telugu-test"])
    add("Pillow Telugu shaping (raqm + FriBiDi, real render)", rc == 0,
        out.splitlines()[-1] if out else "test did not run")
    fonts = sorted(p.name for p in (config.REPO / "assets" / "fonts").glob("*Telugu*.ttf"))
    add("Telugu fonts in assets/fonts", bool(fonts), ", ".join(fonts) or "missing")
    hf = ["node", str(config.REPO / "node_modules" / "hyperframes" / "bin" / "hyperframes.mjs")]
    rc, out = _cmd([*hf, "--version"])
    add("HyperFrames", rc == 0, out.splitlines()[-1] if out else "not installed (npm ci)")
    rc, out = _cmd([*hf, "browser", "path"], timeout=120)
    add("Chrome for HyperFrames", rc == 0, out.splitlines()[-1] if out else "")
    rc, out = _cmd([sys.executable, "-m", "studio", "geo", "verify"])
    add("Natural Earth map data", rc == 0, f"{out.count(': OK')} files OK" if rc == 0 else out[-200:])
    for mod in ("whisper", "psutil", "jsonschema", "cv2", "soundfile", "transformers", "pytest"):
        rc, out = _cmd([sys.executable, "-c", f"import {mod}"])
        add(f"python: {mod}", rc == 0, "ok" if rc == 0 else out.splitlines()[-1] if out else "missing")
    add("espeak-ng (test voice only)", bool(shutil.which("espeak-ng") or shutil.which("espeak")),
        shutil.which("espeak-ng") or "missing: sample narration cannot be generated")
    add("Git Bash (Phase 1 self-test)", bool(find_bash()), find_bash() or "missing")
    rc, br = _cmd(["git", "rev-parse", "--abbrev-ref", "HEAD"])
    rc2, sha = _cmd(["git", "rev-parse", "--short", "HEAD"])
    env["git"] = {"branch": br, "commit": sha}
    env["checks"] = checks
    return env


def _sample_render(out_dir: Path, env: dict) -> dict:
    src = json.loads((config.REPO / "projects" / "sample-10s" / "project.json").read_text(encoding="utf-8"))
    src.update({"slug": "validation-sample-10s", "output_dir": str(out_dir / "sample")})
    pdir = out_dir / "p_sample"
    pdir.mkdir(parents=True, exist_ok=True)
    pj = pdir / "project.json"
    pj.write_text(json.dumps(src, ensure_ascii=False, indent=1), encoding="utf-8")
    with runtime.JobLock("validate sample render"):
        r = runtime.run_monitored([sys.executable, str(config.REPO / "scripts" / "produce.py"), str(pj)],
                                  out_dir / "sample_render.log", env={**env, "HKSTORIES_HF_BUILD_ROOT": str(pdir / "hf")},
                                  cwd=config.REPO)
    from studio import jobs
    jobs.prune_hf_history([pdir], yes=True)  # HyperFrames' undo history of this card build
    final = out_dir / "sample" / "validation-sample-10s.mp4"
    if final.exists():
        rc, info = _cmd(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_name,width,height",
                         "-of", "compact", str(final)])
        r["probe"] = info.replace("\r", "")
        frame = out_dir / "sample_frame_1.5s.png"
        _cmd(["ffmpeg", "-v", "error", "-y", "-ss", "1.5", "-i", str(final), "-frames:v", "1", str(frame)])
        r["frame"] = str(frame) if frame.exists() else None
        r["duration_ok"] = "duration=10.0" in info
    else:
        r["probe"], r["duration_ok"] = "no output file", False
    return r


STEPS = ["env", "unit", "bench", "selftest", "sample"]
ALIASES = {"environment": "env", "unit_tests": "unit", "phase1_selftest": "selftest", "sample_render": "sample"}
TITLES = {"env": "environment checks", "unit": "unit tests", "bench": "benchmark",
          "selftest": "Phase 1 self-test", "sample": "10 s sample render"}


def parse_steps(spec: str) -> list[str]:
    out = []
    for raw in spec.split(","):
        name = ALIASES.get(raw.strip(), raw.strip())
        if not name:
            continue
        if name not in STEPS:
            raise SystemExit(f"[validate] unknown step '{raw}' (steps: {', '.join(STEPS)})")
        out.append(name)
    return [s for s in STEPS if s in out]


def needs_gb(step: str) -> float:
    prof = config.profile()
    v = (prof.get("validation") or {}).get("min_available_gb") or {}
    if step in v:
        return float(v[step])
    if step in ("env", "unit"):
        return 0.0
    return float((prof.get("memory") or {}).get("min_available_gb_to_start") or 0)


def context() -> dict:
    rc, sha = _cmd(["git", "rev-parse", "--short", "HEAD"])
    rc2, dirty = _cmd(["git", "status", "--porcelain", "--untracked-files=no"])
    rc3, br = _cmd(["git", "rev-parse", "--abbrev-ref", "HEAD"])
    return {"commit": (sha + ("-modified" if dirty else "")) if rc == 0 else "unknown", "branch": br,
            "profile": config.profile().get("name", "default"),
            "machine_id": hashlib.sha256(platform.node().encode()).hexdigest()[:12]}


def verdict(statuses: dict[str, str]) -> str:
    vals = [statuses.get(s, "not_requested") for s in STEPS]
    if any(v == "failed" for v in vals):
        return "FAILED"
    return "PASSED" if all(v == "done" for v in vals) else "INCOMPLETE"


def _log_summary(r: dict) -> dict:
    log = Path(r["log"]) if r.get("log") else None
    if log and log.exists():
        lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
        r["log_tail"] = _redact("\n".join(lines[-25:]))
        r["warnings"] = [_redact(x)[:200] for x in lines if re.search(r"\b(WARN|warning|Warning)\b", x)][:20]
        counts = [x.strip() for x in lines if re.search(r"\d+ (passed|failed)", x)]
        r["summary"] = _redact(counts[-1])[:160] if counts else ""
    return r


def _run_step(step: str, out_dir: Path, env: dict) -> dict:
    if step == "env":
        e = environment()
        failed = [c["check"] for c in e["checks"] if c["result"] == "FAIL"]
        for c in e["checks"]:
            print(f"    {c['result']:4} {c['check']}: {c['detail'][:90]}")
        return {"status": "failed" if failed else "done", "blocked_by": failed, "environment": e,
                "summary": f"{len(failed)} blocking check(s) failed: {', '.join(failed)}" if failed
                else f"{len(e['checks'])} checks passed"}
    if step == "unit":
        return _log_summary(runtime.run_monitored([sys.executable, "-m", "pytest", "-q", "tests"],
                                                  out_dir / "unit_tests.log", env=env, cwd=config.REPO))
    if step == "bench":
        before = set(config.sub("bench").glob("bench_*.json"))
        r = _log_summary(runtime.run_monitored([sys.executable, "-m", "studio", "bench"], out_dir / "bench.log",
                                               env=env, cwd=config.REPO))
        new = sorted(set(config.sub("bench").glob("bench_*.json")) - before)
        if new:
            b = json.loads(new[-1].read_text(encoding="utf-8"))
            r["jobs"] = {k: {x: v.get(x) for x in ("status", "wall_s", "peak_rss_gb", "min_available_gb")}
                         for k, v in b["results"].items()}
            js = [v["status"] for v in r["jobs"].values()]
            r["summary"] = ", ".join(f"{k}: {v['status']}" for k, v in r["jobs"].items())
            if "failed" in js:
                r["status"] = "failed"
            elif "aborted_low_memory" in js:
                r["status"] = "aborted_low_memory"
            elif "not_run_insufficient_ram" in js:
                r["status"] = "not_run_insufficient_ram"
            elif any(x != "done" for x in js):
                r["status"] = "failed"
            md = new[-1].with_suffix(".md")
            r["report"] = md.read_text(encoding="utf-8") if md.exists() else ""
        return r
    if step == "selftest":
        bash = find_bash()
        if not bash:
            return {"status": "failed", "reason": "Git Bash not found"}
        from studio import jobs
        hf_out = [config.REPO / "output" / ".hf"]  # the self-test lints output/.hf, so it builds there
        before = {e.name for e, _ in jobs.hf_history_entries(hf_out)}
        r = _log_summary(runtime.run_monitored([bash, "scripts/test_studio.sh"], out_dir / "phase1_selftest.log",
                                               env={**env, "PYTHON": sys.executable}, cwd=config.REPO))
        new = {e.name for e, _ in jobs.hf_history_entries(hf_out)} - before
        jobs.prune_hf_history(hf_out, yes=True, only=new)  # only the history this step created
        return r
    r = _log_summary(_sample_render(out_dir, env))
    if r["status"] == "done" and not r.get("duration_ok"):
        r["status"], r["reason"] = "failed", f"sample video wrong or missing: {r.get('probe')}"
    elif r["status"] == "done":
        r["summary"] = f"10.0 s video OK ({r.get('probe', '')[:100]})"
    return r


def run(only: list[str] | None = None) -> int:
    """Run the requested steps (default: all). Returns the exit code (0 PASSED, 1 FAILED, 2 INCOMPLETE)."""
    requested = only or list(STEPS)
    if runtime.job_running():
        raise SystemExit("[validate] a job is running — wait for it to finish")
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out_dir = config.sub("validation") / f"run_{stamp}"
    out_dir.mkdir(parents=True, exist_ok=True)
    steps_dir = config.sub("validation", "steps")
    prof = config.profile()
    env = {"HKSTORIES_PROFILE": prof["name"]} if prof.get("name") else {}
    if sys.platform == "win32":  # winget's eSpeak NG is not always on PATH
        extra = [d for d in ESPEAK_DIRS if Path(d).exists()]
        if extra:
            os.environ["PATH"] = os.pathsep.join([os.environ.get("PATH", ""), *extra])
    wait_s = float((prof.get("validation") or {}).get("wait_for_memory_seconds", 60))
    ctx = context()
    report: dict = {"date": stamp, **ctx, "requested": requested, "machine": bench.machine_info(), "steps": {}}
    stopped_by = None
    for i, step in enumerate(requested, start=1):
        print(f"[validate] {i}/{len(requested)} {step} ({TITLES[step]})", flush=True)
        if stopped_by:
            r = {"status": "not_run", "reason": f"stopped after '{stopped_by[0]}' was {stopped_by[1]}"}
        else:
            need = needs_gb(step)
            ok, avail = runtime.wait_for_memory(need, wait_s) if need else (True, runtime.available_gb())
            if not ok:
                r = {"status": "not_run_insufficient_ram", "available_gb": round(avail, 2), "needs_gb": need,
                     "reason": f"only {avail:.2f} GB RAM free after waiting {wait_s:.0f} s, this step needs {need} GB. "
                               f"Close other apps, then: python -m studio validate --only {step}"}
            else:
                r = _run_step(step, out_dir, env)
                r["available_gb_at_start"] = round(avail, 2)
        r["needs_gb"] = r.get("needs_gb", needs_gb(step))
        report["steps"][step] = r
        print(f"    -> {r['status']}  {r.get('wall_s', '')} s  peak {r.get('peak_rss_gb', '–')} GB  "
              f"{r.get('summary') or r.get('reason') or ''}"[:200], flush=True)
        (steps_dir / f"{step}_{stamp}.json").write_text(
            _redact(json.dumps({"step": step, "date": stamp, **ctx, "result": r}, ensure_ascii=False, indent=2,
                               default=str)) + "\n", encoding="utf-8")
        if r["status"] != "done" and not stopped_by:
            stopped_by = (step, r["status"])
    statuses = {s: report["steps"].get(s, {}).get("status", "not_requested") for s in STEPS}
    report["verdict"] = verdict(statuses)
    if report["verdict"] == "PASSED" and ctx["commit"].endswith("-modified"):
        report["verdict"] = "INCOMPLETE"
        report["note"] = "tracked files have local changes: the results do not describe a commit"
    report["stopped_by"] = list(stopped_by) if stopped_by else None
    jf = out_dir.parent / f"validation_{stamp}.json"
    jf.write_text(_redact(json.dumps(report, ensure_ascii=False, indent=2, default=str)) + "\n", encoding="utf-8")
    mf = jf.with_suffix(".md")
    mf.write_text(_markdown(report), encoding="utf-8")
    print(f"[validate] VERDICT: {report['verdict']}"
          + (f" (stopped at '{stopped_by[0]}': {stopped_by[1]})" if stopped_by else "")
          + ("" if report["verdict"] != "INCOMPLETE" or stopped_by else
             f" (this run covered only: {', '.join(requested)}; `python -m studio validate status` combines runs)"))
    print(f"[validate] report: {mf}\n[validate] send back: {mf.name} and {jf.name}"
          + (f" (and the frame {Path(report['steps']['sample']['frame']).name})"
             if report["steps"].get("sample", {}).get("frame") else ""))
    return {"PASSED": 0, "FAILED": 1, "INCOMPLETE": 2}[report["verdict"]]


def status() -> int:
    """Combine the latest result of every step. PASSED only if all five latest results are
    "done" on the same commit, profile and machine (and the commit has no local changes)."""
    steps_dir = config.sub("validation", "steps")
    latest: dict[str, dict] = {}
    for f in sorted(steps_dir.glob("*_*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        if d.get("step") in STEPS and d["date"] >= latest.get(d["step"], {}).get("date", ""):
            latest[d["step"]] = d
    ctx = context()
    statuses, notes = {}, []
    for s in STEPS:
        d = latest.get(s)
        if not d:
            statuses[s] = "never_run"
            continue
        same = all(d.get(k) == ctx[k] for k in ("commit", "profile", "machine_id"))
        statuses[s] = d["result"]["status"] if same else "stale"
        if not same:
            notes.append(f"{s}: last run on commit {d.get('commit')} / profile {d.get('profile')} — run it again")
    v = verdict(statuses)
    if v == "PASSED" and ctx["commit"].endswith("-modified"):
        v = "INCOMPLETE"
        notes.append("the working copy has local changes to tracked files: results do not describe a commit")
    lines = [f"# HKstories combined validation status — {v}", "",
             f"Commit `{ctx['commit']}`, profile `{ctx['profile']}`", "",
             "| Step | Status | Run at | Time (s) | Peak RAM (GB) | Summary |", "|---|---|---|---|---|---|"]
    for s in STEPS:
        r = (latest.get(s) or {}).get("result", {})
        lines.append(f"| {s} | {statuses[s]} | {(latest.get(s) or {}).get('date', '–')} | {r.get('wall_s', '–')} | "
                     f"{r.get('peak_rss_gb', '–')} | {(r.get('summary') or r.get('reason') or '').replace('|', '/')[:100]} |")
    lines += ["", *(f"- {n}" for n in notes)]
    text = _redact("\n".join(lines)) + "\n"
    out = config.sub("validation") / f"status_{datetime.now().strftime('%Y%m%d-%H%M%S')}.md"
    out.write_text(text, encoding="utf-8")
    print(text + f"\n[validate] written: {out}")
    return {"PASSED": 0, "FAILED": 1, "INCOMPLETE": 2}[v]


def _markdown(r: dict) -> str:
    md = [f"# HKstories validation {r['date']} — {r['verdict']}", "",
          f"Profile `{r['profile']}`, commit `{r['commit']}` ({r['branch']}). Steps requested: {', '.join(r['requested'])}.",
          ""]
    if r.get("stopped_by"):
        md += [f"**Stopped at `{r['stopped_by'][0]}` ({r['stopped_by'][1]}). Later steps were not run; "
               "nothing was retried automatically.**", ""]
    if r.get("note"):
        md += [f"Note: {r['note']}.", ""]
    if r["verdict"] != "PASSED":
        md += ["PASSED requires all five steps (env, unit, bench, selftest, sample) to finish `done`.", ""]
    md += [f"- {k}: {v}" for k, v in r["machine"].items()]
    md += ["", "## Steps", "", "| Step | Status | Needs free RAM (GB) | Free at start (GB) | Time (s) | Peak RAM (GB) | "
           "Min free (GB) | Result |", "|---|---|---|---|---|---|---|---|"]
    for name in STEPS:
        s = r["steps"].get(name, {"status": "not_requested"})
        md.append(f"| {name} | {s.get('status')} | {s.get('needs_gb', '–')} | {s.get('available_gb_at_start', s.get('available_gb', '–'))} | "
                  f"{s.get('wall_s', '–')} | {s.get('peak_rss_gb', '–')} | {s.get('min_available_gb', '–')} | "
                  f"{(s.get('summary') or s.get('reason') or '').replace('|', '/')[:140]} |")
    env = r["steps"].get("env", {}).get("environment")
    if env:
        md += ["", "## Environment", "", "| Check | Result | Detail |", "|---|---|---|"]
        md += [f"| {c['check']} | {c['result']} | {c['detail'].replace('|', '/')[:120]} |" for c in env["checks"]]
    b = r["steps"].get("bench", {})
    if b.get("report"):
        md += ["", "## Benchmark", "", b["report"]]
    sr = r["steps"].get("sample", {})
    if sr.get("probe"):
        md += ["", f"Sample render probe: `{sr['probe']}` — duration OK: {sr.get('duration_ok')}"]
    for name in ("unit", "selftest", "sample"):
        s = r["steps"].get(name, {})
        if s.get("log_tail"):
            md += ["", f"## {name} — last lines", "", "```", s["log_tail"], "```"]
    return _redact("\n".join(md)) + "\n"
