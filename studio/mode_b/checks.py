"""Content checks for Mode B (run before any media is produced, and again in QC).

- claims:  every scene's claim ids exist; no unsupported claim is narrated;
           hypotheses / disputed / simplified / popular claims and mythology
           categories must be narrated with an attribution or hedge phrase.
- lint:    duplicate sentences, banned clickbait phrases, length budget.
"""
from __future__ import annotations

import re

# Telugu attribution / hedge phrases (extend in studio/playbooks/telugu_style.md)
HEDGES = {
    "hypothesis": ["పరికల్పన", "కావచ్చు", "సహాయపడొచ్చ", "అనుకుంటున్నారు", "ఒక సిద్ధాంతం"],
    "disputed": ["పరికల్పన", "వివాదం", "కావచ్చు", "ఇంకా పూర్తిగా తెలియదు", "సహాయపడొచ్చ"],
    "simplification": ["సరళీకరణ", "అని అంటారు", "అని తరచూ"],
    "popular-claim": ["అని అంటారు", "అని తరచూ", "నమ్మకం", "సరళీకరణ"],
    "scriptural-account": ["ప్రకారం", "లో చెప్పబడింది", "వర్ణించబడింది"],
    "regional-variation": ["ప్రాంతీయ", "కొన్ని కథనాల్లో", "కొన్ని ప్రాంతాల్లో", "సంప్రదాయంలో"],
    "traditional-belief": ["విశ్వాసం", "నమ్మకం", "సంప్రదాయం ప్రకారం", "భక్తులు నమ్ముతారు"],
    "interpretation": ["వ్యాఖ్యానం", "కొందరి అభిప్రాయం", "ఒక అభిప్రాయం", "అని భావిస్తారు"],
}
NEEDS_QUALIFIER_STATUS = {"disputed", "simplification", "single-source"}
# A verified scriptural/regional/belief claim attributed once ("శాంతి పర్వం ప్రకారం…") stays attributed in
# later scenes that continue the same account. Hypotheses, disputed and simplified claims are hedged every time.
CARRY_TYPES = {"scriptural-account", "regional-variation", "traditional-belief"}
NEEDS_QUALIFIER_TYPE = {"hypothesis", "popular-claim", "scriptural-account", "regional-variation",
                        "traditional-belief", "interpretation"}
BANNED = ["షాక్ అవుతారు", "నమ్మలేరు", "ఎవరికీ తెలియని", "100% నిజం", "మిస్ అవ్వకండి", "you won't believe",
          "shocking", "100% true", "must watch"]
WORDS_PER_MIN = (95, 135)   # Telugu narration estimate — calibrate on the user's real voice


def _issue(level: str, check: str, msg: str, scene: str | None = None) -> dict:
    return {"level": level, "check": check, "scene": scene, "message": msg}


def validate_schemas(sb: dict, claims: dict) -> list[dict]:
    import json
    from pathlib import Path

    import jsonschema
    sdir = Path(__file__).resolve().parent.parent / "schemas"
    issues = []
    for name, doc in (("storyboard", sb), ("claims", claims)):
        schema = json.loads((sdir / f"{name}.schema.json").read_text(encoding="utf-8"))
        for e in jsonschema.Draft202012Validator(schema).iter_errors(doc):
            issues.append(_issue("fail", "schema", f"{name}: {'/'.join(map(str, e.path))}: {e.message}"))
    return issues


def check_claims(sb: dict, claims: dict) -> list[dict]:
    issues = []
    by_id = {c["id"]: c for c in claims.get("claims", [])}
    used = set()
    attributed = set()   # verified source-type claims already attributed earlier in the script
    for s in sb["scenes"]:
        for cid in s.get("claims", []):
            c = by_id.get(cid)
            if not c:
                issues.append(_issue("fail", "claims", f"unknown claim id {cid}", s["id"]))
                continue
            used.add(cid)
            if c["status"] == "unsupported":
                issues.append(_issue("fail", "claims", f"{cid} is unsupported and must not be narrated", s["id"]))
            if c["status"] in NEEDS_QUALIFIER_STATUS or c["type"] in NEEDS_QUALIFIER_TYPE:
                key = c["type"] if c["type"] in HEDGES else c["status"]
                phrases = HEDGES.get(key, []) + HEDGES.get(c["status"], [])
                if any(p in s["narration"] for p in phrases):
                    attributed.add(cid)
                elif cid in attributed and c["type"] in CARRY_TYPES and c["status"] == "verified":
                    pass   # attribution given earlier in the script carries forward
                else:
                    issues.append(_issue("fail", "claims",
                                         f"{cid} ({c['type']}/{c['status']}) needs an attribution/hedge phrase, "
                                         f"e.g. {phrases[:3]}", s["id"]))
        if not s.get("claims") and s.get("beat") not in ("reveal", "engagement", "hook", "secret-3", "transition"):
            issues.append(_issue("warn", "claims", "scene has no claim link — is it factual?", s["id"]))
    for cid, c in by_id.items():
        if not c.get("sources"):
            issues.append(_issue("fail", "claims", f"{cid} has no sources"))
        if cid not in used:
            issues.append(_issue("info", "claims", f"{cid} researched but not used"))
    return issues


def _sentences(text: str) -> list[str]:
    return [x.strip() for x in re.split(r"[.!?…]\s*", text) if len(x.strip()) > 3]


def lint_script(sb: dict, target_s: float | None = None) -> list[dict]:
    issues, seen = [], {}
    words = 0
    for s in sb["scenes"]:
        words += len(s["narration"].split())
        low = s["narration"].lower()
        for b in BANNED:
            if b.lower() in low:
                issues.append(_issue("fail", "lint", f"banned clickbait phrase: {b}", s["id"]))
        for sent in _sentences(s["narration"]):
            if sent in seen:
                issues.append(_issue("warn", "lint", f"repeated sentence (also in {seen[sent]}): {sent[:40]}", s["id"]))
            seen[sent] = s["id"]
    target = target_s or sb.get("target_duration_s")
    if target:
        lo, hi = words / WORDS_PER_MIN[1] * 60, words / WORDS_PER_MIN[0] * 60
        if lo > target * 1.05:
            issues.append(_issue("fail", "lint", f"{words} words ≈ {lo:.0f}–{hi:.0f} s, over target {target} s"))
        elif hi > target * 1.1:
            issues.append(_issue("warn", "lint", f"{words} words ≈ {lo:.0f}–{hi:.0f} s, may exceed target {target} s"))
    issues.append(_issue("info", "lint", f"{words} words, {len(sb['scenes'])} scenes"))
    return issues
