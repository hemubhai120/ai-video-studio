"""One video at a time: isolated job folders, verified delivery, confirmed cleanup.

Layout (all inside the data root):

  jobs/active/<job-id>/          ONE job being worked on (others only if parked)
    job.json                     state, history, final file hash, deliveries, confirmation
    input/                       raw uploads / source media for this video
    project/                     storyboard, claims, script, images, audio, clips, cards, project.json
    render/                      produce.py output_dir: <slug>.mp4, thumbnail, captions, publish/
      work/                      intermediate renders (deleted automatically after a good render)
  jobs/reports/<job-id>.md|.json small reports, only the newest N are kept
  keep/<kind>/                   things you marked permanent with `studio keep` (never cleaned)
  library/, models/, cache/      shared permanent data (never cleaned by job cleanup)

States: created -> processing -> rendered -> delivered -> confirmed -> cleaned
        (failed: fix and `studio job resume`; parked: set aside so another job can start)

Deletion rules (enforced in _delete, covered by tests/test_jobs.py):
  * only paths inside jobs/active/<job-id>/ of the job being cleaned; never keep/, library/,
    models/, cache/, the repository, legacy projects/ or renders/;
  * the final video and the job's project files are deleted only when the job is
    "confirmed": a delivery whose SHA-256 was verified exists AND you confirmed it;
  * nothing is deleted while a job process holds the lock;
  * links (symlinks, Windows junctions) are never followed nor deleted; files Windows
    reports as in use are skipped and listed;
  * dry run unless yes=True (--yes on the command line).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

from studio import config, runtime

STATES = ["created", "processing", "rendered", "delivered", "confirmed", "cleaned", "failed"]
COPY_EXCLUDE = {"jobs.json", "logs", "rejected", "__pycache__", ".studio-job.lock"}
POLICY_FILE = config.REPO / "config" / "cleanup_policy.json"
KEEP_KINDS = ("characters", "scripts", "assets")


# ----------------------------------------------------------------------------- basics
def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def policy() -> dict:
    p = json.loads(POLICY_FILE.read_text(encoding="utf-8"))
    p.pop("_comment", None)
    local = config.REPO / "studio.local.json"
    if local.exists():
        p.update(json.loads(local.read_text(encoding="utf-8-sig")).get("cleanup") or {})
    return p


def jobs_root() -> Path:
    return config.sub("jobs")


def active_root() -> Path:
    return config.sub("jobs", "active")


def reports_root() -> Path:
    return config.sub("jobs", "reports")


def keep_root() -> Path:
    return config.sub("keep")


def protected_roots() -> list[Path]:
    dr = config.data_root()
    return [p.resolve() for p in (dr / "keep", dr / "library", dr / "models", dr / "cache", dr / "projects",
                                  dr / "renders", config.REPO / "assets", config.REPO / "projects",
                                  config.REPO / "config", config.REPO / "templates")]


def _is_link(p: Path) -> bool:
    if p.is_symlink():
        return True
    isj = getattr(os.path, "isjunction", None)  # Python 3.12+: Windows junctions
    return bool(isj and isj(p))


def free_disk_gb(p: Path | None = None) -> float:
    return shutil.disk_usage(p or config.data_root()).free / runtime.GB


def dir_size(p: Path) -> int:
    return runtime._size(p) if p.is_dir() else (p.stat().st_size if p.exists() else 0)


# ----------------------------------------------------------------------------- job records
class Job:
    def __init__(self, path: Path):
        self.dir = Path(path).resolve()
        self.file = self.dir / "job.json"
        self.data = json.loads(self.file.read_text(encoding="utf-8"))

    @property
    def id(self) -> str:
        return self.data["id"]

    @property
    def state(self) -> str:
        return self.data["state"]

    def save(self) -> None:
        runtime._write_json_atomic(self.file, self.data)

    def set_state(self, state: str, note: str = "") -> None:
        assert state in STATES, state
        self.data["state"] = state
        self.data["updated"] = _now()
        self.data.setdefault("history", []).append({"at": _now(), "state": state, "note": note})
        self.save()

    # paths
    @property
    def project(self) -> Path:
        return self.dir / "project"

    @property
    def render(self) -> Path:
        return self.dir / "render"

    def entry(self) -> Path:
        """The file the pipeline runs on: storyboard.json (Mode B) or project.json (Phase 1)."""
        sb = self.project / "storyboard.json"
        return sb if self.data["mode"] == "modeb" else self.project / "project.json"

    def render_slug(self) -> str:
        """The name produce.py gives the outputs: the project's slug (Phase 1: project.json,
        Mode B: storyboard.json), else the job slug."""
        for name in ("project.json", "storyboard.json"):
            f = self.project / name
            if f.exists():
                try:
                    slug = json.loads(f.read_text(encoding="utf-8")).get("slug")
                except ValueError:
                    slug = None
                if slug:
                    return slug
        return self.data["slug"]

    def final_video(self) -> Path:
        return self.render / f"{self.render_slug()}.mp4"

    def final_files(self) -> list[Path]:
        """The deliverables (one copy each): video, thumbnail, captions, publish texts."""
        slug = self.render_slug()
        out = [self.final_video(), self.render / f"{slug}_thumbnail.jpg"]
        out += sorted(self.render.glob(f"{slug}.*.srt")) + sorted(self.render.glob(f"{slug}.*.vtt"))
        pub = self.render / "publish"
        if pub.is_dir():
            out += sorted(x for x in pub.iterdir() if x.is_file())
        return [p for p in out if p.exists()]

    def verified_deliveries(self) -> list[dict]:
        fin = (self.data.get("final") or {}).get("sha256")
        return [d for d in self.data.get("deliveries", []) if d.get("verified") and d.get("sha256") == fin]


def list_jobs() -> list[Job]:
    out = []
    for d in sorted(active_root().iterdir()):
        if d.is_dir() and not _is_link(d) and (d / "job.json").exists():
            out.append(Job(d))
    return out


def current_job(job_id: str | None = None) -> Job:
    jobs = list_jobs()
    if job_id:
        for j in jobs:
            if j.id == job_id:
                return j
        raise SystemExit(f"[job] no active job '{job_id}'")
    live = [j for j in jobs if not j.data.get("parked")]
    if not live:
        raise SystemExit("[job] no active job — start one with: python -m studio job new <slug> ...")
    return live[0]


def job_of(path: Path) -> Job | None:
    """The job a project path belongs to (used by build/pack to keep renders inside the job)."""
    p = Path(path).resolve()
    act = active_root().resolve()
    for a in [p, *p.parents]:
        if a.parent == act and (a / "job.json").exists():
            return Job(a)
    return None


def render_dir_for(pdir: Path, slug: str) -> Path:
    j = job_of(pdir)
    if j:
        j.render.mkdir(parents=True, exist_ok=True)
        return j.render
    return config.sub("renders", slug)


# ----------------------------------------------------------------------------- new job
def _slugify(s: str) -> str:
    s = re.sub(r"[^A-Za-z0-9_-]+", "-", s.strip()).strip("-").lower()
    if not s:
        raise SystemExit("[job] the slug must contain letters or digits")
    return s[:60]


def new_job(slug: str, mode: str | None = None, from_dir: Path | None = None,
            inputs: list[Path] | None = None, exclude: set[str] | None = None) -> Job:
    """Create the one active job. Copies (never moves or changes) --from and --input files.
    exclude: extra top-level names of --from not to copy (e.g. a placeholder audio/ folder)."""
    skip = COPY_EXCLUDE | set(exclude or ())
    slug = _slugify(slug)
    live = [j for j in list_jobs() if not j.data.get("parked")]
    if live:
        raise SystemExit(f"[job] job '{live[0].id}' is still active ({live[0].state}). One video at a time: "
                         "deliver + confirm + clean it, or `python -m studio job park` it first.")
    pol = policy()
    free = free_disk_gb()
    if free < pol["min_free_disk_gb_to_start"]:
        raise SystemExit(f"[job] only {free:.1f} GB free disk in the data root; a job needs "
                         f"{pol['min_free_disk_gb_to_start']} GB. Clean up first (python -m studio storage).")
    if from_dir:
        from_dir = Path(from_dir).resolve()
        if not from_dir.is_dir():
            raise SystemExit(f"[job] --from folder not found: {from_dir}")
        if mode is None:
            mode = "modeb" if (from_dir / "storyboard.json").exists() else "phase1"
    mode = mode or "modeb"
    if mode not in ("modeb", "phase1", "raw"):
        raise SystemExit("[job] --mode must be modeb, phase1 or raw")
    jid = f"{datetime.now().strftime('%Y%m%d-%H%M%S')}-{slug}"
    d = active_root() / jid
    for sub in ("input", "project", "render", "logs"):
        (d / sub).mkdir(parents=True, exist_ok=False)
    if from_dir:
        for item in from_dir.iterdir():
            if item.name in skip or _is_link(item):
                continue
            dst = d / "project" / item.name
            if item.is_dir():
                shutil.copytree(item, dst, symlinks=True, ignore=shutil.ignore_patterns(*COPY_EXCLUDE))
            else:
                shutil.copy2(item, dst)
        pj = d / "project" / "project.json"
        if pj.exists():  # renders of this job go into the job, never into the source's output folder
            cfg = json.loads(pj.read_text(encoding="utf-8"))
            cfg["output_dir"] = str(d / "render")
            pj.write_text(json.dumps(cfg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for f in inputs or []:
        f = Path(f)
        if not f.is_file():
            raise SystemExit(f"[job] input file not found: {f}")
        shutil.copy2(f, d / "input" / f.name)
    data = {"id": jid, "slug": slug, "mode": mode, "state": "created", "created": _now(), "updated": _now(),
            "source": str(from_dir) if from_dir else None, "excluded": sorted(exclude or ()), "parked": False, "final": None,
            "deliveries": [], "confirmed": None, "history": [{"at": _now(), "state": "created", "note": ""}]}
    (d / "job.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[job] created {jid} ({mode}) in {d}")
    return Job(d)


def park(job: Job, parked: bool = True) -> None:
    if not parked:
        live = [j for j in list_jobs() if not j.data.get("parked") and j.id != job.id]
        if live:
            raise SystemExit(f"[job] '{live[0].id}' is active; park or finish it first")
    job.data["parked"] = parked
    job.data.setdefault("history", []).append({"at": _now(), "state": job.state,
                                               "note": "parked" if parked else "unparked"})
    job.save()
    print(f"[job] {job.id}: {'parked' if parked else 'active again'}")


# ----------------------------------------------------------------------------- run / resume
def run(job: Job, from_step: str | None = None) -> Job:
    """Run (or resume) the job's pipeline. Safe to repeat: finished steps are skipped."""
    if job.data.get("parked"):
        raise SystemExit(f"[job] {job.id} is parked: python -m studio job unpark {job.id}")
    if job.state in ("confirmed", "cleaned"):
        raise SystemExit(f"[job] {job.id} is {job.state}; nothing to run")
    pol = policy()
    if free_disk_gb() < pol["min_free_disk_gb_to_start"]:
        raise SystemExit(f"[job] less than {pol['min_free_disk_gb_to_start']} GB free disk — clean up first")
    entry = job.entry()
    if not entry.exists():
        raise SystemExit(f"[job] {entry} is missing. Put the storyboard/project files into {job.project}")
    job.set_state("processing", f"from {from_step}" if from_step else "")
    prev_hf = os.environ.get("HKSTORIES_HF_BUILD_ROOT")
    os.environ["HKSTORIES_HF_BUILD_ROOT"] = str(job.render / "work" / "hf")  # card builds stay in the job
    try:
        if job.data["mode"] == "modeb":
            runtime.run_pipeline(entry, resume=True, from_step=from_step)
            ok = True
        else:
            ok = runtime.produce_monitored(entry, log_path=job.dir / "logs" / "produce.log")["status"] == "done"
    except SystemExit as e:
        job.set_state("failed", str(e)[:300])
        raise
    finally:
        if prev_hf is None:
            os.environ.pop("HKSTORIES_HF_BUILD_ROOT", None)
        else:
            os.environ["HKSTORIES_HF_BUILD_ROOT"] = prev_hf
    if not ok or not job.final_video().exists():
        job.set_state("failed", "render did not produce the final video")
        raise SystemExit("[job] render failed — see logs, fix, then: python -m studio job resume")
    fv = job.final_video()
    job.data["final"] = {"path": str(fv.relative_to(job.dir)), "sha256": sha256(fv), "bytes": fv.stat().st_size,
                         "at": _now()}
    job.data["deliveries"] = []   # a new render invalidates earlier deliveries
    job.data["confirmed"] = None
    job.set_state("rendered", f"final {fv.stat().st_size / 1e6:.1f} MB")
    if pol.get("delete_work_after_render", True):
        r = clean_job(job, scope="after_render", yes=True, quiet=True)
        print(f"[job] intermediates removed after the render: {r['bytes'] / 1e6:.1f} MB")
    print(f"[job] {job.id}: rendered -> {fv}\n[job] next: python -m studio deliver --to <folder>")
    return job


# ----------------------------------------------------------------------------- delivery
PREVIEW_TAG = "_PREVIEW-NOT-FOR-UPLOAD"


def publish_approved(job: Job) -> bool | None:
    """Mode B: True only if the publishing pack approves exactly this final video AND the
    narration is still the speaker-confirmed own-voice narration (studio.production.provenance).
    None for other modes (no publishing pack / narration record)."""
    if job.data.get("mode") != "modeb":
        return None
    pk = job.render / "publish" / "publish_pack.json"
    pack = json.loads(pk.read_text(encoding="utf-8")) if pk.exists() else {}
    a = pack.get("approval") or {}
    fin = (job.data.get("final") or {}).get("sha256")
    if pack.get("technical_preview", True) or not a or not fin or (a.get("sha256") or {}).get("video") != fin:
        return False
    from studio.production import provenance
    sbp = job.entry()
    sb = json.loads(sbp.read_text(encoding="utf-8"))
    ev = provenance.evaluate(sbp.parent, [x["id"] for x in sb.get("scenes", [])])
    return bool(ev["publishable"] and a.get("voice_digest") == ev["digest"])


def deliver(job: Job, to_dir: Path, all_files: bool = True, preview: bool = False) -> dict:
    """Copy the deliverables to to_dir (Downloads, USB, Google Drive for desktop folder, ...)
    and verify the copied video byte-for-byte by SHA-256. Never overwrites a different file.
    Mode B: a video that is not approved (preview, test/unverified narration, approval pending)
    is refused, unless preview=True — then the copied MP4 is named <slug>_PREVIEW-NOT-FOR-UPLOAD.mp4."""
    if job.state not in ("rendered", "delivered"):
        raise SystemExit(f"[deliver] job is '{job.state}', not rendered")
    ok = publish_approved(job)
    if ok is False and not preview:
        raise SystemExit("[deliver] this video is NOT approved for publishing (preview, test/unverified narration "
                         "or approval pending). Approve it first (studio pack <storyboard> --approve NAME), or copy it "
                         f"as a preview with --preview (the MP4 is then named …{PREVIEW_TAG}.mp4).")
    tag = PREVIEW_TAG if ok is False else ""
    fin = job.data.get("final") or {}
    fv = job.final_video()
    if not fv.exists() or sha256(fv) != fin.get("sha256"):
        raise SystemExit("[deliver] the final video is missing or changed since the render — run the job again")
    to_dir = Path(to_dir).expanduser().resolve()
    to_dir.mkdir(parents=True, exist_ok=True)
    if to_dir == job.dir or job.dir in to_dir.parents:
        raise SystemExit("[deliver] deliver to a folder outside the job (it is deleted after confirmation)")
    copied = []
    for f in (job.final_files() if all_files else [fv]):
        dst = to_dir / (f"{f.stem}{tag}{f.suffix}" if f.suffix == ".mp4" else f.name)
        if dst.exists():
            if sha256(dst) == sha256(f):
                copied.append(dst)
                continue
            stem, n = dst.stem, 2
            while dst.exists():
                dst = to_dir / f"{stem} ({n}){dst.suffix}"
                n += 1
        tmp = dst.with_name(dst.name + ".part")
        shutil.copyfile(f, tmp)
        os.replace(tmp, dst)
        copied.append(dst)
    video_copy = next(c for c in copied if c.suffix == ".mp4")
    got = sha256(video_copy)
    rec = {"at": _now(), "method": "folder", "to": str(to_dir), "path": str(video_copy), "sha256": got,
           "bytes": video_copy.stat().st_size, "verified": got == fin["sha256"],
           "files": [str(c) for c in copied], "preview": bool(tag)}
    job.data.setdefault("deliveries", []).append(rec)
    job.save()
    if not rec["verified"]:
        raise SystemExit(f"[deliver] VERIFY FAILED: {video_copy} differs from the rendered video (SHA-256). "
                         "Nothing will be deleted. Check the target drive and deliver again.")
    job.set_state("delivered", str(to_dir))
    print(f"[deliver] copied {len(copied)} file(s) to {to_dir}; video SHA-256 verified ({got[:16]}…)")
    if tag:
        print(f"[deliver] PREVIEW copy — NOT FOR UPLOAD (named …{PREVIEW_TAG}.mp4; see NOT_FOR_UPLOAD.txt)")
    if "google drive" in str(to_dir).lower() or "my drive" in str(to_dir).lower():
        print("[deliver] Google Drive for desktop: the copy on this PC is verified, but the upload to the cloud "
              "is done by the Drive app. Check it on drive.google.com before `python -m studio confirm`.")
    print("[deliver] next: check the video, then  python -m studio confirm")
    return rec


def confirm(job: Job, answer: str | None = None) -> Job:
    """Record YOUR confirmation that the delivered video is safe. Required before the final
    video can be deleted. answer must equal the job id (asked interactively when None)."""
    if job.state != "delivered":
        raise SystemExit(f"[confirm] job is '{job.state}'; deliver it first (python -m studio deliver --to <folder>)")
    good = []
    for d in job.verified_deliveries():
        p = Path(d["path"])
        if p.exists() and sha256(p) == d["sha256"]:
            good.append(d)
    if not good:
        raise SystemExit("[confirm] no delivered copy with a matching SHA-256 is reachable now "
                         "(moved, deleted or the drive is not connected). Deliver again, then confirm.")
    print(f"[confirm] verified copy: {good[-1]['path']}")
    if answer is None:
        answer = input(f"Type the job id ({job.id}) to confirm you have the video and the job may be deleted: ")
    if answer.strip() != job.id:
        raise SystemExit("[confirm] not confirmed (the answer did not match); nothing changed")
    job.data["confirmed"] = {"at": _now(), "copy": good[-1]["path"], "sha256": good[-1]["sha256"]}
    job.set_state("confirmed", good[-1]["path"])
    print(f"[confirm] {job.id} confirmed.")
    if policy().get("auto_clean_after_confirm"):
        clean_job(job, scope="all", yes=True)
    else:
        print("[confirm] next: python -m studio clean --job          (dry run: shows what would be deleted)\n"
              "                python -m studio clean --job --yes    (deletes this job's files, keeps a small report)")
    return job


# ----------------------------------------------------------------------------- cleanup
def _delete(paths: list[Path], job: Job, yes: bool) -> dict:
    """The ONLY place that deletes job files. See the module docstring for the rules."""
    if runtime.job_running():
        raise SystemExit("[clean] a job process is running (lock held) — nothing is deleted now")
    jroot = job.dir.resolve()
    if jroot.parent != active_root().resolve():
        raise SystemExit(f"[clean] refusing: {jroot} is not a job folder")
    prot = protected_roots()
    planned, refused, in_use, freed = [], [], [], 0
    for p in paths:
        if not p.exists() and not p.is_symlink():
            continue
        if _is_link(p):
            refused.append(f"{p} (link: not followed, not deleted)")
            continue
        rp = p.resolve()
        if rp != jroot and jroot not in rp.parents:
            refused.append(f"{p} (outside the job folder)")
            continue
        if any(rp == q or q in rp.parents for q in prot):
            refused.append(f"{p} (protected)")
            continue
        planned.append(rp)
    for rp in planned:
        size = dir_size(rp)
        if not yes:
            freed += size
            continue
        if rp.is_file():
            try:
                rp.unlink()
                freed += size
            except OSError as e:
                in_use.append(f"{rp} ({e.strerror or e})")
            continue
        for dp, dns, fns in os.walk(rp, topdown=False, followlinks=False):
            for fn in fns:
                fp = Path(dp) / fn
                try:
                    s = 0 if fp.is_symlink() else fp.stat().st_size
                    fp.unlink()
                    freed += s
                except OSError as e:
                    in_use.append(f"{fp} ({e.strerror or e})")
            for dn in dns:
                sp = Path(dp) / dn
                if _is_link(sp):
                    refused.append(f"{sp} (link: not followed, not deleted)")
                    continue
                try:
                    sp.rmdir()
                except OSError:
                    pass  # not empty: something inside was refused or in use
        try:
            rp.rmdir()
        except OSError:
            pass
    return {"paths": [str(p) for p in planned], "refused": refused, "in_use": in_use, "bytes": freed,
            "dry_run": not yes}


def clean_job(job: Job, scope: str = "all", yes: bool = False, quiet: bool = False) -> dict:
    """scope "after_render": policy after_render_paths (intermediate renders), run automatically.
    scope "work": policy temporary_paths (intermediates + regenerable clips/cards), any state.
    scope "all": the whole job folder, only when confirmed (after writing the report)."""
    pol = policy()
    if scope in ("after_render", "work"):
        targets = [job.dir / rel for rel in pol["after_render_paths" if scope == "after_render" else "temporary_paths"]]
    elif scope == "all":
        if job.state != "confirmed":
            raise SystemExit(f"[clean] job '{job.id}' is '{job.state}'. The final video and project files are only "
                             "deleted after a verified delivery AND your confirmation (`studio deliver`, "
                             "`studio confirm`). Use `studio clean --work` to remove intermediates only.")
        if not job.verified_deliveries():
            raise SystemExit("[clean] no verified delivery recorded — refusing to delete the final video")
        targets = [job.dir]
    else:
        raise SystemExit(f"unknown scope {scope}")
    if yes and scope == "all":
        write_report(job, final_state="cleaned")
    r = _delete(targets, job, yes)
    h = prune_hf_history([job.dir], yes)   # only history of card builds made inside THIS job
    r["bytes"] += h["bytes"]
    r["hf_history"] = h
    if not quiet:
        if h["entries"]:
            print(f"[clean] {'deleted' if yes else 'would delete'} {len(h['entries'])} HyperFrames history "
                  f"entr{'y' if len(h['entries']) == 1 else 'ies'} of this job's card builds ({h['bytes'] / 1e6:.1f} MB)")
        verb = "deleted" if yes else "would delete (dry run — add --yes)"
        for p in r["paths"]:
            print(f"[clean] {verb}: {p}")
        for x in r["refused"]:
            print(f"[clean] refused: {x}")
        for x in r["in_use"]:
            print(f"[clean] skipped (in use / not deletable): {x}")
        print(f"[clean] {'freed' if yes else 'would free'} {r['bytes'] / 1e6:.1f} MB")
    if yes and scope == "all":
        rotate_reports()
        if job.dir.exists():
            print(f"[clean] some files could not be deleted; the folder {job.dir} remains — run the command again later")
    return r


# ----------------------------------------------------------------------------- HyperFrames render history
def hf_cache_root() -> Path:
    return Path(os.environ.get("HYPERFRAMES_CACHE_DIR") or Path.home() / ".cache" / "hyperframes")


def hf_history_entries(inside: list[Path]) -> list[tuple[Path, int]]:
    """HyperFrames keeps an undo history snapshot of every project folder it renders
    (<cache>/history/<uuid>/project.json -> "dir"); HKstories never uses it. Returns the
    entries whose project folder is inside one of `inside`."""
    root = hf_cache_root() / "history"
    if not root.is_dir():
        return []
    roots = [Path(p).resolve() for p in inside]
    out = []
    for e in sorted(root.iterdir()):
        if not e.is_dir() or _is_link(e):
            continue
        try:
            d = Path(json.loads((e / "project.json").read_text(encoding="utf-8"))["dir"]).resolve()
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if any(d == r or r in d.parents for r in roots):
            out.append((e, dir_size(e)))
    return out


def prune_hf_history(inside: list[Path], yes: bool, only: set[str] | None = None) -> dict:
    """Delete history entries for project folders inside `inside` (only those named in
    `only`, when given)."""
    if runtime.job_running():
        raise SystemExit("[clean] a job process is running (lock held) — nothing is deleted now")
    root = (hf_cache_root() / "history").resolve()
    gone, failed, freed = [], [], 0
    for e, size in hf_history_entries(inside):
        if e.resolve().parent != root or (only is not None and e.name not in only):
            continue
        if yes:
            errs = []
            shutil.rmtree(e, onerror=lambda f, p, ex: errs.append(p))
            if errs:
                failed.append(str(e))
                continue
        gone.append(str(e))
        freed += size
    return {"entries": gone, "failed": failed, "bytes": freed, "dry_run": not yes}


# ----------------------------------------------------------------------------- reports
def write_report(job: Job, final_state: str | None = None) -> Path:
    pol = policy()
    data = json.loads(json.dumps(job.data))
    if final_state:
        data["state"] = final_state
        data.setdefault("history", []).append({"at": _now(), "state": final_state, "note": "job folder deleted"})
    jj = job.project / "jobs.json"
    if jj.exists():
        st = json.loads(jj.read_text(encoding="utf-8"))
        data["steps"] = {k: {x: v.get(x) for x in ("status", "wall_s", "peak_rss_gb", "min_available_gb")}
                         for k, v in st.get("steps", {}).items()}
    limit = int(pol["max_report_kb"]) * 1024
    if pol.get("keep_scripts_in_report"):
        scripts = {}
        for name in ("storyboard.json", "claims.json", "publish.json", "script_recording.md"):
            f = job.project / name
            if f.exists() and f.stat().st_size < limit // 2:
                scripts[name] = f.read_text(encoding="utf-8", errors="replace")
        data["scripts"] = scripts
    text = json.dumps(data, ensure_ascii=False, indent=2)
    while len(text.encode()) > limit and data.get("scripts"):
        data["scripts"].pop(max(data["scripts"], key=lambda k: len(data["scripts"][k])))
        data["scripts_truncated"] = True
        text = json.dumps(data, ensure_ascii=False, indent=2)
    jf = reports_root() / f"{job.id}.json"
    jf.write_text(text + "\n", encoding="utf-8")
    fin = data.get("final") or {}
    md = [f"# Job {job.id} — {data['state']}", "", f"- mode: {data['mode']}, slug: {data['slug']}",
          f"- created: {data['created']}", f"- final video: {fin.get('bytes', 0) / 1e6:.1f} MB, SHA-256 {fin.get('sha256')}",
          *(f"- delivered {d['at']}: {d['path']} (verified: {d['verified']})" for d in data.get("deliveries", [])),
          f"- confirmed: {(data.get('confirmed') or {}).get('at')}", "", "| Step | Status | Time (s) | Peak RAM (GB) |",
          "|---|---|---|---|",
          *(f"| {k} | {v['status']} | {v['wall_s']} | {v['peak_rss_gb']} |" for k, v in data.get("steps", {}).items()),
          "", "History:", *(f"- {h['at']} {h['state']} {h.get('note', '')}" for h in data.get("history", []))]
    jf.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return jf


def rotate_reports(keep: int | None = None, yes: bool = True) -> list[Path]:
    keep = int(policy()["keep_reports"] if keep is None else keep)
    pairs = sorted({p.stem for p in reports_root().glob("*.json") if re.match(r"^\d{8}-\d{6}-", p.stem)})
    old = pairs[:-keep] if keep > 0 else pairs
    gone = []
    for stem in old:
        for ext in (".json", ".md"):
            f = reports_root() / f"{stem}{ext}"
            if f.exists() and not f.is_symlink():
                if yes:
                    f.unlink()
                gone.append(f)
    return gone


# ----------------------------------------------------------------------------- keep / storage / legacy
def keep(path: Path, kind: str) -> Path:
    """Copy a file or folder into <data root>/keep/<kind>/ (permanent, never cleaned)."""
    if kind not in KEEP_KINDS:
        raise SystemExit(f"[keep] --as must be one of {', '.join(KEEP_KINDS)}")
    src = Path(path).resolve()
    if not src.exists() or _is_link(src):
        raise SystemExit(f"[keep] not found (or a link): {src}")
    dst = keep_root() / kind / src.name
    n = 2
    while dst.exists():
        dst = keep_root() / kind / f"{src.stem} ({n}){src.suffix}"
        n += 1
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.is_dir():
        shutil.copytree(src, dst, symlinks=True)
    else:
        shutil.copy2(src, dst)
    print(f"[keep] copied to {dst} (permanent)")
    return dst


def storage() -> list[tuple[str, str, int]]:
    dr = config.data_root()
    home = Path.home()
    venv = config.REPO / ".venv"
    rows = [
        ("permanent", "source code (repo without data/, node_modules, .venv)", None),
        ("permanent", "node_modules", config.REPO / "node_modules"),
        ("permanent", ".venv (Python packages)", venv),
        ("permanent", "Whisper models (~/.cache/whisper)", home / ".cache" / "whisper"),
        ("permanent", "Chrome for HyperFrames (hyperframes cache/chrome)", hf_cache_root() / "chrome"),
        ("disposable", "HyperFrames render history (hyperframes cache/history)", hf_cache_root() / "history"),
        ("permanent", "models (data root)", dr / "models"),
        ("permanent", "library (maps, shared media)", dr / "library"),
        ("permanent", "keep/ (marked permanent)", dr / "keep"),
        ("job", "jobs/active (current job)", dr / "jobs" / "active"),
        ("job", "jobs/reports", dr / "jobs" / "reports"),
        ("legacy", "projects/ (before jobs)", dr / "projects"),
        ("legacy", "renders/ (before jobs)", dr / "renders"),
        ("legacy", "output/ (Phase 1 renders)", config.REPO / "output"),
        ("disposable", "cache/ (image generation cache)", dr / "cache"),
        ("disposable", "validation/ + bench/ runs", None),
    ]
    out = []
    for cat, name, p in rows:
        if name.startswith("source code"):
            skip = {"node_modules", ".venv", "data", "output", ".git"}
            size = sum(dir_size(x) for x in config.REPO.iterdir() if x.name not in skip and not _is_link(x))
            size += dir_size(config.REPO / ".git")
        elif name.startswith("validation"):
            size = dir_size(dr / "validation") + dir_size(dr / "bench")
        else:
            size = dir_size(p) if p and p.exists() else 0
        out.append((cat, name, size))
    return out


def print_storage() -> None:
    rows = storage()
    print(f"{'category':11} {'MB':>9}  item")
    for cat, name, size in rows:
        print(f"{cat:11} {size / 1e6:9.1f}  {name}")
    print(f"free disk in the data root: {free_disk_gb():.1f} GB")
    print("legacy items are never deleted automatically (python -m studio clean --legacy lists them).")


def legacy_items() -> list[tuple[Path, int]]:
    dr = config.data_root()
    items = []
    for base in (dr / "projects", dr / "renders", config.REPO / "output"):
        if base.is_dir():
            items += [(p, dir_size(p)) for p in sorted(base.iterdir()) if not _is_link(p)]
    return items


def status_text(job: Job) -> str:
    fin = job.data.get("final") or {}
    lines = [f"job {job.id}  [{job.state}{', parked' if job.data.get('parked') else ''}]  mode {job.data['mode']}",
             f"  folder: {job.dir}  ({dir_size(job.dir) / 1e6:.1f} MB)"]
    if fin:
        lines.append(f"  final: {job.dir / fin['path']} {fin['bytes'] / 1e6:.1f} MB sha256 {fin['sha256'][:16]}…")
    for d in job.data.get("deliveries", []):
        lines.append(f"  delivered {d['at']} -> {d['path']} verified={d['verified']}")
    if job.data.get("confirmed"):
        lines.append(f"  confirmed {job.data['confirmed']['at']}")
    nxt = {"created": "python -m studio job run", "processing": "python -m studio job resume  (interrupted or running)",
           "failed": "fix the cause, then python -m studio job resume", "rendered": "python -m studio deliver --to <folder>",
           "delivered": "python -m studio confirm", "confirmed": "python -m studio clean --job --yes"}.get(job.state, "")
    if job.state == "processing" and not runtime.job_running():
        lines.append("  NOTE: no job process is running — the last run was interrupted. Resume it.")
    lines.append(f"  next: {nxt}")
    return "\n".join(lines)


# ----------------------------------------------------------------------------- CLI
def _opt(rest: list[str], name: str) -> str | None:
    return rest[rest.index(name) + 1] if name in rest and rest.index(name) + 1 < len(rest) else None


def main_job(rest: list[str]) -> None:
    action = rest[0] if rest else "status"
    args = rest[1:]
    jid = _opt(args, "--id")
    if action == "new":
        pos = [a for i, a in enumerate(args) if not a.startswith("--") and (i == 0 or args[i - 1] not in
                                                                             ("--from", "--mode", "--input"))]
        if not pos:
            raise SystemExit("usage: python -m studio job new <slug> [--from FOLDER] [--mode modeb|phase1|raw] "
                             "[--input FILE ...]")
        inputs = [Path(args[i + 1]) for i, a in enumerate(args) if a == "--input" and i + 1 < len(args)]
        frm = _opt(args, "--from")
        new_job(pos[0], _opt(args, "--mode"), Path(frm) if frm else None, inputs)
    elif action == "status":
        jobs = list_jobs()
        if not jobs:
            print("[job] no active job")
        for j in jobs:
            print(status_text(j))
    elif action in ("run", "resume"):
        run(current_job(jid), _opt(args, "--from"))
    elif action == "park":
        park(current_job(jid), True)
    elif action == "unpark":
        park(current_job(jid or (args[0] if args else None)), False)
    else:
        raise SystemExit("usage: python -m studio job new|status|run|resume|park|unpark")


def main_clean(rest: list[str]) -> bool:
    """Handle the job-system clean options. Returns False when rest is a legacy clean call."""
    yes = "--yes" in rest
    if "--legacy" in rest:
        items = legacy_items()
        for p, s in items:
            print(f"[clean] legacy (NOT deleted): {p} ({s / 1e6:.1f} MB)")
        print(f"[clean] {len(items)} legacy item(s), {sum(s for _, s in items) / 1e6:.1f} MB. Listed only: legacy "
              "projects and renders are never deleted by studio clean. Remove them yourself if you are sure.")
        return True
    if "--hf-history" in rest:
        roots = [config.REPO / "output" / ".hf", config.data_root()]
        h = prune_hf_history(roots, yes)
        for e in h["entries"]:
            print(f"[clean] {'deleted' if yes else 'would delete'}: {e}")
        print(f"[clean] HyperFrames render history of HKstories builds: {len(h['entries'])} entries, "
              f"{h['bytes'] / 1e6:.1f} MB {'freed' if yes else '(dry run — add --yes)'}. Other HyperFrames "
              "projects' history and the downloaded Chrome are not touched.")
        return True
    if "--reports" in rest:
        gone = rotate_reports(yes=yes)
        for g in gone:
            print(f"[clean] {'deleted' if yes else 'would delete'}: {g}")
        print(f"[clean] reports kept: newest {policy()['keep_reports']}")
        return True
    if "--job" in rest or "--work" in rest:
        j = current_job(_opt(rest, "--id"))
        clean_job(j, scope="all" if "--job" in rest else "work", yes=yes)
        return True
    return False


def main_deliver(rest: list[str]) -> None:
    to = _opt(rest, "--to")
    if not to:
        raise SystemExit("usage: python -m studio deliver --to <folder> [--id JOB] [--video-only] [--preview]\n"
                         "  e.g. --to \"%USERPROFILE%\\Downloads\"  or the Google Drive for desktop folder")
    deliver(current_job(_opt(rest, "--id")), Path(to), all_files="--video-only" not in rest,
            preview="--preview" in rest)


def main_confirm(rest: list[str]) -> None:
    j = current_job(_opt(rest, "--id"))
    confirm(j, j.id if "--yes" in rest else None)


def main_keep(rest: list[str]) -> None:
    kind = _opt(rest, "--as")
    pos = [a for i, a in enumerate(rest) if not a.startswith("--") and (i == 0 or rest[i - 1] != "--as")]
    if not pos or not kind:
        raise SystemExit(f"usage: python -m studio keep <file or folder> --as {'|'.join(KEEP_KINDS)}")
    keep(Path(pos[0]), kind)


if __name__ == "__main__":
    main_job(sys.argv[1:])
