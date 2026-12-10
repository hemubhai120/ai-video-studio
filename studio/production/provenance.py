"""Narration provenance: which take is in audio/<scene>.wav, where it came from, and
whether YOU confirmed it is your own voice. Stored in <project>/audio/takes.json.

The studio CANNOT recognise or authenticate a voice. "Verified" means only that you
listened to the cleaned take and confirmed it is your own voice; the final
declaration is your statement that all lines are your own recordings.

Per scene:
  missing      no narration file
  placeholder  espeak / synthetic voice (never publishable)
  test         a take marked as TEST audio (never publishable, cannot be verified)
  uploaded     a file you uploaded, not yet verified by you
  recorded     recorded in the browser, not yet verified by you
  file         cleaned from raw/ on the command line, not yet verified by you
  verified     you listened and confirmed it is your own voice
  changed      audio/<scene>.wav no longer matches the recorded take (re-record or re-verify)
  unknown      a narration file with no record (e.g. copied in by hand) — not publishable

The narration is publishable only when every scene is `verified` AND the declaration
covers exactly the current files (a SHA-256 digest of all cleaned takes).
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

KINDS = ("recorded", "uploaded", "file", "test", "placeholder")
DECLARATION_TEXT = ("I confirm that all {n} narration recordings in this video are my own voice, "
                    "recorded by me, and that I have the right to publish them.")
NOT_VERIFIED = {"missing", "placeholder", "test", "uploaded", "recorded", "file", "changed", "unknown"}


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _file(pdir: Path) -> Path:
    return pdir / "audio" / "takes.json"


def load(pdir: Path) -> dict:
    f = _file(pdir)
    if f.exists():
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            d.setdefault("scenes", {})
            d.setdefault("declaration", None)
            return d
        except ValueError:
            pass
    return {"scenes": {}, "declaration": None}


def save(pdir: Path, data: dict) -> None:
    f = _file(pdir)
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(f)


def record_take(pdir: Path, sid: str, kind: str, raw: Path | None, test: bool = False) -> dict:
    """Register the take now in audio/<sid>.wav. Any earlier verification of this scene and
    the declaration are cancelled (the narration changed)."""
    if kind not in KINDS:
        raise ValueError(kind)
    if test and kind != "placeholder":
        kind = "test"
    wav = pdir / "audio" / f"{sid}.wav"
    data = load(pdir)
    data["scenes"][sid] = {"kind": kind, "test": kind in ("test", "placeholder"), "at": _now(),
                           "raw": raw.name if raw else None,
                           "raw_sha256": sha256(raw) if raw and raw.exists() else None,
                           "clean_sha256": sha256(wav) if wav.exists() else None,
                           "verified": None}
    data["declaration"] = None
    save(pdir, data)
    return data["scenes"][sid]


def forget(pdir: Path, sid: str) -> None:
    data = load(pdir)
    data["scenes"].pop(sid, None)
    data["declaration"] = None
    save(pdir, data)


def scene_state(pdir: Path, sid: str, rec: dict | None) -> str:
    wav = pdir / "audio" / f"{sid}.wav"
    if not wav.exists():
        return "missing"
    if rec is None:
        return "unknown"
    if rec.get("clean_sha256") != sha256(wav):
        return "changed"
    if rec["kind"] in ("test", "placeholder") or rec.get("test"):
        return rec["kind"] if rec["kind"] in ("test", "placeholder") else "test"
    if rec.get("verified"):
        return "verified"
    return rec["kind"]


def status(pdir: Path, scene_ids: list[str]) -> dict[str, str]:
    data = load(pdir)
    return {sid: scene_state(pdir, sid, data["scenes"].get(sid)) for sid in scene_ids}


def verify(pdir: Path, sid: str, verified: bool = True) -> str:
    """Your confirmation that the take of one scene is your own voice (after listening)."""
    data = load(pdir)
    rec = data["scenes"].get(sid)
    st = scene_state(pdir, sid, rec)
    if verified:
        if st in ("missing", "unknown", "changed"):
            raise SystemExit(f"[voice] {sid}: {st} — record or upload this line first")
        if st in ("test", "placeholder"):
            raise SystemExit(f"[voice] {sid}: this take is {st.upper()} audio and can never be verified as your "
                             "voice. Record or upload your own take.")
        rec["verified"] = {"at": _now(), "clean_sha256": rec["clean_sha256"]}
    elif rec:
        rec["verified"] = None
    data["declaration"] = None
    save(pdir, data)
    return scene_state(pdir, sid, rec)


def digest(pdir: Path, scene_ids: list[str]) -> str:
    """One SHA-256 over the cleaned narration files, in scene order."""
    h = hashlib.sha256()
    for sid in scene_ids:
        wav = pdir / "audio" / f"{sid}.wav"
        h.update(f"{sid}:{sha256(wav) if wav.exists() else '-'};".encode())
    return h.hexdigest()


def declare(pdir: Path, scene_ids: list[str], name: str) -> dict:
    """Your statement that ALL narration takes are your own voice. Needs every scene verified."""
    name = (name or "").strip()
    if not name:
        raise SystemExit("[voice] type your name to confirm")
    st = status(pdir, scene_ids)
    bad = {k: v for k, v in st.items() if v != "verified"}
    if bad:
        raise SystemExit("[voice] every line must be verified by you first — not yet: "
                         + ", ".join(f"{k} ({v})" for k, v in bad.items()))
    data = load(pdir)
    data["declaration"] = {"name": name, "at": _now(), "statement": DECLARATION_TEXT.format(n=len(scene_ids)),
                           "scenes": len(scene_ids), "digest": digest(pdir, scene_ids)}
    save(pdir, data)
    return data["declaration"]


def evaluate(pdir: Path, scene_ids: list[str]) -> dict:
    """The one rule for 'this narration may be published'."""
    st = status(pdir, scene_ids)
    reasons = [f"{sid}: {s}" for sid, s in st.items() if s != "verified"]
    decl = load(pdir)["declaration"]
    dg = digest(pdir, scene_ids)
    if not decl:
        reasons.append("no own-voice confirmation for all lines yet")
    elif decl.get("digest") != dg or decl.get("scenes") != len(scene_ids):
        reasons.append("the narration changed after your own-voice confirmation")
    counts: dict[str, int] = {}
    for s in st.values():
        counts[s] = counts.get(s, 0) + 1
    return {"publishable": not reasons, "reasons": reasons, "digest": dg, "states": st, "counts": counts,
            "declaration": decl, "has_test_audio": any(s in ("test", "placeholder") for s in st.values())}
