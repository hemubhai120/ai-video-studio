"""HKstories studio CLI (Mode B prototype).

  python3 -m studio where                         show the data root (large files, outside git)
  python3 -m studio check   <storyboard.json>     claims + script lint (before producing)
  python3 -m studio images  <storyboard.json>     generate missing scene images (free model, cached)
  python3 -m studio voice   <storyboard.json> sheet|prep|status|espeak
  python3 -m studio voice   <storyboard.json> confirm --name NAME   you confirm each line is your own voice
  python3 -m studio voice   <storyboard.json> script                 the whole script (for one full voiceover)
  python3 -m studio voice   <storyboard.json> full FILE --source own|ai [--tool ElevenLabs] [--test]
                                   check that FILE (one voiceover of the whole script) covers every line and
                                   cut it into one piece per scene (Whisper, on this computer)
  python3 -m studio voice   <storyboard.json> full-again [--pauses-only]   check the same file again
                                   (--pauses-only: low memory, cuts by pauses, no word check)
  python3 -m studio voice   <storyboard.json> full-review          per line: expected vs heard, cut checks
  python3 -m studio voice   <storyboard.json> full-cuts T2 ... Tn   correct the start times of lines 2..n
  python3 -m studio voice   <storyboard.json> full-listened ID ...  you listened: the piece is exactly that line
  python3 -m studio voice   <storyboard.json> full-accept          use those pieces as the scene takes
  python3 -m studio voice   <storyboard.json> export-voice OUT.zip   the job's narration as a voice package
  python3 -m studio voice   <storyboard.json> import-voice PKG.zip   replace the active job's narration by a package
  python3 -m studio build   <storyboard.json>     parallax clips, cards, subtitles, music -> project.json
  python3 -m studio render  <storyboard.json>     scripts/produce.py (Phase 1, unchanged)
  python3 -m studio qc      <storyboard.json>     quality gate -> qc_report.md
  python3 -m studio pack    <storyboard.json> [--approve NAME]   publishing-ready folder
  python3 -m studio all     <storyboard.json>     check -> images -> build -> render -> qc -> pack (fresh run)
  python3 -m studio resume  <storyboard.json> [--from STEP]   continue an interrupted run (state in jobs.json)
  python3 -m studio status  <storyboard.json>     show step states, timings and peak RAM
  python3 -m studio produce <project.json> [--draft]   Phase 1 produce.py under the job lock + memory monitor
Cinematic audio (narration cue sheet -> music, ambience, SFX, ducking, audio QC):
  python3 -m studio assets  import|placeholders|check|list|search|credits   licensed sound library
  python3 -m studio cues    <cuesheet.json> check|md|words                    narration cue sheet
  python3 -m studio sound   <cuesheet.json> [--out DIR] [--t0 S --t1 S] [--qc]   stems + mix + master + timeline
  python3 -m studio audioqc <sound dir>                                       clarity, SFX-over-speech, loudness
Layered stills (cut-outs on an empty plate: matte clean-up, contact shadow, water check, reflection):
  python3 -m studio compose <layout.json> [-o frame.png]
Browser studio (M1, this computer only — http://127.0.0.1:8765):
  python3 -m studio ui [--port 8765] [--no-browser]   record narration, produce, preview, approve, download
One video at a time (jobs in <data root>/jobs/active, see studio/jobs.py):
  python3 -m studio job new <slug> [--from FOLDER] [--mode modeb|phase1|raw] [--input FILE ...]
  python3 -m studio job status | run | resume [--from STEP] | park | unpark <id>
  python3 -m studio deliver --to <folder> [--video-only] [--preview]   copy + SHA-256 verify (Mode B: approved only;
                                                   --preview copies a preview named …_PREVIEW-NOT-FOR-UPLOAD.mp4)
  python3 -m studio confirm [--yes]                you have the video: allows deleting the job
  python3 -m studio clean   --job [--yes]          delete the confirmed job (dry run by default), keep a report
  python3 -m studio clean   --work [--yes]         delete intermediates/clips/cards of the active job
  python3 -m studio clean   --reports [--yes]      keep only the newest 20 job reports
  python3 -m studio clean   --legacy               LIST old projects/renders (never deletes them)
  python3 -m studio clean   --hf-history [--yes]   HyperFrames' render history of HKstories card builds
  python3 -m studio keep    <path> --as characters|scripts|assets   copy into keep/ (permanent)
  python3 -m studio storage                        disk use by category

  python3 -m studio clean   <storyboard|project.json> [--yes]   delete the render work/ folder (dry run by default)
  python3 -m studio clean   --tmp [--yes]          delete stale studio_* temp folders
  python3 -m studio bench   [--keep]               benchmark this machine (run it on the laptop)
  python3 -m studio validate [--only env,unit,bench,selftest,sample]   machine check, one step at a time
  python3 -m studio validate status                combined PASSED / FAILED / INCOMPLETE verdict
  python3 -m studio profile                        show the selected hardware profile
  python3 -m studio windeps install-fribidi|telugu-test [--out PNG]   Windows: Pillow Telugu shaping
  python3 -m studio geo     fetch|verify           Natural Earth map data (public domain) in the data root

Hardware profile: env HKSTORIES_PROFILE or "profile" in studio.local.json
(config/profiles/*.json). all/resume/produce/bench run one job at a time.

The research / script / storyboard / publish.json files are written in a Claude
session (interactive, Claude Pro) following studio/playbooks/*.md.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from studio import config


def _sb(args: list[str]) -> Path:
    if not args:
        raise SystemExit(__doc__)
    return Path(args[0]).resolve()


def cmd_check(sb_path: Path) -> bool:
    from studio.mode_b import checks
    sb = json.loads(sb_path.read_text(encoding="utf-8"))
    claims = json.loads((sb_path.parent / "claims.json").read_text(encoding="utf-8"))
    issues = checks.validate_schemas(sb, claims) + checks.check_claims(sb, claims) + checks.lint_script(sb)
    for i in issues:
        print(f"  {i['level']:4} {i['check']:7} {i['scene'] or '':4} {i['message']}")
    ok = not any(i["level"] == "fail" for i in issues)
    print(f"[check] {'PASS' if ok else 'FAIL'}")
    return ok


def main(argv: list[str]) -> None:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return
    cmd, rest = argv[0], argv[1:]
    if cmd == "where":
        print(config.data_root())
        return
    if cmd == "profile":
        print(json.dumps(config.profile() or {"name": "default (no profile selected)"}, indent=2, ensure_ascii=False))
        return
    if cmd == "geo":
        from studio import geo
        geo.main(rest)
        return
    if cmd == "windeps":
        from studio import windeps
        windeps.main(rest)
        return
    if cmd == "validate":
        from studio import validate
        if rest[:1] == ["status"]:
            sys.exit(validate.status())
        if "--only" in rest:
            only = validate.parse_steps(rest[rest.index("--only") + 1])
        elif "--skip" in rest:
            skip = set(validate.parse_steps(rest[rest.index("--skip") + 1]))
            only = [s for s in validate.STEPS if s not in skip]
        else:
            only = list(validate.STEPS)
        sys.exit(validate.run(only))
    if cmd == "bench":
        from studio import bench
        bench.run(keep="--keep" in rest)
        return
    if cmd == "ui":
        from studio.ui import server
        server.main(rest)
        return
    if cmd == "assets":
        from studio import assets
        assets.main(rest)
        return
    if cmd == "cues":
        from studio.production import cuesheet
        cuesheet.main(rest)
        return
    if cmd == "sound":
        from studio.production import sounddesign
        sounddesign.main(rest)
        return
    if cmd == "compose":
        from studio.production import compositor
        compositor.main(rest)
        return
    if cmd == "audioqc":
        from studio.production import audioqc
        audioqc.main(rest)
        return
    if cmd == "job":
        from studio import jobs
        jobs.main_job(rest)
        return
    if cmd == "deliver":
        from studio import jobs
        jobs.main_deliver(rest)
        return
    if cmd == "confirm":
        from studio import jobs
        jobs.main_confirm(rest)
        return
    if cmd == "keep":
        from studio import jobs
        jobs.main_keep(rest)
        return
    if cmd == "storage":
        from studio import jobs
        jobs.print_storage()
        return
    if cmd == "clean":
        from studio import jobs, runtime
        if jobs.main_clean(rest):
            return
        yes = "--yes" in rest
        if "--tmp" in rest:
            import tempfile
            runtime.clean(runtime.stale_tmp_dirs(), yes, [Path(tempfile.gettempdir()).resolve()])
        else:
            runtime.clean(runtime.project_work_dirs(_sb([a for a in rest if not a.startswith("--")])), yes,
                          runtime.clean_roots())
        return
    if cmd == "produce":
        from studio import runtime
        r = runtime.produce_monitored(_sb(rest), rest[1:])
        sys.exit(0 if r["status"] == "done" else 1)
    sb = _sb(rest)
    if cmd == "check":
        sys.exit(0 if cmd_check(sb) else 1)
    elif cmd == "images":
        from studio.production import images
        prof = config.profile()
        if prof and not prof.get("local_image_generation", True):
            missing = images.missing(sb)
            if missing:
                lines = "\n".join(f"  {sid}: {p}" for sid, p in missing)
                raise SystemExit(f"[images] profile '{prof.get('name')}' does not generate images locally "
                                 f"({prof.get('local_image_generation_reason', '')})\nMissing images:\n{lines}\n"
                                 "Generate them on a free GPU notebook (or another machine), copy them to those "
                                 "paths, then: python -m studio resume <storyboard>")
            print("[images] all scene images present (local generation disabled by profile)")
            return
        images.from_storyboard(sb, "ssd-1b", 20)
    elif cmd == "voice":
        from studio.production import voice
        action = rest[1] if len(rest) > 1 else "sheet"
        if action == "espeak":
            voice.synth(sb, "espeak")
        elif action == "status":
            voice.print_status(sb)
        elif action == "script":
            from studio.production import fullvoice
            print(fullvoice.full_script(json.loads(sb.read_text(encoding="utf-8"))), end="")
        elif action == "full":
            from studio.production import fullvoice
            if len(rest) < 3:
                raise SystemExit("usage: studio voice <storyboard> full FILE --source own|ai [--tool NAME] [--test]")
            src = rest[rest.index("--source") + 1] if "--source" in rest else ""
            tool = rest[rest.index("--tool") + 1] if "--tool" in rest else None
            from studio import runtime
            with runtime.JobLock(f"full voiceover check {sb.parent.name}"):
                fullvoice.stage(sb.parent, Path(rest[2]), src, tool, "--test" in rest)
                fullvoice.print_report(fullvoice.analyse(sb, method="pauses" if "--pauses-only" in rest else "words"))
        elif action == "full-again":
            from studio.production import fullvoice
            from studio import runtime
            with runtime.JobLock(f"full voiceover check {sb.parent.name}"):
                fullvoice.print_report(fullvoice.analyse(sb, method="pauses" if "--pauses-only" in rest else "words"))
        elif action == "export-voice":
            from studio.production import voicepack
            m = voicepack.export(sb, Path(rest[2]))
            print(f"[voicepack] {len(m['files'])} files -> {rest[2]} · publishable now: {m['voice']['publishable']}")
        elif action == "import-voice":
            from studio.production import voicepack
            r = voicepack.import_(sb, Path(rest[2]))
            print(f"[voicepack] imported {r['imported']} files · voice {r['source']} {r['tools']} · states "
                  f"{r['counts']} · publishable: {r['publishable']}"
                  + ("" if r["publishable"] else " — " + "; ".join(r["reasons"][:5])))
        elif action == "full-review":
            from studio.production import fullvoice
            fullvoice.print_report(fullvoice.load_report(sb.parent) or {"file": "-", "scenes": []}, detail=True)
        elif action == "full-cuts":
            from studio.production import fullvoice
            fullvoice.print_report(fullvoice.set_cuts(sb, [float(x) for x in rest[2:]]), detail=True)
        elif action == "full-listened":
            from studio.production import fullvoice
            for sid in rest[2:]:
                fullvoice.confirm_piece(sb, sid, True)
            fullvoice.print_report(fullvoice.load_report(sb.parent))
        elif action == "full-accept":
            from studio.production import fullvoice
            for r in fullvoice.accept(sb):
                print(f"  {r['scene']}: {r['seconds']} s {r['state']}" + "".join(f" — {w}" for w in r["warnings"]))
            print("[voice] listen to each line and verify it (studio voice <sb> confirm --name NAME)")
        elif action == "confirm":
            nm = rest[rest.index("--name") + 1] if "--name" in rest and rest.index("--name") + 1 < len(rest) else ""
            voice.confirm_cli(sb, nm)
        else:
            print({"sheet": voice.sheet, "prep": voice.prep}[action](sb))
    elif cmd == "build":
        from studio.production import compile as comp
        comp.compile_project(sb)
    elif cmd == "render":
        subprocess.run([sys.executable, str(config.REPO / "scripts" / "produce.py"), str(sb.parent / "project.json"),
                        *rest[1:]], check=True)
        _restore_clean_captions(sb)
    elif cmd == "qc":
        from studio.production import qc
        r = qc.run_qc(sb)
        print(f"[qc] {r['result'].upper()} -> {sb.parent / 'qc_report.md'}")
    elif cmd == "pack":
        from studio.publishing import pack
        approve = rest[rest.index("--approve") + 1] if "--approve" in rest else None
        p = pack.build(sb, approve)
        print(f"[pack] SEO(internal) {p['seo']['score']}/100, QC {p['qc_result']}, approval "
              f"{'yes' if p['approval'] else 'pending'}")
    elif cmd in ("all", "resume"):
        from studio import runtime
        frm = rest[rest.index("--from") + 1] if "--from" in rest else None
        runtime.run_pipeline(sb, resume=(cmd == "resume"), from_step=frm)
    elif cmd == "status":
        from studio import runtime
        st = runtime.load_state(sb)
        for name in runtime.STEPS:
            r = st.get("steps", {}).get(name, {})
            print(f"  {name:7} {r.get('status', '-'):20} {r.get('wall_s', ''):>8} s  peak {r.get('peak_rss_gb', '')} GB")
        print(f"  profile: {st.get('profile', '-')}, completed: {st.get('completed', 'no')}")
    else:
        raise SystemExit(__doc__)


def _restore_clean_captions(sb_path: Path) -> None:
    """produce.py copies the subtitle file it burned (with highlight tags) as the
    upload .srt; replace it with the clean version for YouTube CC."""
    sb = json.loads(sb_path.read_text(encoding="utf-8"))
    project = json.loads((sb_path.parent / "project.json").read_text(encoding="utf-8"))
    lang = sb.get("language", "te")
    clean = sb_path.parent / "subs" / f"{sb['slug']}.{lang}.srt"
    dst = Path(project["output_dir"]) / f"{sb['slug']}.{lang}.srt"
    if clean.exists() and dst.exists():
        dst.write_text(clean.read_text(encoding="utf-8"), encoding="utf-8")
        vtt = clean.with_suffix(".vtt")
        if vtt.exists():
            dst.with_suffix(".vtt").write_text(vtt.read_text(encoding="utf-8"), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
