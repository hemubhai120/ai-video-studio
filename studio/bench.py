"""Benchmark this machine with the existing pipeline (`python -m studio bench`).

Runs three representative jobs, one at a time, under the job lock and memory monitor,
on the repository's generated test media (no AI models, no downloads):

  phase1_sample_10s   scripts/produce.py on projects/sample-10s (HyperFrames title card,
                      4 Ken Burns scenes, Whisper subtitles, music ducking, master, thumbnail)
  kenburns_60s_shorts scripts/images_to_video.py: 12 stills -> 60 s 1080x1920 with fades
  hyperframes_5s_card scripts/hf_render.mjs title-card, 5 s 1080x1920 (headless Chrome)

Writes <data root>/bench/bench_<profile>_<timestamp>.json and .md, including the cloud
reference numbers for comparison. Cloud numbers are NOT Windows-laptop numbers: use the
results of this command on the laptop itself before choosing production settings.
"""
from __future__ import annotations

import json
import platform
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import psutil

from studio import config, runtime

# Measured 2026-12-10 in the Claude Code cloud container (Linux, 4 vCPU, 15 GB RAM, no GPU),
# default profile, same jobs. Reference only.
CLOUD_REFERENCE = {
    "machine": "cloud container: Linux, 4 vCPU, 15 GB RAM, no GPU (2026-12-10)",
    "phase1_sample_10s": {"wall_s": 67.1, "peak_rss_gb": 1.91},
    "kenburns_60s_shorts": {"wall_s": 49.8, "peak_rss_gb": 1.59},
    "hyperframes_5s_card": {"wall_s": 15.2, "peak_rss_gb": 2.08},
}
TEST_IMAGES = [f"assets/images/test_0{i}.png" for i in (1, 2, 3, 4)]


def machine_info() -> dict:
    vm = psutil.virtual_memory()
    ff = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.splitlines()
    return {"os": f"{platform.system()} {platform.release()} ({platform.version()})", "python": platform.python_version(),
            "cpu": platform.processor() or platform.machine(), "cores_physical": psutil.cpu_count(logical=False),
            "threads_logical": psutil.cpu_count(logical=True), "ram_total_gb": round(vm.total / runtime.GB, 1),
            "ram_available_at_start_gb": round(vm.available / runtime.GB, 1), "ffmpeg": ff[0] if ff else "missing",
            "profile": config.profile().get("name", "default")}


def jobs(out: Path) -> list[tuple[str, list[str]]]:
    repo = config.REPO
    sample = json.loads((repo / "projects" / "sample-10s" / "project.json").read_text(encoding="utf-8"))
    sample.update({"slug": "bench-sample-10s", "output_dir": str(out / "sample")})
    pdir = out / "p_sample"
    pdir.mkdir(parents=True, exist_ok=True)
    (pdir / "project.json").write_text(json.dumps(sample, ensure_ascii=False, indent=1), encoding="utf-8")
    imgs = [str(repo / p) for p in TEST_IMAGES] * 3
    py = sys.executable
    return [
        ("phase1_sample_10s", [py, str(repo / "scripts" / "produce.py"), str(pdir / "project.json")]),
        ("kenburns_60s_shorts", [py, str(repo / "scripts" / "images_to_video.py"), *imgs, "--duration", "5",
                                 "--transition", "fade", "--format", "shorts", "-o", str(out / "kenburns60.mp4")]),
        ("hyperframes_5s_card", ["node", str(repo / "scripts" / "hf_render.mjs"), "title-card", "--format", "shorts",
                                 "--duration", "5", "--set", "title=బెంచ్‌మార్క్", "-o", str(out / "card5.mp4")]),
    ]


def run(keep: bool = False) -> Path:
    missing = [p for p in TEST_IMAGES if not (config.REPO / p).exists()]
    if missing:
        raise SystemExit(f"[bench] test media missing ({', '.join(missing)}): run  python scripts/make_test_assets.py")
    prof = config.profile()
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    bench_dir = config.sub("bench")
    out = bench_dir / f"run_{stamp}"
    env = {"HKSTORIES_PROFILE": prof["name"]} if prof.get("name") else {}
    env["HKSTORIES_HF_BUILD_ROOT"] = str(out / "hf")  # card builds stay in the run folder
    info = machine_info()
    results = {}
    need = float((prof.get("memory") or {}).get("min_available_gb_to_start") or 0)
    stopped = None
    with runtime.JobLock("bench"):
        for name, cmd in jobs(out):
            if stopped:  # never continue after a failed / aborted / skipped job
                results[name] = {"status": "not_run", "reason": stopped, "wall_s": None, "peak_rss_gb": None,
                                 "min_available_gb": None, "vs_cloud_time": None}
                continue
            ok, av = runtime.wait_for_memory(need, 60) if need else (True, runtime.available_gb())
            if not ok:
                results[name] = {"status": "not_run_insufficient_ram", "reason": f"{av:.2f} GB free, needs {need} GB",
                                 "wall_s": None, "peak_rss_gb": None, "min_available_gb": round(av, 2),
                                 "vs_cloud_time": None}
                stopped = f"stopped after {name}: not enough free RAM"
                print(f"[bench] {name}: NOT RUN — only {av:.2f} GB RAM free, needs {need} GB", flush=True)
                continue
            print(f"[bench] {name} ...", flush=True)
            r = runtime.run_monitored(cmd, out / f"{name}.log", env=env, cwd=config.REPO)
            ref = CLOUD_REFERENCE.get(name, {})
            r["vs_cloud_time"] = round(r["wall_s"] / ref["wall_s"], 2) if ref else None
            results[name] = r
            print(f"[bench] {name}: {r['status']} {r['wall_s']} s, peak {r['peak_rss_gb']} GB, "
                  f"min available {r['min_available_gb']} GB", flush=True)
            if r["status"] != "done":
                stopped = f"stopped after {name} was {r['status']}"
    report = {"date": stamp, "machine": info, "results": results, "cloud_reference": CLOUD_REFERENCE}
    jf = bench_dir / f"bench_{info['profile']}_{stamp}.json"
    jf.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md = [f"# Benchmark {stamp} — profile `{info['profile']}`", "",
          *(f"- {k}: {v}" for k, v in info.items()), "",
          "| Job | Status | Time (s) | Cloud time (s) | × cloud | Peak RAM (GB) | Min available RAM (GB) |",
          "|---|---|---|---|---|---|---|"]
    for name, r in results.items():
        ref = CLOUD_REFERENCE.get(name, {})
        md.append(f"| {name} | {r['status']} | {r['wall_s']} | {ref.get('wall_s', '–')} | {r['vs_cloud_time']} | "
                  f"{r['peak_rss_gb']} | {r['min_available_gb']} |")
    md += ["", f"Cloud reference: {CLOUD_REFERENCE['machine']}. It is not a Windows laptop measurement.",
           "Send this file back to choose production settings (threads, workers, memory thresholds)."]
    mf = jf.with_suffix(".md")
    mf.write_text("\n".join(md) + "\n", encoding="utf-8")
    if not keep:
        from studio import jobs as job_system
        job_system.prune_hf_history([out], yes=True)  # HyperFrames' undo history of this run's card builds
        shutil.rmtree(out, ignore_errors=True)
    print(f"[bench] report: {mf}")
    if stopped:
        raise SystemExit(f"[bench] INCOMPLETE: {stopped}. Later jobs were not run.")
    return mf
