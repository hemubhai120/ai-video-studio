#!/usr/bin/env python3
"""Publishing-ready package (manual upload first; APIs are a later, optional phase).

Input : <project>/publish.json   metadata written in the Claude session (title,
        description, tags, hashtags, Instagram caption, thumbnail concept)
Output: <renders>/<slug>/publish/  thumbnail, captions (.srt/.vtt) (the video is NOT copied:
        publish_pack.json points at <renders>/<slug>/<slug>.mp4, the single copy),
        youtube.txt, instagram.txt, publish_pack.json, seo_score, checklist.md

  python3 -m studio.publishing.pack <data>/projects/<slug>/storyboard.json
  python3 -m studio.publishing.pack <...>/storyboard.json --approve "Your Name"

The SEO score is an INTERNAL heuristic (metadata hygiene), not a YouTube metric
and not a prediction of views. Nothing is ever uploaded by this tool.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import time
from pathlib import Path


def seo_score(meta: dict, fmt: str, has_captions: bool, has_thumb: bool) -> dict:
    title, desc = meta.get("title", ""), meta.get("description", "")
    kw = meta.get("primary_keyword", "")
    tags, tags_len = meta.get("tags", []), len(",".join(meta.get("tags", [])))
    hashtags = meta.get("hashtags", [])
    checks = [
        ("title length 20–70 chars", 15, 20 <= len(title) <= 70),
        ("primary keyword in title", 15, bool(kw) and kw.lower() in title.lower()),
        ("description ≥ 200 chars", 5, len(desc) >= 200),
        ("keyword in first 150 chars of description", 10, bool(kw) and kw.lower() in desc[:150].lower()),
        ("sources listed in description", 10, "మూలాలు" in desc or "Sources" in desc),
        ("5–15 tags, ≤ 500 chars total", 10, 5 <= len(tags) <= 15 and tags_len <= 500),
        ("3–5 hashtags" + (" incl. #Shorts" if fmt == "shorts" else ""), 10,
         3 <= len(hashtags) <= 5 and (fmt != "shorts" or "#Shorts" in hashtags)),
        ("thumbnail present, ≤ 4 words of text", 10, has_thumb and len(meta.get("thumbnail_text", "").split()) <= 4),
        ("captions file present", 10, has_captions),
        ("engagement question in description", 5, "?" in desc),
    ]
    got = sum(w for _, w, ok in checks if ok)
    return {"score": got, "max": 100, "note": "internal heuristic, not a YouTube score",
            "checks": [{"check": c, "points": w, "passed": ok} for c, w, ok in checks]}


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def build(sb_path: Path, approve: str | None = None) -> dict:
    pdir = sb_path.parent
    sb = json.loads(sb_path.read_text(encoding="utf-8"))
    project = json.loads((pdir / "project.json").read_text(encoding="utf-8"))
    meta = json.loads((pdir / "publish.json").read_text(encoding="utf-8"))
    rdir = Path(project["output_dir"])
    out = rdir / "publish"
    out.mkdir(parents=True, exist_ok=True)
    slug, lang = sb["slug"], sb.get("language", "te")
    files = {"video": rdir / f"{slug}.mp4", "thumbnail": rdir / f"{slug}_thumbnail.jpg",
             "captions_srt": pdir / "subs" / f"{slug}.{lang}.srt", "captions_vtt": pdir / "subs" / f"{slug}.{lang}.vtt"}
    copied = {}
    for k, f in files.items():
        if not f.exists():
            continue
        if k == "video":  # one copy only: the pack points at the rendered video (no 100+ MB duplicate).
            copied[k] = f   # an older publish/<slug>.mp4 copy from a previous version is left untouched.
            continue
        dst = out / f.name
        shutil.copyfile(f, dst)
        copied[k] = dst
    qc = json.loads((pdir / "qc_report.json").read_text(encoding="utf-8")) if (pdir / "qc_report.json").exists() else {}
    score = seo_score(meta, sb.get("format", "shorts"), "captions_srt" in copied, "thumbnail" in copied)
    yt = [meta["title"], "", meta["description"], "", " ".join(meta.get("hashtags", [])), "",
          "TAGS: " + ", ".join(meta.get("tags", []))]
    (out / "youtube.txt").write_text("\n".join(yt) + "\n", encoding="utf-8")
    (out / "instagram.txt").write_text(meta["instagram_caption"] + "\n\n" + " ".join(meta.get("instagram_hashtags", [])) + "\n",
                                       encoding="utf-8")
    pack = {"slug": slug, "created": time.strftime("%Y-%m-%dT%H:%M:%S"), "metadata": meta, "seo": score,
            "qc_result": qc.get("result"), "files": {k: str(v) for k, v in copied.items()},
            "sha256": {k: sha256(v) for k, v in copied.items() if k in ("video", "thumbnail")},
            "ai_disclosure": meta.get("ai_disclosure", ""), "approval": None}
    timing = pdir / "timing.json"
    tdata = json.loads(timing.read_text(encoding="utf-8")) if timing.exists() else {}
    from studio.production import provenance
    ev = provenance.evaluate(pdir, [s["id"] for s in sb.get("scenes", [])])
    reasons = list(ev["reasons"])
    if ev["publishable"] and (tdata.get("voice") or {}).get("digest") != ev["digest"]:
        reasons.append("the video was built from different narration files — produce it again")
    if tdata.get("technical_preview", True) and not reasons:
        reasons.append("the video was built as a preview (before every line was verified and confirmed) — "
                       "produce it again")
    preview = bool(tdata.get("technical_preview", True)) or bool(reasons)
    decl = ev["declaration"] or {}
    pack["technical_preview"] = preview
    src, tools = ev.get("source"), ", ".join(ev.get("tools") or [])
    ok_status = {"ai": f"AI voice ({tools}) — rights confirmed by the creator; disclose as AI voice",
                 "mixed": f"own voice + AI voice ({tools}) — confirmed by the creator; disclose the AI voice"
                 }.get(src, "own voice — confirmed by the speaker")
    voice_disclosure = (f"The narration uses an AI-generated voice ({tools})." if src == "ai" else
                        f"Part of the narration uses an AI-generated voice ({tools})." if src == "mixed" else "")
    if voice_disclosure:
        pack["ai_disclosure"] = (pack["ai_disclosure"] + " " + voice_disclosure).strip()
    pack["voice"] = {"status": ok_status if not preview else
                     ("TEST / PLACEHOLDER AUDIO" if ev["has_test_audio"] else "NOT VERIFIED"),
                     "source": src, "tools": ev.get("tools") or [], "disclosure": voice_disclosure,
                     "reasons": reasons, "states": ev["counts"], "digest": ev["digest"],
                     "confirmed_by": decl.get("name"), "confirmed_at": decl.get("at"),
                     "note": "the studio cannot identify voices or check AI-voice licences; this is the "
                             "creator's own confirmation"}
    pack["status"] = "PREVIEW — NOT FOR UPLOAD" if preview else "ready for approval"
    marker = out / "NOT_FOR_UPLOAD.txt"
    if preview:
        marker.write_text("PREVIEW — NOT FOR UPLOAD\n\nThis video contains test, placeholder or unverified "
                          "narration (or was built before the narration was confirmed):\n- "
                          + "\n- ".join(reasons or ["technical preview"]) + "\n", encoding="utf-8")
    elif marker.exists():
        marker.unlink()
    if approve:
        if preview:
            raise SystemExit("TECHNICAL PREVIEW (narration is not verified and confirmed: "
                             + "; ".join(reasons[:5] or ["preview build"]) + ") — cannot be approved for publishing")
        if qc.get("result") == "fail":
            raise SystemExit("QC result is FAIL — fix the failures before approving")
        pack["approval"] = {"approved_by": approve, "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                            "sha256": pack["sha256"], "voice_digest": ev["digest"],
                            "voice_source": src, "voice_tools": ev.get("tools") or [],
                            "own_voice_confirmed_by" if src == "own" else "voice_confirmed_by": decl.get("name")}
        pack["status"] = "approved"
    (out / "publish_pack.json").write_text(json.dumps(pack, ensure_ascii=False, indent=2), encoding="utf-8")
    ck = ["# Manual upload checklist", "",
          *(["> **PREVIEW — NOT FOR UPLOAD.** The narration is test/placeholder audio or not yet verified as "
             "your own voice: " + "; ".join(reasons[:6] or ["technical preview"]) + ". Record (or upload) every line, "
             "verify it, give the final voice confirmation, then produce the video again.", ""]
            if preview else []),
          f"QC: **{qc.get('result', 'not run')}** · SEO (internal): **{score['score']}/100** · "
          f"Approval: **{'APPROVED by ' + approve if approve else 'PENDING — review, then run with --approve'}**", "",
          "## YouTube (Studio → Create → Upload)",
          f"1. Upload `{files['video'].name}` (next to this `publish` folder). Title/description/tags: copy from `youtube.txt`.",
          f"2. Thumbnail: `{files['thumbnail'].name}`" + (" (Shorts: pick a frame or cover in the mobile app)" if sb.get('format') == 'shorts' else ""),
          f"3. Subtitles → Upload file → `{files['captions_srt'].name}` (Telugu).",
          f"4. Altered or synthetic content: **{meta.get('ai_disclosure_answer', 'Yes')}** — {pack['ai_disclosure']}",
          *([f"   **AI voice:** {voice_disclosure} Check that your {tools} plan allows publishing / monetising it "
             "and keep a copy of its licence terms. Mention it in the description if you are unsure."]
            if voice_disclosure else []),
          "5. Audience: not made for kids (unless decided otherwise). Visibility: Private → check → Public.", "",
          "## Instagram (app → Reel)",
          f"1. Upload `{files['video'].name}`; caption + hashtags from `instagram.txt`.",
          "2. Turn on the AI label if Instagram asks (AI-generated imagery).", ""]
    (out / "checklist.md").write_text("\n".join(ck), encoding="utf-8")
    return pack


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("storyboard", type=Path)
    ap.add_argument("--approve", metavar="NAME", help="record approval of the exact files (hash-locked)")
    a = ap.parse_args()
    p = build(a.storyboard.resolve(), a.approve)
    print(f"[publish] SEO(internal) {p['seo']['score']}/100 · QC {p['qc_result']} · approval "
          f"{'yes' if p['approval'] else 'pending'} -> {Path(p['files'].get('video', '')).parent}")


if __name__ == "__main__":
    main()
