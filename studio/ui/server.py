"""HKstories local studio — browser UI for one Telugu Short (M1).

  python -m studio ui [--port 8765] [--no-browser]

Serves ONLY on 127.0.0.1 (this computer). Nothing is uploaded or published: the UI
records/cleans your narration, runs the existing pipeline (studio job run) in a
separate process under the one-job lock, shows the preview and lets you edit the
publishing texts, approve, download and deliver. Upload to YouTube/Instagram is
done by you, by hand.

Safety:
  * binds 127.0.0.1; requests whose Host is not 127.0.0.1/localhost:<port> are refused
    (DNS-rebinding guard); changing requests need the X-HKstories header (no other web
    page can send it without a CORS pre-flight, which this server never allows).
  * a new job is a COPY of the source project (studio.jobs.new_job); the source is
    never written. The copied placeholder voice (audio/) is not copied.
  * deleting job files stays on the command line (studio confirm / clean, dry run first).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from studio import config, jobs, runtime
from studio.production import fullvoice, provenance, voice

STATIC = Path(__file__).parent / "static"
MAX_UPLOAD = 60 * 1024 * 1024          # 60 MB per recording
# not copied into a new job: the source's narration (placeholder or someone else's voice)
# and files the build regenerates from the new narration
JOB_EXCLUDE = {"audio", "raw", "fullvoice", "subs", "timing.json", "qc_report.json", "qc_report.md", "logs"}
PUBLISH_FIELDS = {"title": str, "description": str, "tags": list, "hashtags": list,
                  "instagram_caption": str, "instagram_hashtags": list, "thumbnail_text": str,
                  "primary_keyword": str}
RUN: dict = {"proc": None, "job": None, "started": None, "log": None}
FULL: dict = {"proc": None, "job": None, "started": None, "log": None}     # full-voiceover check
PREVIEW_TAG = jobs.PREVIEW_TAG


class UIError(Exception):
    def __init__(self, msg: str, status: int = 400):
        super().__init__(msg)
        self.status = status


def _cli(fn, *args, **kw):
    """Call a command-line function; its SystemExit message becomes an error shown in the UI."""
    try:
        return fn(*args, **kw)
    except SystemExit as e:
        raise UIError(str(e.code))


# ----------------------------------------------------------------------------- helpers
def sources() -> list[dict]:
    """Mode B projects that can be copied into a job (read only)."""
    out = []
    root = config.sub("projects")
    for d in sorted(root.iterdir()) if root.is_dir() else []:
        sb = d / "storyboard.json"
        if d.is_dir() and sb.exists():
            try:
                data = json.loads(sb.read_text(encoding="utf-8"))
            except ValueError:
                continue
            out.append({"name": d.name, "title": data.get("title", d.name), "format": data.get("format"),
                        "scenes": len(data.get("scenes", [])), "target_s": data.get("target_duration_s")})
    return out


def _job(required: bool = True) -> jobs.Job | None:
    live = [j for j in jobs.list_jobs() if not j.data.get("parked")]
    if not live:
        if required:
            raise UIError("No active job. Create one from a project first.", 409)
        return None
    return live[0]


def _sb(job: jobs.Job) -> tuple[Path, dict]:
    if job.data["mode"] != "modeb":
        raise UIError("This UI handles Mode B (storyboard) jobs. Use the command line for this job.", 409)
    p = job.entry()
    return p, json.loads(p.read_text(encoding="utf-8"))


def _scene(sb: dict, sid: str) -> dict:
    for s in sb["scenes"]:
        if s["id"] == sid:
            return s
    raise UIError(f"unknown scene '{sid}'", 404)


def _running() -> bool:
    p = RUN["proc"]
    return p is not None and p.poll() is None


def _full_running() -> bool:
    p = FULL["proc"]
    return p is not None and p.poll() is None


def _busy() -> None:
    if _running():
        raise UIError("Wait until the current production run finishes.", 409)
    if _full_running():
        raise UIError("Wait until the full-voiceover check finishes.", 409)


def _tail(path: Path | None, n: int = 25) -> list[str]:
    if not path or not path.exists():
        return []
    return path.read_text(encoding="utf-8", errors="replace").splitlines()[-n:]


def estimate_seconds(sb: dict, rows: list[dict]) -> float | None:
    """Video length from the recorded lines (same rule as compile.scene_durations)."""
    if not all(r["seconds"] for r in rows):
        return None
    total = 0.0
    for s, r in zip(sb["scenes"], rows):
        d = r["seconds"] + 0.65
        total += max(d, 5.0) if s["visual"]["source"] == "card" else d
    return round(total, 1)


def job_summary(job: jobs.Job) -> dict:
    sbp, sb = _sb(job)
    pdir = sbp.parent
    rows = voice.recording_status(sbp)
    steps = (runtime.load_state(sbp) or {}).get("steps", {}) if (pdir / "jobs.json").exists() else {}
    pub = render_publish(job)
    fv = job.final_video()
    timing = pdir / "timing.json"
    preview = json.loads(timing.read_text(encoding="utf-8")).get("technical_preview", True) if timing.exists() else None
    qc = pdir / "qc_report.json"
    qcd = json.loads(qc.read_text(encoding="utf-8")) if qc.exists() else None
    return {
        "id": job.id, "state": job.state, "source": job.data.get("source"), "title": sb.get("title"),
        "format": sb.get("format"), "target_s": sb.get("target_duration_s", 120),
        "scenes": rows, "recorded": sum(r["ready"] for r in rows), "total": len(rows),
        "voice": voice_summary(pdir, sb),
        "full": full_summary(job, pdir),
        "estimate_s": estimate_seconds(sb, rows),
        "steps": {k: {"status": v.get("status"), "wall_s": v.get("wall_s")} for k, v in steps.items()},
        "running": _running() and RUN["job"] == job.id,
        "final": {"exists": fv.exists(), "bytes": fv.stat().st_size if fv.exists() else 0,
                  "sha256": (job.data.get("final") or {}).get("sha256")},
        "technical_preview": preview,
        "qc": {"result": qcd.get("result"), "issues": [i for i in qcd.get("issues", []) if i["level"] != "info"]}
        if qcd else None,
        "approval": (pub or {}).get("approval") if approved(job) else None,
        "pack_status": (pub or {}).get("status"),
        "deliveries": [{"to": d["to"], "verified": d["verified"], "at": d["at"]} for d in job.data.get("deliveries", [])],
    }


def voice_summary(pdir: Path, sb: dict) -> dict:
    ev = provenance.evaluate(pdir, voice.scene_ids(sb))
    d = ev["declaration"] or {}
    return {"publishable": ev["publishable"], "reasons": ev["reasons"], "counts": ev["counts"],
            "has_test_audio": ev["has_test_audio"], "source": ev["source"], "tools": ev["tools"],
            "verified": sum(1 for v in ev["states"].values() if v == "verified"),
            "declaration": {"name": d.get("name"), "at": d.get("at"), "source": d.get("source")}
            if ev["declaration"] else None,
            "statement": ev["statement"]}


def full_summary(job: jobs.Job, pdir: Path) -> dict | None:
    rep = fullvoice.load_report(pdir)
    running = _full_running() and FULL["job"] == job.id
    if not rep:
        return None
    out = {k: rep.get(k) for k in ("status", "file", "source", "tool", "test", "seconds", "coverage", "counts",
                                   "scenes", "error", "all_covered", "transcribe", "method", "low_memory",
                                   "cuts_in_speech", "manual_cuts", "transcript_words")}
    out["running"] = running
    if rep.get("status") in ("queued", "transcribing") and not running:
        # the check process ended without writing a result (killed, crashed)
        log = _tail(FULL["log"] if FULL["job"] == job.id else pdir / fullvoice.FULL_DIR / "analyse.log", 6)
        out.update(status="failed", error=out.get("error") or "the check stopped: " + " | ".join(log[-3:]))
    return out


def approved(job: jobs.Job) -> bool:
    """True only for an approved pack of exactly the current final video with the confirmed
    own-voice narration (same rule as the command-line deliver: jobs.publish_approved)."""
    return bool(jobs.publish_approved(job))


def render_publish(job: jobs.Job) -> dict | None:
    f = job.render / "publish" / "publish_pack.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def _pack(job: jobs.Job, approve: str | None = None) -> dict:
    from studio.publishing import pack
    sbp, _ = _sb(job)
    return _cli(pack.build, sbp, approve)


def _spawn(cmd: list[str], **kw) -> subprocess.Popen:
    return subprocess.Popen(cmd, **kw)


def start_run(job: jobs.Job) -> dict:
    if _running():
        raise UIError("The video is already being produced.", 409)
    if _full_running():
        raise UIError("Wait until the full-voiceover check finishes.", 409)
    if runtime.job_running():
        raise UIError("Another studio process holds the one-job lock (a render is running). Wait for it to finish.", 409)
    sbp, sb = _sb(job)
    st = provenance.status(sbp.parent, voice.scene_ids(sb))
    missing = [k for k, v in st.items() if v in ("missing", "unknown", "changed")]
    if missing:
        raise UIError(f"Record every scene first — missing: {', '.join(missing)}")
    meta = voice.update_meta(sbp)     # not publishable -> the video is a watermarked TECHNICAL PREVIEW
    log = job.dir / "logs" / "ui_run.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    # check/images run only if not done yet; build..pack always run again (the narration may have changed)
    cmd = [sys.executable, "-m", "studio", "job", "resume", "--id", job.id, "--from", "build"]
    env = {**os.environ, "PYTHONUNBUFFERED": "1", **runtime.UTF8_ENV}
    fh = open(log, "w", encoding="utf-8")
    flags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
    RUN.update(proc=_spawn(cmd, cwd=config.REPO, stdout=fh, stderr=subprocess.STDOUT, env=env,
                                     creationflags=flags),
               job=job.id, started=time.time(), log=log)
    fh.close()
    return {"started": True, "preview": not meta["publishable"], "reasons": meta["reasons"]}


def _start_full(job: jobs.Job, sbp: Path, method: str) -> None:
    log = sbp.parent / fullvoice.FULL_DIR / "analyse.log"
    cmd = [sys.executable, "-m", "studio.production.fullvoice", "analyse", str(sbp)]
    if method == "pauses":
        cmd.append("--pauses-only")
    env = {**os.environ, "PYTHONUNBUFFERED": "1", **runtime.UTF8_ENV}
    fh = open(log, "w", encoding="utf-8")
    flags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
    FULL.update(proc=_spawn(cmd, cwd=config.REPO, stdout=fh, stderr=subprocess.STDOUT, env=env,
                            creationflags=flags), job=job.id, started=time.time(), log=log)
    fh.close()


def progress(job: jobs.Job) -> dict:
    sbp, _ = _sb(job)
    state = runtime.load_state(sbp) if (sbp.parent / "jobs.json").exists() else {}
    steps = state.get("steps", {})
    current = next((k for k in runtime.STEPS if steps.get(k, {}).get("status") == "running"), None)
    p = RUN["proc"] if RUN["job"] == job.id else None
    rc = p.poll() if p else None
    log = RUN["log"] if RUN["job"] == job.id else job.dir / "logs" / "ui_run.log"
    out = {"running": p is not None and rc is None, "returncode": rc,
           "elapsed_s": round(time.time() - RUN["started"], 1) if p else None,
           "steps": [{"step": k, **{x: steps.get(k, {}).get(x) for x in ("status", "wall_s", "peak_rss_gb")}}
                     for k in runtime.STEPS],
           "current": current, "log": _tail(log, 30),
           "step_log": _tail(sbp.parent / "logs" / f"{current}.log", 12) if current else [],
           "state": jobs.Job(job.dir).state}
    if rc not in (None, 0):
        failed = next((k for k in runtime.STEPS if steps.get(k, {}).get("status") not in (None, "done", "running")),
                      None)
        out["error"] = (f"Stopped at step '{failed}'. " if failed else "The run stopped. ") + \
            "See the log below; fix the cause and press Produce again (finished steps are skipped)."
    return out


def build_zip(job: jobs.Job) -> Path:
    if not job.final_video().exists():
        raise UIError("No final video yet.", 404)
    ok = approved(job)
    tag = "" if ok else PREVIEW_TAG
    z = job.render / f"{job.render_slug()}_publishing_pack{tag}.zip"
    for old in job.render.glob(f"{job.render_slug()}_publishing_pack*.zip"):
        old.unlink()
    tmp = z.with_suffix(".zip.part")
    seen = set()
    with zipfile.ZipFile(tmp, "w") as zf:
        for f in job.final_files():
            if f.name in seen:          # the thumbnail is both in render/ and render/publish/
                continue
            seen.add(f.name)
            comp = zipfile.ZIP_STORED if f.suffix in (".mp4", ".jpg") else zipfile.ZIP_DEFLATED
            name = f"{f.stem}{tag}{f.suffix}" if f.suffix == ".mp4" else f.name
            zf.write(f, name, compress_type=comp)
    os.replace(tmp, z)
    return z


# ----------------------------------------------------------------------------- app
def create_app(port: int = 8765) -> FastAPI:
    app = FastAPI(title="HKstories studio", docs_url=None, redoc_url=None, openapi_url=None)
    allowed = {f"127.0.0.1:{port}", f"localhost:{port}"}

    @app.middleware("http")
    async def guard(request: Request, call_next):
        if request.headers.get("host", "") not in allowed:
            return JSONResponse({"error": "forbidden host"}, status_code=403)
        if request.method not in ("GET", "HEAD") and request.headers.get("x-hkstories") != "1":
            return JSONResponse({"error": "missing X-HKstories header"}, status_code=403)
        origin = request.headers.get("origin")
        if origin and origin.split("://", 1)[-1] not in allowed:
            return JSONResponse({"error": "forbidden origin"}, status_code=403)
        return await call_next(request)

    @app.exception_handler(UIError)
    async def ui_error(_request, exc: UIError):
        return JSONResponse({"error": str(exc)}, status_code=exc.status)

    @app.get("/", response_class=HTMLResponse)
    def index():
        return (STATIC / "index.html").read_text(encoding="utf-8")

    @app.get("/static/{name}")
    def static(name: str):
        f = (STATIC / name).resolve()
        if f.parent != STATIC.resolve() or not f.is_file():
            raise HTTPException(404)
        return FileResponse(f)

    @app.get("/fonts/{name}")
    def fonts(name: str):
        f = (config.REPO / "assets" / "fonts" / name).resolve()
        if f.parent != (config.REPO / "assets" / "fonts").resolve() or f.suffix != ".ttf" or not f.is_file():
            raise HTTPException(404)
        return FileResponse(f)

    @app.get("/api/state")
    def state():
        job = _job(required=False)
        summary = None
        if job:
            summary = job_summary(job) if job.data["mode"] == "modeb" else {"id": job.id, "state": job.state,
                                                                             "unsupported": True}
        return {"sources": sources(), "job": summary, "data_root": str(config.data_root()),
                "profile": (config.profile() or {}).get("name", "default")}

    @app.post("/api/job")
    async def create_job(request: Request):
        body = await request.json()
        src = next((s for s in sources() if s["name"] == body.get("source")), None)
        if not src:
            raise UIError("Choose one of the listed projects.")
        if _job(required=False):
            raise UIError("A job is already active. One video at a time: finish (deliver, confirm, clean) "
                          "or park it on the command line first.", 409)
        job = _cli(jobs.new_job, body.get("slug") or f"{src['name']}-voice", "modeb",
                   config.sub("projects", src["name"]), exclude=JOB_EXCLUDE)
        voice.sheet(job.entry())
        return {"id": job.id}

    @app.get("/api/scene/{sid}/image")
    def scene_image(sid: str):
        job = _job()
        sbp, sb = _sb(job)
        v = _scene(sb, sid)["visual"]
        for cand in (v.get("asset"), v.get("background")):
            if cand and Path(cand).suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
                f = (sbp.parent / cand).resolve()
                if f.is_file() and sbp.parent.resolve() in f.parents:
                    return FileResponse(f)
        raise HTTPException(404)

    @app.post("/api/scene/{sid}/audio")
    async def upload(sid: str, file: UploadFile = File(...), source: str = Form("uploaded"),
                     test: str = Form("0"), voice_source: str = Form("own"), tool: str = Form("")):
        job = _job()
        _busy()
        sbp, sb = _sb(job)
        _scene(sb, sid)
        if source not in ("recorded", "uploaded"):
            raise UIError("source must be 'recorded' or 'uploaded'")
        is_test = test in ("1", "true", "yes")
        if voice_source not in provenance.SOURCES:
            raise UIError("voice source must be 'own' or 'ai'")
        if voice_source == "ai" and not tool.strip():
            raise UIError("Name the AI voice tool (e.g. ElevenLabs).")
        if voice_source == "ai" and source == "recorded":
            raise UIError("A take recorded here with the microphone is your own voice — choose 'My own voice'.")
        ext = Path(file.filename or "").suffix.lower() or ".webm"
        if ext not in voice.AUDIO_EXT:
            raise UIError(f"Unsupported file type {ext}. Use {', '.join(voice.AUDIO_EXT)}")
        raw = sbp.parent / "raw"
        raw.mkdir(exist_ok=True)
        tmp = raw / f".{sid}.upload"
        size = 0
        with open(tmp, "wb") as fh:
            while chunk := await file.read(1 << 20):
                size += len(chunk)
                if size > MAX_UPLOAD:
                    fh.close()
                    tmp.unlink()
                    raise UIError("The file is larger than 60 MB.")
                fh.write(chunk)
        if size < 1000:
            tmp.unlink()
            raise UIError("The recording is empty. Check that the browser may use the microphone.")
        for old in raw.glob(f"{sid}.*"):   # job copy only: replace this scene's previous take
            old.unlink()
        dst = raw / f"{sid}{ext}"
        os.replace(tmp, dst)
        try:
            r = voice.clean_scene(sbp.parent, sid, voice.suggested_seconds(sb)[sid], kind=source, test=is_test,
                                  source=voice_source, tool=tool.strip() or None)
        except (SystemExit, subprocess.CalledProcessError) as e:
            dst.unlink(missing_ok=True)
            (sbp.parent / "audio" / f"{sid}.wav").unlink(missing_ok=True)
            provenance.forget(sbp.parent, sid)
            raise UIError(f"Could not read this recording ({e}). Try again or upload a WAV/M4A/MP3 file.")
        _cli(voice.update_meta, sbp)
        return r

    @app.post("/api/scene/{sid}/verify")
    async def verify(sid: str, request: Request):
        """YOUR confirmation (after listening) that this take is your own voice.
        The studio cannot recognise voices."""
        job = _job()
        _busy()
        sbp, sb = _sb(job)
        _scene(sb, sid)
        body = await request.json()
        st = _cli(provenance.verify, sbp.parent, sid, bool(body.get("verified", True)))
        _cli(voice.update_meta, sbp)
        return {"scene": sid, "state": st}

    @app.post("/api/declare")
    async def declare(request: Request):
        job = _job()
        _busy()
        sbp, sb = _sb(job)
        body = await request.json()
        if body.get("confirm") is not True:
            raise UIError("Tick the confirmation that all recordings are your own voice.")
        d = _cli(provenance.declare, sbp.parent, voice.scene_ids(sb), body.get("name", ""))
        _cli(voice.update_meta, sbp)
        return {"declaration": {"name": d["name"], "at": d["at"]}}

    # ---------------------------------------------------------------- one full voiceover
    @app.get("/api/script")
    def script():
        job = _job()
        _, sb = _sb(job)
        info = fullvoice.script_info(sb)
        return {**info, "lines": [{"no": i, "id": s["id"], "text": s["narration"]}
                                  for i, s in enumerate(sb["scenes"], 1)]}

    @app.get("/script.txt")
    def script_txt():
        job = _job()
        _, sb = _sb(job)
        from fastapi.responses import Response
        return Response(fullvoice.full_script(sb), media_type="text/plain; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{job.render_slug()}_script.txt"'})

    @app.post("/api/full")
    async def full_upload(file: UploadFile = File(...), voice_source: str = Form("own"), tool: str = Form(""),
                          test: str = Form("0")):
        """ONE voiceover of the whole script: stored in the job, then checked and cut into scenes by
        a separate process (Whisper on this computer, under the job lock and the RAM checks)."""
        job = _job()
        _busy()
        if runtime.job_running():
            raise UIError("Another studio process holds the one-job lock. Wait for it to finish.", 409)
        sbp, sb = _sb(job)
        if voice_source not in provenance.SOURCES:
            raise UIError("voice source must be 'own' or 'ai'")
        if voice_source == "ai" and not tool.strip():
            raise UIError("Name the AI voice tool (e.g. ElevenLabs).")
        ext = Path(file.filename or "").suffix.lower()
        if ext not in voice.AUDIO_EXT:
            raise UIError(f"Unsupported file type {ext or '(none)'}. Use {', '.join(voice.AUDIO_EXT)}")
        tmpdir = sbp.parent / fullvoice.FULL_DIR / ".upload"
        if tmpdir.exists():
            shutil.rmtree(tmpdir)
        tmpdir.mkdir(parents=True)
        tmp = tmpdir / f"{Path(file.filename).stem[:60] or 'voiceover'}{ext}"
        size = 0
        with open(tmp, "wb") as fh:
            while chunk := await file.read(1 << 20):
                size += len(chunk)
                if size > MAX_UPLOAD * 3:
                    fh.close()
                    shutil.rmtree(tmpdir)
                    raise UIError("The file is larger than 180 MB.")
                fh.write(chunk)
        if size < 1000:
            shutil.rmtree(tmpdir)
            raise UIError("The file is empty.")
        held = tmpdir.parent.parent / ".fullvoice_upload"     # stage() replaces the fullvoice folder
        if held.exists():
            shutil.rmtree(held)
        tmpdir.rename(held)
        try:
            _cli(fullvoice.stage, sbp.parent, held / tmp.name, voice_source, tool, test in ("1", "true", "yes"))
        finally:
            shutil.rmtree(held, ignore_errors=True)
        _start_full(job, sbp, "words")
        return {"started": True, "file": tmp.name, "bytes": size}

    @app.post("/api/full/again")
    async def full_again(request: Request):
        """Check the already uploaded voiceover again: method 'words' (Whisper, after closing other
        programs) or 'pauses' (cut by pauses only — little memory, no word check)."""
        job = _job()
        _busy()
        if runtime.job_running():
            raise UIError("Another studio process holds the one-job lock. Wait for it to finish.", 409)
        sbp, _ = _sb(job)
        rep = fullvoice.load_report(sbp.parent)
        if not rep or rep.get("status") == "accepted" or not any((sbp.parent / fullvoice.FULL_DIR).glob("source.*")):
            raise UIError("Upload the voiceover file first.")
        method = (await request.json()).get("method", "words")
        if method not in ("words", "pauses"):
            raise UIError("method must be 'words' or 'pauses'")
        _start_full(job, sbp, method)
        return {"started": True, "method": method}

    @app.get("/api/full")
    def full_state():
        job = _job()
        sbp, _ = _sb(job)
        out = full_summary(job, sbp.parent) or {"status": None}
        out["log"] = _tail(sbp.parent / fullvoice.FULL_DIR / "analyse.log", 8)
        out["elapsed_s"] = round(time.time() - FULL["started"], 1) if out.get("running") else None
        return out

    @app.get("/api/full/{sid}/audio")
    def full_piece(sid: str):
        job = _job()
        sbp, sb = _sb(job)
        _scene(sb, sid)
        f = sbp.parent / fullvoice.FULL_DIR / "pending" / f"{sid}.wav"
        if not f.exists():
            raise HTTPException(404)
        return FileResponse(f, media_type="audio/wav")

    @app.post("/api/full/accept")
    async def full_accept(request: Request):
        job = _job()
        _busy()
        sbp, sb = _sb(job)
        res = _cli(fullvoice.accept, sbp)
        return {"scenes": res}

    @app.post("/api/full/cuts")
    async def full_cuts(request: Request):
        """Manual correction of the cut times (start of lines 2..n)."""
        job = _job()
        _busy()
        sbp, _ = _sb(job)
        body = await request.json()
        try:
            starts = [float(x) for x in body.get("starts", [])]
        except (TypeError, ValueError):
            raise UIError("cut times must be numbers (seconds)")
        _cli(fullvoice.set_cuts, sbp, starts)
        return {"ok": True}

    @app.post("/api/full/{sid}/listened")
    async def full_listened(sid: str, request: Request):
        """YOUR statement after listening: this piece holds exactly its line."""
        job = _job()
        _busy()
        sbp, sb = _sb(job)
        _scene(sb, sid)
        body = await request.json()
        return _cli(fullvoice.confirm_piece, sbp, sid, bool(body.get("ok", True)))

    @app.get("/api/full/source")
    def full_source():
        """The uploaded voiceover (to listen around a cut)."""
        job = _job()
        sbp, _ = _sb(job)
        f = next((sbp.parent / fullvoice.FULL_DIR).glob("source.*"), None)
        if f is None:
            raise HTTPException(404)
        return FileResponse(f)

    @app.get("/download/voice")
    def dl_voice():
        """Voice package: the job's narration (cleaned takes + provenance + full voiceover and cut
        times) for producing the video on another computer (studio voice import-voice)."""
        job = _job()
        sbp, _ = _sb(job)
        from studio.production import voicepack
        out = job.dir / "logs" / f"{job.render_slug()}_voice-package.zip"
        _cli(voicepack.export, sbp, out)
        return FileResponse(out, media_type="application/zip", filename=out.name)

    @app.get("/guide")
    def guide():
        job = _job()
        sbp, sb = _sb(job)
        f = voice.sheet(sbp)
        return FileResponse(f, media_type="text/markdown; charset=utf-8", filename="recording_guide.md")

    @app.get("/api/scene/{sid}/audio")
    def clean_audio(sid: str):
        job = _job()
        sbp, sb = _sb(job)
        _scene(sb, sid)
        f = sbp.parent / "audio" / f"{sid}.wav"
        if not f.exists():
            raise HTTPException(404)
        return FileResponse(f, media_type="audio/wav")

    @app.post("/api/run")
    def run():
        job = _job()
        if job.state in ("confirmed", "cleaned"):
            raise UIError(f"The job is {job.state}.")
        return start_run(job)

    @app.get("/api/progress")
    def prog():
        return progress(_job())

    @app.get("/video")
    def video():
        job = _job()
        fv = job.final_video()
        if not fv.exists():
            raise HTTPException(404)
        return FileResponse(fv, media_type="video/mp4")

    @app.get("/thumbnail")
    def thumbnail():
        job = _job()
        f = job.render / f"{job.render_slug()}_thumbnail.jpg"
        if not f.exists():
            raise HTTPException(404)
        return FileResponse(f, media_type="image/jpeg")

    @app.get("/api/publish")
    def get_publish():
        job = _job()
        sbp, _ = _sb(job)
        meta = json.loads((sbp.parent / "publish.json").read_text(encoding="utf-8"))
        pack = render_publish(job)
        return {"meta": meta, "seo": (pack or {}).get("seo"), "approval": (pack or {}).get("approval")}

    @app.post("/api/publish")
    async def save_publish(request: Request):
        job = _job()
        sbp, _ = _sb(job)
        body = await request.json()
        f = sbp.parent / "publish.json"
        meta = json.loads(f.read_text(encoding="utf-8"))
        for k, typ in PUBLISH_FIELDS.items():
            if k in body:
                v = body[k]
                if typ is list:
                    if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
                        raise UIError(f"{k} must be a list of texts")
                    v = [x.strip() for x in v if x.strip()]
                elif not isinstance(v, str):
                    raise UIError(f"{k} must be text")
                meta[k] = v
        if not meta.get("title", "").strip():
            raise UIError("The title cannot be empty.")
        if len(meta["title"]) > 100:
            raise UIError("YouTube titles are limited to 100 characters.")
        f.write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        if job.final_video().exists():
            p = _pack(job)              # texts changed: a new pack, approval must be given again
            return {"saved": True, "seo": p["seo"], "approval": None}
        return {"saved": True}

    @app.post("/api/approve")
    async def approve(request: Request):
        job = _job()
        body = await request.json()
        name = (body.get("name") or "").strip()
        if not name:
            raise UIError("Type your name to approve.")
        if not body.get("watched"):
            raise UIError("Watch the whole preview and tick the box first.")
        if job.state not in ("rendered", "delivered"):
            raise UIError("Produce the video first.")
        if _running():
            raise UIError("Wait until the production run finishes.", 409)
        sbp, sb = _sb(job)
        ev = provenance.evaluate(sbp.parent, voice.scene_ids(sb))
        if not ev["declaration"]:
            raise UIError("Confirm first that all recordings are your own voice (step 2).")
        p = _pack(job, approve=name)
        return {"approval": p["approval"]}

    @app.get("/download/video")
    def dl_video():
        job = _job()
        fv = job.final_video()
        if not fv.exists():
            raise HTTPException(404)
        name = fv.name if approved(job) else f"{fv.stem}{PREVIEW_TAG}{fv.suffix}"
        return FileResponse(fv, media_type="video/mp4", filename=name)

    @app.get("/download/pack")
    def dl_pack():
        job = _job()
        z = build_zip(job)
        return FileResponse(z, media_type="application/zip", filename=z.name)

    @app.post("/api/deliver")
    async def deliver(request: Request):
        job = _job()
        body = await request.json()
        to = (body.get("to") or "").strip()
        if not to:
            raise UIError("Type a folder, e.g. your Downloads or Google Drive folder.")
        if not approved(job):
            raise UIError("Only an approved video is copied from here. A preview can be downloaded (its file "
                          f"name ends in {PREVIEW_TAG}).")
        rec = _cli(jobs.deliver, jobs.Job(job.dir), Path(to))
        return {"to": rec["to"], "verified": rec["verified"], "files": rec["files"]}

    return app


class _QuietConnectionReset:
    """Windows asyncio (Proactor) logs 'Exception in callback _ProactorBasePipeTransport._call_connection_lost
    ... ConnectionResetError [WinError 10054]' whenever the browser closes a connection. Harmless noise
    (CPython issue 83191); drop only those records, everything else still logs."""

    def filter(self, record) -> bool:
        exc = record.exc_info[1] if record.exc_info else None
        return not (isinstance(exc, ConnectionResetError) and "_call_connection_lost" in record.getMessage())


def quiet_windows_connection_resets() -> None:
    import logging
    logging.getLogger("asyncio").addFilter(_QuietConnectionReset())


def main(argv: list[str]) -> None:
    import argparse
    ap = argparse.ArgumentParser(prog="python -m studio ui", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args(argv)
    if not shutil.which("ffmpeg"):
        raise SystemExit("[ui] ffmpeg not found on PATH")
    import uvicorn
    url = f"http://127.0.0.1:{a.port}/"
    print(f"[ui] HKstories studio on {url}  (this computer only; Ctrl+C to stop)")
    if not a.no_browser:
        import threading
        import webbrowser
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    quiet_windows_connection_resets()
    uvicorn.run(create_app(a.port), host="127.0.0.1", port=a.port, log_level="warning")
