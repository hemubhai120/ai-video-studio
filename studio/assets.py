"""Free music and sound-effect library with a licence record for every file.

Folders (under the assets root, default `<repo>/assets`, env HKSTORIES_ASSETS to move it):

  music/              background music beds (violin, flute, veena, orchestral, ambient)
  sfx/ambience/       loopable room tone / nature beds (forest, lake, wind, ...)
  sfx/actions/        one-shot effects synced to a visual action (fall, splash, arrows, ...)
  sfx/transitions/    whooshes, risers, impacts for scene changes

Every audio file has `<file>.source.json` next to it (source URL, creator, licence,
attribution requirement and text, download date, SHA-256, kind, style/moods/tags,
duration, notes such as a Content ID warning) and an entry in `assets/library.json`.
A file without a record, or with a licence that is not on the allowed list, is never
used by the sound design. Audio files are gitignored; records and the index are committed.

  python -m studio assets import FILE --kind music|ambience|action|transition --licence L
        --source-url URL --creator NAME [--title T] [--style violin] [--moods a,b] [--tags a,b]
        [--attribution-required yes|no] [--attribution-text TEXT] [--content-id yes|no|unknown]
        [--downloaded YYYY-MM-DD] [--notes TEXT] [--id ID] --i-checked-licence
  python -m studio assets placeholders [--force]   generate the local placeholder set (licence generated-local)
  python -m studio assets check                    records, checksums, licences, orphan files
  python -m studio assets list [--kind K]
  python -m studio assets search [--kind K] [--style S] [--mood M] [--tag T]
  python -m studio assets credits                  attribution lines required by the library
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
AUDIO_EXT = {".wav", ".flac", ".mp3", ".ogg", ".m4a", ".aac", ".opus"}
KIND_DIRS = {"music": "music", "ambience": "sfx/ambience", "action": "sfx/actions", "transition": "sfx/transitions"}
MUSIC_STYLES = ("violin", "flute", "veena", "orchestral", "ambient", "other")

# Allowed licences. Anything else (CC-BY-SA, NC, ND, "free for YouTube", unknown) is refused.
LICENCES = {
    "youtube-audio-library": {
        "name": "YouTube Audio Library licence", "attribution": "per-track",
        "note": "Downloaded by you from YouTube Studio > Audio Library. Some tracks require attribution "
                "(copy the exact text). Use outside YouTube must be checked per track."},
    "pixabay-content-license": {
        "name": "Pixabay Content License", "attribution": "no",
        "note": "Free for commercial use, attribution not required. Some music is registered with "
                "Content ID: record --content-id yes and keep the Pixabay licence certificate."},
    "cc0": {"name": "CC0 1.0 (public domain dedication)", "attribution": "no", "note": ""},
    "public-domain": {"name": "Public domain", "attribution": "no",
                      "note": "The recording itself must be public domain, not only the composition."},
    "cc-by-4.0": {"name": "Creative Commons Attribution 4.0", "attribution": "yes", "note": "Credit in the description."},
    "cc-by-3.0": {"name": "Creative Commons Attribution 3.0", "attribution": "yes", "note": "Credit in the description."},
    "generated-local": {"name": "Original, generated on this machine", "attribution": "no",
                        "note": "No third-party rights."},
}
REFUSED_HINTS = {"cc-by-sa": "share-alike would bind the whole video", "cc-by-nc": "non-commercial",
                 "cc-by-nd": "no derivatives (a mix is a derivative)"}


def root() -> Path:
    return Path(os.environ.get("HKSTORIES_ASSETS") or REPO / "assets")


def index_path() -> Path:
    return root() / "library.json"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def duration(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    try:
        return round(float(r.stdout.strip()), 3)
    except ValueError:
        raise ValueError(f"{path}: not a readable audio file") from None


def record_path(audio: Path) -> Path:
    return audio.with_name(audio.name + ".source.json")


def _csv(s: str | None) -> list[str]:
    return [x.strip().lower() for x in (s or "").split(",") if x.strip()]


def validate_record(rec: dict) -> list[str]:
    """Problems that make a record unusable (empty list = OK)."""
    p = []
    lic = (rec.get("licence") or "").lower()
    if lic not in LICENCES:
        why = next((v for k, v in REFUSED_HINTS.items() if lic.startswith(k)), "not on the allowed list")
        p.append(f"licence {rec.get('licence')!r} refused ({why})")
    if rec.get("kind") not in KIND_DIRS:
        p.append(f"kind {rec.get('kind')!r} unknown")
    if lic != "generated-local":
        for k in ("source_url", "creator", "downloaded"):
            if not rec.get(k):
                p.append(f"missing {k}")
        if lic == "youtube-audio-library" and rec.get("attribution_required") not in (True, False):
            p.append("YouTube Audio Library: say whether this track requires attribution")
    if (LICENCES.get(lic, {}).get("attribution") == "yes" or rec.get("attribution_required")) \
            and not rec.get("attribution_text"):
        p.append("attribution required but attribution_text is empty")
    if rec.get("kind") == "music" and rec.get("style") not in MUSIC_STYLES:
        p.append(f"music style must be one of {', '.join(MUSIC_STYLES)}")
    return p


def load_index() -> dict:
    p = index_path()
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {"version": 1, "assets": {}}


def save_index(idx: dict) -> None:
    idx["assets"] = dict(sorted(idx["assets"].items()))
    index_path().parent.mkdir(parents=True, exist_ok=True)
    index_path().write_text(json.dumps(idx, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _register(audio: Path, rec: dict) -> dict:
    rec = dict(rec)
    rec["file"] = audio.relative_to(root()).as_posix()
    rec["sha256"] = sha256(audio)
    rec["duration_s"] = duration(audio)
    problems = validate_record(rec)
    if problems:
        raise ValueError("; ".join(problems))
    record_path(audio).write_text(json.dumps(rec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    idx = load_index()
    idx["assets"][rec["id"]] = {k: rec.get(k) for k in (
        "file", "kind", "style", "moods", "tags", "licence", "attribution_required", "attribution_text",
        "content_id", "placeholder", "duration_s", "sha256", "title", "creator", "source_url")}
    save_index(idx)
    return rec


def import_file(src: Path, kind: str, licence: str, *, source_url: str = "", creator: str = "", title: str = "",
                style: str | None = None, moods: list[str] | None = None, tags: list[str] | None = None,
                attribution_required: bool | None = None, attribution_text: str = "", content_id: str = "unknown",
                downloaded: str | None = None, notes: str = "", asset_id: str | None = None,
                checked_licence: bool = False, overwrite: bool = False) -> dict:
    """Copy `src` into the library with its licence record. Refuses anything not clearly licensed."""
    src = Path(src)
    licence = licence.lower()
    if src.suffix.lower() not in AUDIO_EXT:
        raise ValueError(f"{src.name}: not an audio file ({', '.join(sorted(AUDIO_EXT))})")
    if licence != "generated-local" and not checked_licence:
        raise ValueError("confirm with --i-checked-licence that you read the licence of this exact file "
                         "(and that it is not film/TV/label music)")
    lic = LICENCES.get(licence)
    if attribution_required is None and lic:
        attribution_required = {"yes": True, "no": False}.get(lic["attribution"])
    asset_id = asset_id or "".join(c if c.isalnum() else "_" for c in src.stem.lower()).strip("_")
    dest = root() / KIND_DIRS.get(kind, "_invalid") / f"{asset_id}{src.suffix.lower()}"
    rec = {"id": asset_id, "kind": kind, "title": title or src.stem, "style": style if kind == "music" else None,
           "moods": moods or [], "tags": tags or [], "licence": licence,
           "licence_name": (lic or {}).get("name"), "licence_note": (lic or {}).get("note"),
           "source_url": source_url, "creator": creator, "attribution_required": attribution_required,
           "attribution_text": attribution_text, "content_id": content_id,
           "downloaded": downloaded or (dt.date.today().isoformat() if licence != "generated-local" else None),
           "imported": dt.date.today().isoformat(), "original_name": src.name, "notes": notes, "placeholder": False}
    problems = validate_record(rec)
    if problems:
        raise ValueError("; ".join(problems))
    if asset_id in load_index()["assets"] and not overwrite:
        raise ValueError(f"asset id {asset_id!r} already exists (use --id or --force)")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and not overwrite:
        raise ValueError(f"{dest} exists")
    shutil.copy2(src, dest)
    try:
        return _register(dest, rec)
    except Exception:
        dest.unlink(missing_ok=True)
        raise


def make_placeholders(force: bool = False, music_s: float = 48.0, ambience_s: float = 30.0,
                      only: list[str] | None = None) -> list[str]:
    """Generate the placeholder set (licence generated-local). Existing files are kept unless force."""
    import soundfile as sf
    from studio.production import synth
    made = []
    for spec in synth.PLACEHOLDERS:
        if only and spec["id"] not in only:
            continue
        dest = root() / KIND_DIRS[spec["kind"]] / f"{spec['id']}.wav"
        if dest.exists() and record_path(dest).exists() and not force:
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        sf.write(dest, synth.render_placeholder(spec, music_s, ambience_s), synth.SR, subtype="PCM_16")
        _register(dest, {
            "id": spec["id"], "kind": spec["kind"], "title": spec["id"].replace("_", " "),
            "style": spec.get("style"), "moods": spec.get("moods", []), "tags": spec.get("tags", []),
            "licence": "generated-local", "licence_name": LICENCES["generated-local"]["name"],
            "licence_note": LICENCES["generated-local"]["note"], "source_url": None,
            "creator": "studio.production.synth (this machine)", "attribution_required": False,
            "attribution_text": "", "content_id": "no", "downloaded": None,
            "imported": dt.date.today().isoformat(), "placeholder": True,
            "notes": "PLACEHOLDER: simple local synthesis; replace with a licensed recording for the final mix. "
                     "Regenerate with `python -m studio assets placeholders`."})
        made.append(spec["id"])
    return made


def check() -> dict:
    """Every audio file must have a valid record and index entry; checksums must match."""
    idx = load_index()["assets"]
    issues: list[dict] = []

    def add(level, aid, msg):
        issues.append({"level": level, "id": aid, "message": msg})

    seen = set()
    for d in sorted(set(KIND_DIRS.values())):
        folder = root() / d
        if not folder.exists():
            continue
        for f in sorted(p for p in folder.iterdir() if p.suffix.lower() in AUDIO_EXT):
            rp = record_path(f)
            if not rp.exists():
                add("fail", f.name, "audio file without a .source.json record (not usable)")
                continue
            rec = json.loads(rp.read_text(encoding="utf-8"))
            seen.add(rec.get("id"))
            for p in validate_record(rec):
                add("fail", rec.get("id"), p)
            if rec.get("id") not in idx:
                add("fail", rec.get("id"), "record not in library.json")
            if sha256(f) != rec.get("sha256"):
                lvl = "warn" if rec.get("licence") == "generated-local" else "fail"
                add(lvl, rec.get("id"), "SHA-256 differs from the record (file changed after import)")
            if rec.get("content_id") == "yes":
                add("warn", rec.get("id"), "registered with Content ID: keep the licence certificate for claims")
            if rec.get("placeholder"):
                add("info", rec.get("id"), "placeholder (generated-local)")
    for aid, e in idx.items():
        if aid not in seen:
            hint = " — run `python -m studio assets placeholders`" if e.get("placeholder") else \
                " — audio is not in git; copy the file back from your library"
            add("warn", aid, f"indexed but audio missing ({e.get('file')}){hint}")
    ok = not any(i["level"] == "fail" for i in issues)
    return {"ok": ok, "assets": len(idx), "issues": issues}


def available(entry: dict) -> bool:
    return (root() / entry["file"]).exists()


def search(kind: str | None = None, style: str | None = None, mood: str | None = None, tag: str | None = None,
           only_available: bool = True) -> list[dict]:
    out = []
    for aid, e in load_index()["assets"].items():
        if kind and e["kind"] != kind:
            continue
        if style and e.get("style") != style:
            continue
        if mood and mood.lower() not in (e.get("moods") or []):
            continue
        if tag and tag.lower() not in (e.get("tags") or []) + (e.get("moods") or []):
            continue
        if only_available and not available(e):
            continue
        out.append({"id": aid, **e})
    # real recordings before placeholders, then by id for determinism
    return sorted(out, key=lambda e: (bool(e.get("placeholder")), e["id"]))


def resolve(ref: str, kind: str | None = None, style: str | None = None, mood: str | None = None) -> dict:
    """Asset reference -> index entry (+ absolute path). `ref` is an id, `tag:<tag>` or `auto`."""
    idx = load_index()["assets"]
    if ref and not ref.startswith("tag:") and ref != "auto":
        if ref not in idx:
            raise KeyError(f"asset {ref!r} not in the library")
        e = {"id": ref, **idx[ref]}
    else:
        tag = ref[4:] if ref and ref.startswith("tag:") else None
        hits = search(kind, style, mood, tag) or (search(kind, style, None, tag) if mood else [])
        if not hits:
            raise KeyError(f"no available asset for kind={kind} style={style} mood={mood} tag={tag}")
        e = hits[0]
    if e.get("licence") not in LICENCES:
        raise ValueError(f"asset {e['id']}: licence not allowed")
    if not available(e):
        raise FileNotFoundError(f"asset {e['id']}: audio file missing ({e['file']})")
    return {**e, "path": str(root() / e["file"])}


def credits(ids: list[str] | None = None) -> list[str]:
    lines = []
    for aid, e in load_index()["assets"].items():
        if ids is not None and aid not in ids:
            continue
        if e.get("attribution_required") and e.get("attribution_text"):
            lines.append(e["attribution_text"])
    return lines


def main(argv: list[str]) -> None:
    import argparse
    ap = argparse.ArgumentParser(prog="python -m studio assets", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    im = sub.add_parser("import")
    im.add_argument("file", type=Path)
    im.add_argument("--kind", required=True, choices=sorted(KIND_DIRS))
    im.add_argument("--licence", required=True)
    im.add_argument("--source-url", default="")
    im.add_argument("--creator", default="")
    im.add_argument("--title", default="")
    im.add_argument("--style", choices=MUSIC_STYLES)
    im.add_argument("--moods", default="")
    im.add_argument("--tags", default="")
    im.add_argument("--attribution-required", choices=["yes", "no"])
    im.add_argument("--attribution-text", default="")
    im.add_argument("--content-id", choices=["yes", "no", "unknown"], default="unknown")
    im.add_argument("--downloaded")
    im.add_argument("--notes", default="")
    im.add_argument("--id")
    im.add_argument("--force", action="store_true")
    im.add_argument("--i-checked-licence", action="store_true")
    ph = sub.add_parser("placeholders")
    ph.add_argument("--force", action="store_true")
    sub.add_parser("check")
    ls = sub.add_parser("list")
    ls.add_argument("--kind", choices=sorted(KIND_DIRS))
    se = sub.add_parser("search")
    for k in ("kind", "style", "mood", "tag"):
        se.add_argument(f"--{k}")
    sub.add_parser("credits")
    a = ap.parse_args(argv)
    if a.cmd == "import":
        try:
            rec = import_file(a.file, a.kind, a.licence, source_url=a.source_url, creator=a.creator, title=a.title,
                              style=a.style, moods=_csv(a.moods), tags=_csv(a.tags),
                              attribution_required={"yes": True, "no": False}.get(a.attribution_required),
                              attribution_text=a.attribution_text, content_id=a.content_id, downloaded=a.downloaded,
                              notes=a.notes, asset_id=a.id, checked_licence=a.i_checked_licence, overwrite=a.force)
        except ValueError as e:
            raise SystemExit(f"[assets] REFUSED: {e}")
        print(f"[assets] imported {rec['id']} -> {rec['file']} ({rec['licence']}, {rec['duration_s']} s)")
    elif a.cmd == "placeholders":
        made = make_placeholders(force=a.force)
        print(f"[assets] placeholders generated: {len(made)} ({', '.join(made) or 'all present'})")
    elif a.cmd == "check":
        r = check()
        for i in r["issues"]:
            print(f"  {i['level']:4} {i['id']}: {i['message']}")
        print(f"[assets] {r['assets']} indexed — {'PASS' if r['ok'] else 'FAIL'}")
        raise SystemExit(0 if r["ok"] else 1)
    elif a.cmd in ("list", "search"):
        hits = search(getattr(a, "kind", None), getattr(a, "style", None), getattr(a, "mood", None),
                      getattr(a, "tag", None), only_available=False)
        for e in hits:
            flag = "PLACEHOLDER " if e.get("placeholder") else ""
            miss = "" if available(e) else " [audio missing]"
            print(f"  {e['id']:28} {e['kind']:10} {e.get('style') or '':10} {','.join(e.get('moods') or e.get('tags') or []):28} "
                  f"{e['duration_s']:7.1f}s {flag}{e['licence']}{miss}")
        print(f"[assets] {len(hits)} asset(s)")
    elif a.cmd == "credits":
        for line in credits():
            print(line)
