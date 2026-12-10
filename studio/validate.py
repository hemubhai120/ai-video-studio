"""Validate this machine end to end and write ONE report to send back
(`python -m studio validate`). Built for the Windows laptop; works on Linux too.

Runs, one after another (never in parallel), each under the memory monitor:
  1. environment   tool versions, FFmpeg build features (libass/harfbuzz/freetype/x264),
                   Pillow raqm, fonts, HyperFrames + its Chrome, Natural Earth checksums,
                   git branch/commit, selected hardware profile
  2. unit_tests    python -m pytest -q tests
  3. bench         python -m studio bench (3 jobs; its own report is linked)
  4. phase1_selftest  bash scripts/test_studio.sh (Git Bash on Windows)
  5. sample_render the 10 s sample rendered with the hardware profile into the data root
                   (never into projects/ or output/), then probed and one frame saved

Writes <data root>/validation/validation_<time>.md and .json (+ logs, sample frame).
Home-folder paths are replaced with "~" in the report, so it can be shared.
Nothing is uploaded anywhere; nothing in the repository or existing configuration is changed.
"""
from __future__ import annotations

import json
import os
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
                                  out_dir / "sample_render.log", env=env, cwd=config.REPO)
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


def run(skip: set[str] | None = None) -> Path:
    skip = skip or set()
    if runtime.job_running():
        raise SystemExit("[validate] a job is running — wait for it to finish")
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out_dir = config.sub("validation") / f"run_{stamp}"
    out_dir.mkdir(parents=True, exist_ok=True)
    prof = config.profile()
    env = {"HKSTORIES_PROFILE": prof["name"]} if prof.get("name") else {}
    if sys.platform == "win32":  # winget's eSpeak NG is not always on PATH
        extra = [d for d in ESPEAK_DIRS if Path(d).exists()]
        if extra:
            os.environ["PATH"] = os.pathsep.join([os.environ.get("PATH", ""), *extra])
    report: dict = {"date": stamp, "profile": prof.get("name", "default")}

    print("[validate] 1/5 environment", flush=True)
    report["environment"] = environment()
    for c in report["environment"]["checks"]:
        print(f"    {c['result']:4} {c['check']}: {c['detail'][:90]}")
    blocking = [c["check"] for c in report["environment"]["checks"] if c["result"] == "FAIL"]
    if blocking:
        report["blocked_by"] = blocking
        for name in ("unit_tests", "bench", "phase1_selftest", "sample_render"):
            report[name] = {"status": "not run", "reason": "blocking dependency failed"}
        print(f"[validate] STOPPED: {len(blocking)} blocking dependency check(s) failed: {', '.join(blocking)}.\n"
              "[validate] Fix them (re-run setup_windows.ps1), then run validate again. No tests or renders were run.")
        skip = set(report)  # write the report below, run nothing

    steps = [
        ("unit_tests", lambda: runtime.run_monitored([sys.executable, "-m", "pytest", "-q", "tests"],
                                                     out_dir / "unit_tests.log", env=env, cwd=config.REPO)),
        ("bench", lambda: runtime.run_monitored([sys.executable, "-m", "studio", "bench"],
                                                out_dir / "bench.log", env=env, cwd=config.REPO)),
        ("phase1_selftest", lambda: (runtime.run_monitored(
            [find_bash(), "scripts/test_studio.sh"], out_dir / "phase1_selftest.log",
            env={**env, "PYTHON": sys.executable}, cwd=config.REPO) if find_bash()
            else {"status": "skipped", "reason": "Git Bash not found"})),
        ("sample_render", lambda: _sample_render(out_dir, env)),
    ]
    for i, (name, fn) in enumerate(steps, start=2):
        if name in skip:
            report.setdefault(name, {"status": "skipped", "reason": "--skip"})
            continue
        print(f"[validate] {i}/5 {name} ...", flush=True)
        r = fn()
        log = Path(r["log"]) if r.get("log") else None
        if log and log.exists():
            lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
            r["log_tail"] = _redact("\n".join(lines[-25:]))
            r["warnings"] = [_redact(x)[:200] for x in lines if re.search(r"\b(WARN|warning|Warning)\b", x)][:20]
            counts = [x.strip() for x in lines if re.search(r"\d+ passed", x)]
            r["summary"] = _redact(counts[-1])[:120] if counts else ""
        report[name] = r
        print(f"    {r.get('status')}  {r.get('wall_s', '')} s  peak {r.get('peak_rss_gb', '')} GB  "
              f"min available {r.get('min_available_gb', '')} GB", flush=True)

    bench_md = sorted(config.sub("bench").glob("bench_*.md"))
    if bench_md and "bench" not in skip:
        report["bench"]["report"] = bench_md[-1].read_text(encoding="utf-8")
    jf = out_dir.parent / f"validation_{stamp}.json"
    jf.write_text(_redact(json.dumps(report, ensure_ascii=False, indent=2, default=str)) + "\n", encoding="utf-8")
    mf = jf.with_suffix(".md")
    mf.write_text(_markdown(report), encoding="utf-8")
    print(f"[validate] report: {mf}\n[validate] send back: {mf.name} and {jf.name}"
          + (f" (and the frame {Path(report['sample_render']['frame']).name})"
             if report.get("sample_render", {}).get("frame") else ""))
    if report.get("blocked_by"):
        raise SystemExit(1)  # blocked: non-zero exit so scripts never read it as success
    return mf


def _markdown(r: dict) -> str:
    env = r["environment"]
    md = [f"# HKstories validation {r['date']} — profile `{r['profile']}`", "",
          *([f"**STOPPED — blocking checks failed: {', '.join(r['blocked_by'])}**", ""] if r.get("blocked_by") else []),
          f"Git: `{env['git']['branch']}` @ `{env['git']['commit']}`", ""]
    md += [f"- {k}: {v}" for k, v in env["machine"].items()]
    md += ["", "## Environment", "", "| Check | Result | Detail |", "|---|---|---|"]
    md += [f"| {c['check']} | {c['result']} | {c['detail'].replace('|', '/')[:120]} |" for c in env["checks"]]
    md += ["", "## Runs", "", "| Step | Status | Result | Time (s) | Peak RAM (GB) | Min available RAM (GB) |",
           "|---|---|---|---|---|---|"]
    for name in ("unit_tests", "bench", "phase1_selftest", "sample_render"):
        s = r.get(name, {})
        md.append(f"| {name} | {s.get('status')} | {s.get('summary') or s.get('reason') or ''} | {s.get('wall_s', '–')} | "
                  f"{s.get('peak_rss_gb', '–')} | {s.get('min_available_gb', '–')} |")
    sr = r.get("sample_render", {})
    if sr.get("probe"):
        md += ["", f"Sample render probe: `{_redact(sr['probe'])}` — duration OK: {sr.get('duration_ok')}"]
    if r.get("bench", {}).get("report"):
        md += ["", "## Benchmark", "", _redact(r["bench"]["report"])]
    for name in ("unit_tests", "phase1_selftest", "sample_render"):
        s = r.get(name, {})
        if s.get("log_tail"):
            md += ["", f"## {name} — last lines", "", "```", s["log_tail"], "```"]
    return _redact("\n".join(md)) + "\n"
