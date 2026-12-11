#!/usr/bin/env python3
"""Build every Ep1 production-preparation document from plan_data.py + characters.json.

Writes into <data>/projects/ep1-jambavan-krishna/plans/ (and copies to output/HKstories-ep1-prep/):
  01_character_specs.md        02_scene_visual_plan.md     03_reference_upload_checklist.md
  04_narration_timing_map.md   05_animation_transition_plan.md   06_sfx_plan.md
  07_reference_reuse_map.md    08_asset_checklist.md        validation.json
plus storyboard.json + claims.json (Mode B format, for `studio check`) in the project folder.

Timings are ESTIMATES until the user's narration exists (calm pace 13.5 Telugu letters/s, measured
pauses from the Chilli recording scaled up). Every cue is a narration word, so the real recording
re-times everything through studio.production.narration_sync without editing the plan.

  python3 poc/ep1/make_docs.py
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).parent))

from studio import config  # noqa: E402
from studio.production.narration_sync import letters  # noqa: E402

import plan_data as P  # noqa: E402

SLUG = "ep1-jambavan-krishna"
SPEC = json.loads((Path(__file__).with_name("characters.json")).read_text(encoding="utf-8"))
RATE = 13.5          # Telugu letters per second, calm storytelling pace (Chilli measured 15.7)
BREAK = 0.35         # pause at , — … inside a line
GAP = 0.7            # pause between lines
LEAD = 0.6           # silence before the first word
TAIL = 2.5           # end card hold after the last word
SFX_BANK = {         # name -> (how it is made, status)
    "whoosh": ("studio.production.music.whoosh (exists)", "ready"),
    "wind_low": ("filtered brown noise, slow LFO (numpy)", "to build"),
    "taiko_hit": ("pitched sine drop 90→45 Hz + noise click (like Chilli tone())", "to build"),
    "impact_body": ("low thump + short noise burst", "to build"),
    "shimmer": ("bank of high sine partials with random-free fixed phases, fade", "to build"),
    "shimmer_soft": ("shimmer at -6 dB, longer decay", "to build"),
    "sun_swell": ("rising filtered pad (music.py chord, 2 s swell)", "to build"),
    "crowd_murmur": ("band-passed noise bursts, 300-1200 Hz, no words", "to build"),
    "coins": ("short metallic pings (inharmonic partials), randomised by fixed seed", "to build"),
    "cloth_turn": ("short high-passed noise swish", "to build"),
    "hooves": ("3-beat low clicks at 6 Hz, fading out", "to build"),
    "whisper_layers": ("high-passed noise with syllable-like envelopes, NO voice", "to build"),
    "panel_pop": ("Chilli bubble pop (exists in poc/chilli_sample_build.sfx_bank)", "ready"),
    "footsteps_group": ("soft low clicks, several offset streams", "to build"),
    "footsteps_echo": ("clicks + feedback-delay echo", "to build"),
    "birds": ("short chirps: fast sine sweeps 3-5 kHz", "to build"),
    "lion_growl_far": ("low-passed rumble with AM 20-30 Hz (synthetic growl) — quality risk", "to build (risk)"),
    "heavy_step": ("very low thump + dust noise", "to build"),
    "cave_wind": ("wind_low + resonant band (cave tone)", "to build"),
    "shriek_stinger": ("musical stinger (dissonant strings-like pad hit), NOT a human scream", "to build"),
    "roar_bear": ("layered low growl (AM noise + saw 60-90 Hz, formant filter) — quality risk", "to build (risk)"),
    "rock_tumble": ("noise bursts with random-free fixed decays", "to build"),
    "heartbeat": ("two low thumps (lub-dub) at 60 bpm", "to build"),
    "metal_clash": ("inharmonic metallic partials, sharp attack", "to build"),
    "rock_smash": ("noise crack + low thump", "to build"),
    "tree_crack": ("crackle train + low creak", "to build"),
    "tick_roll": ("accelerating clicks", "to build"),
    "breath_heavy": ("low-passed noise breaths — no voice", "to build"),
    "choir_swell_synth": ("pad swell with vowel-like formants (synth, no voice)", "to build"),
    "waves_part": ("surf noise with rising sweep", "to build"),
    "stone_thuds": ("3 low thumps", "to build"),
    "fire_whoosh": ("crackle + whoosh", "to build"),
    "bell_temple": ("Chilli bell tone (exists) or 3-partial bell synth", "ready"),
    "festive_bells": ("bell_temple × 3, staggered", "to build"),
}


def est_line_dur(text: str) -> float:
    breaks = len(re.findall(r"[,—…]", text))
    return letters(text) / RATE + breaks * BREAK


def timing() -> tuple[dict, float]:
    t, out = LEAD, {}
    for lid, sc, opt, txt in P.LINES:
        d = est_line_dur(txt)
        out[lid] = {"scene": sc, "optional": opt, "text": txt, "start": round(t, 2), "end": round(t + d, 2),
                    "letters": letters(txt)}
        t += d + GAP
    return out, t - GAP + TAIL


def word_time(line: dict, word: str) -> float | None:
    i = line["text"].find(word)
    if i < 0:
        return None
    frac = letters(line["text"][:i]) / max(1, line["letters"])
    return round(line["start"] + frac * (line["end"] - line["start"]), 2)


def mmss(t: float) -> str:
    return f"{int(t // 60)}:{t % 60:05.2f}"


def all_shots():
    for sc in P.SCENES:
        for sh in sc["shots"]:
            yield sc, sh


def char_ref(ref: str) -> dict:
    if ref in SPEC["characters"]:
        return {"kind": "master", **SPEC["characters"][ref]}
    return {"kind": "minor", **P.MINOR[ref]}


def validate(T: dict) -> dict:
    v = {"errors": [], "warnings": [], "checks": []}
    # script integrity
    ids = [l[0] for l in P.LINES]
    v["checks"].append(f"{len(ids)} narration lines, ids unique: {len(set(ids)) == len(ids)}")
    used = [sh["line"] for _, sh in all_shots()]
    miss = [i for i in ids if i not in used]
    if miss:
        v["errors"].append(f"lines without a shot: {miss}")
    order = [ids.index(x) for x in used]
    if order != sorted(order):
        v["errors"].append("shots are not in script order")
    v["checks"].append(f"every line has ≥1 shot, shots in script order: {not miss and order == sorted(order)}")
    for sc, sh in all_shots():
        line = T[sh["line"]]
        if line["scene"] != sc["n"]:
            v["errors"].append(f"shot {sh['id']} uses {sh['line']} from scene {line['scene']}")
        for ref, _ in sh["chars"]:
            if ref not in SPEC["characters"] and ref not in P.MINOR:
                v["errors"].append(f"shot {sh['id']}: unknown character ref {ref}")
        for name, cue, *_ in sh["sfx"]:
            if name not in SFX_BANK:
                v["errors"].append(f"shot {sh['id']}: SFX '{name}' has no synthesis plan")
            if word_time(line, cue) is None:
                v["errors"].append(f"shot {sh['id']}: SFX cue '{cue}' is not in {sh['line']}")
        for label, cue, _ in sh["text"]:
            if word_time(line, cue) is None:
                v["errors"].append(f"shot {sh['id']}: text cue '{cue}' is not in {sh['line']}")
        if sh.get("optional") != (line["optional"] or None) and sh.get("optional", False) != line["optional"]:
            v["errors"].append(f"shot {sh['id']}: optional flag differs from its line")
        if "camera" not in sh or sh["camera"] in ("", "static"):
            v["warnings"].append(f"shot {sh['id']}: no camera motion")
    # identity lock: master characters
    for cid, c in SPEC["characters"].items():
        for word in ("identity", "seeds"):
            if not c.get(word):
                v["errors"].append(f"{cid}: missing {word}")
    v["checks"].append("SFX/text cue words all found in their narration line: "
                       + str(not any("cue" in e for e in v["errors"])))
    return v


def write(path: Path, text: str) -> None:
    path.write_text(text.rstrip() + "\n", encoding="utf-8")


def main() -> None:
    pdir = config.project_dir(SLUG)
    plans = pdir / "plans"
    plans.mkdir(parents=True, exist_ok=True)
    T, total = timing()
    req_total = sum(l["end"] - l["start"] + GAP for l in T.values() if not l["optional"]) - GAP + LEAD + TAIL
    v = validate(T)
    chars_dir = pdir / "characters"

    # ---------------------------------------------------------------- 01 character specs
    md = ["# HKstories Ep1 — Character identity specifications", "",
          "Locked identity strings (`poc/ep1/characters.json`). Every image of a character reuses its identity text "
          "verbatim, the same negative prompt and the same model (SSD-1B, Apache-2.0, local CPU). Seeds are fixed. "
          "Reference images: `characters/<id>/master_s<seed>.png` (portrait) and `sheet_s<seed>.png` "
          "(front / three-quarter / side turnaround). The chosen master per character is recorded in "
          "`characters/selection.json`.", "",
          f"**Style (all images):** {SPEC['style']}", "", f"**Negative (all images):** {SPEC['negative']}", ""]
    for cid, c in SPEC["characters"].items():
        md += [f"## {c['name']}  (`{cid}`)", "", f"**Identity prompt (locked):** {c['identity']}", "",
               f"**Master framing:** {c['master_scene']} · seeds {c['seeds']}", ""]
        md += [c.get("spec_md", "")] if c.get("spec_md") else []
    md += ["## Minor figures (not master-locked)", ""]
    for k, m in P.MINOR.items():
        md += [f"- **{m['name']}** (`{k}`): {m['spec']}  Prompt: {m['identity']}"]
    write(plans / "01_character_specs.md", "\n".join(md))

    # ---------------------------------------------------------------- 02 scene visual plan
    md = ["# HKstories Ep1 — Scene-wise visual plan (11 scenes, 25 shots)", "",
          "Format: YouTube Shorts-style vertical 1080×1920, 30 fps (same as the Chilli video). "
          "Captions = exact narration text, always on. Times are estimates until the narration is recorded.", ""]
    for sc in P.SCENES:
        md += [f"## Scene {sc['n']} — {sc['title']}", "",
               f"*Beat:* {sc['beat']} · *Music:* {sc['music']} · *Basis:* {sc['basis']}", ""]
        for sh in sc["shots"]:
            line = T[sh["line"]]
            opt = " *(optional line)*" if line["optional"] else ""
            md += [f"### Shot {sh['id']} — {sh['line']}{opt} · ≈{mmss(line['start'])}–{mmss(line['end'])}", "",
                   f"> {line['text']}", ""]
            chars = "; ".join(f"**{char_ref(r)['name']}** ({'master ref' if r in SPEC['characters'] else 'minor'}) — {pose}"
                              for r, pose in sh["chars"]) or "none (environment only)"
            md += [f"- **Characters:** {chars}",
                   f"- **Environment plate:** {sh['plate']}",
                   f"- **Layers / animation:** {sh['layers']}",
                   f"- **Camera:** {sh['camera']} · **Light:** {sh['light']}",
                   f"- **Composition:** {sh['comp']} · **Action:** {sh['action']}",
                   f"- **Transition in:** {sh['transition_in']}"]
            if sh["text"]:
                md.append("- **On-screen text:** " + "; ".join(f"“{a}” at “{b}” ({c})" for a, b, c in sh["text"]))
            if sh["sfx"]:
                md.append("- **SFX:** " + "; ".join(f"{n} at “{c}” (≈{mmss(word_time(line, c) + o)})" for n, c, o, g in sh["sfx"]))
            md += [f"- **Interpretation notes:** {sh['interp']}", ""]
    write(plans / "02_scene_visual_plan.md", "\n".join(md))

    # ---------------------------------------------------------------- 03 upload checklist
    sel_path = chars_dir / "selection.json"
    sel = json.loads(sel_path.read_text(encoding="utf-8")) if sel_path.exists() else {}
    md = ["# Scene reference upload / attach checklist", "",
          "For each shot: the reference images to attach when generating its character layers and plate. "
          "☑ = file exists in the project now; ☐ = still to make.", "",
          "| Shot | Reference images to use | Plate to generate | Status |", "|---|---|---|---|"]
    for sc, sh in all_shots():
        refs, ok = [], True
        for r, _ in sh["chars"]:
            if r in SPEC["characters"]:
                f = sel.get(r, {}).get("master")
                exists = bool(f) and (chars_dir / r / f).exists()
                ok &= exists
                refs.append(f"{'☑' if exists else '☐'} `characters/{r}/{f or 'master_s?.png'}`"
                            + (f" + `{sel[r]['sheet']}`" if sel.get(r, {}).get("sheet") else ""))
            else:
                refs.append(f"☐ {P.MINOR[r]['name']} (minor, prompt only)")
        if any(r == "jambavan" for r, _ in sh["chars"]) or any(r == "satrajit" for r, _ in sh["chars"]) \
                or "jewel" in sh["layers"].lower():
            f = sel.get("syamantaka", {}).get("master")
            refs.append(f"{'☑' if f else '☐'} `characters/syamantaka/{f or 'master_s61.png'}` (jewel prop)")
        md.append(f"| {sh['id']} | {'<br>'.join(refs) or '—'} | ☐ `scenes/{sh['id']}/plate.png` | "
                  f"{'refs ready, plate to make' if ok else 'refs missing'} |")
    write(plans / "03_reference_upload_checklist.md", "\n".join(md))

    # ---------------------------------------------------------------- 04 timing map
    md = ["# Scene-to-narration timing map (ESTIMATE — re-timed from the real recording)", "",
          f"Assumptions: {RATE} Telugu letters/s, {BREAK} s at each , — …, {GAP} s between lines, {LEAD} s lead-in, "
          f"{TAIL} s end-card hold. Chilli measured 15.7 letters/s (≈{(total - TAIL) * 13.5 / 15.7 + TAIL:.0f} s at that pace).", "",
          f"**Estimated length:** all 25 lines ≈ **{total:.1f} s** ({mmss(total)}); without the 4 optional lines ≈ "
          f"**{req_total:.1f} s** ({mmss(req_total)}).", "",
          "| Line | Scene | Start | End | Letters | Optional | Text |", "|---|---|---|---|---|---|---|"]
    for lid, l in T.items():
        md.append(f"| {lid} | {l['scene']} | {mmss(l['start'])} | {mmss(l['end'])} | {l['letters']} | "
                  f"{'yes' if l['optional'] else ''} | {l['text']} |")
    md += ["", "## Scene windows", "", "| Scene | Start | End | Lines |", "|---|---|---|---|"]
    for sc in P.SCENES:
        ls = [T[sh["line"]] for sh in sc["shots"]]
        md.append(f"| {sc['n']} {sc['title']} | {mmss(ls[0]['start'])} | {mmss(ls[-1]['end'])} | "
                  f"{', '.join(sh['line'] for sh in sc['shots'])} |")
    md += ["", "## How the real timing replaces this",
           "1. The user records the approved script (own voice). Nothing in the recording is edited: no pitch, speed or wording change, no inserted silence.",
           "2. `narration_sync.speech_segments` + `align` map each phrase of each line to the recording.",
           "3. Every shot starts at its line; every SFX/label starts at `word_time(line, cue)`; scenes stretch or shrink with the voice.",
           "4. Captions come from the exact script text (`subtitles.mode: captions`), cut at the measured phrase times."]
    write(plans / "04_narration_timing_map.md", "\n".join(md))

    # ---------------------------------------------------------------- 05 animation + transitions
    md = ["# Animation and transition plan", "",
          "No static slideshow: every shot has at least (a) a 2.5D depth-parallax camera move on its plate "
          "(`studio.production.parallax`, Depth Anything V2 Small, Apache-2.0), and (b) at least one animated layer "
          "(character cut-out move, light change, particles, panel reveal, counter or shake).", "",
          "## Technique per layer", "",
          "| Layer | How it is made | Tool |", "|---|---|---|",
          "| Environment plate | SSD-1B, environment-only prompt + style, 1080×1920 crop of 832×1216 → upscale | `studio.production.images` |",
          "| Character pose layer | SSD-1B **img2img from the chosen master** (keeps face/costume/colours), then matte | `poc/ep1/pose_layer.py` (exists; TESTED: identity + matte good, but the pose does NOT change at strength 0.6 — new full-body poses need a pose-control method, see readiness report) |",
          "| Matte (cut-out) | grey-background key + depth threshold (Depth Anything Small) + OpenCV edge cleanup | `parallax.depth_map` + opencv (installed) |",
          "| Motion | GSAP tweens of layer transforms/opacity/filter in a HyperFrames template (deterministic) | new template `comic-panels` (to build, reusing presenter2d's action list pattern) |",
          "| Particles / glow / dust / embers | CSS/SVG in the template, fixed seeds (no Math.random) | HyperFrames |",
          "| Text labels, day counter, source tags | Telugu serif in the template (Noto Serif Telugu, vendored) | HyperFrames |",
          "| Captions | exact script text, burned with `ass` filter + complex shaping | Phase 1 `render_final.py` |",
          "| End card | existing `end-screen` template | `hf_render.mjs end-screen` |", "",
          "## Shot list with motion and transitions", "",
          "| Shot | Camera | Animated layers | Transition in |", "|---|---|---|---|"]
    for sc, sh in all_shots():
        md.append(f"| {sh['id']} | {sh['camera']} | {sh['layers']} | {sh['transition_in']} |")
    md += ["", "## Continuity rules",
           "- Screen direction: Krishna enters/stands **left**, Jambavan **right** in every two-shot of scenes 6–9 (180° rule).",
           "- The jewel is always the brightest object and always the same prop image (`syamantaka`).",
           "- Jambavan: old design in all present-time shots; the younger design ONLY in 1a and 8b (sepia flashback).",
           "- Krishna never carries a flute; peacock feather always on the right side of the crown.",
           "- Lighting continuity: cave = warm orange from the jewel + cold blue fill; court = neutral daylight; flashback = sepia/gold.",
           "- No lip-sync on illustrated characters (speech is carried by narration and captions).",
           "- Source attribution on screen: 'శ్రీమద్భాగవతం ప్రకారం · 10.56' in 2a, then a small corner tag "
           "'భాగవతం 10.56–57' through scene 10; 'సంప్రదాయం' label on the Chavithi shot (10c); flashback label in 8b."]
    write(plans / "05_animation_transition_plan.md", "\n".join(md))

    # ---------------------------------------------------------------- 06 SFX plan
    md = ["# SFX and music plan", "",
          "All sound is synthesised locally (numpy, like the Chilli SFX bank) — no downloads, no licences, no voice-like "
          "sounds that could be mistaken for narration. The user's narration is never altered; music is ducked "
          "under it (sidechain) and the master is normalised to -14 LUFS / ≤ -1 dBTP "
          "(`studio.production.loudness.master`).", "",
          "| Shot | SFX | Cue word | ≈ time | Gain | Synthesis | Status |", "|---|---|---|---|---|---|---|"]
    for sc, sh in all_shots():
        line = T[sh["line"]]
        for n, c, o, g in sh["sfx"]:
            how, st = SFX_BANK[n]
            md.append(f"| {sh['id']} | {n} | {c} | {mmss(word_time(line, c) + o)} | {g} | {how} | {st} |")
    md += ["", "## Music by scene", "", "| Scene | Music |", "|---|---|"]
    md += [f"| {sc['n']} | {sc['music']} |" for sc in P.SCENES]
    md += ["", "Music source: `studio.production.music.ambient` (moods devotional / mystery exist); a battle-percussion loop "
           "and the single held chord for scene 8 are to build in the same module style."]
    write(plans / "06_sfx_plan.md", "\n".join(md))

    # ---------------------------------------------------------------- 07 reuse map
    use: dict[str, list[str]] = {}
    for sc, sh in all_shots():
        for r, _ in sh["chars"]:
            use.setdefault(r, []).append(sh["id"])
        if "jewel" in (sh["layers"] + sh["plate"]).lower() or any(r in ("satrajit",) for r, _ in sh["chars"]):
            use.setdefault("syamantaka", []).append(sh["id"])
    plates: dict[str, list[str]] = {}
    for sc, sh in all_shots():
        key = re.sub(r",? no people.*$", "", sh["plate"]).split(",")[0]
        plates.setdefault(key, []).append(sh["id"])
    md = ["# Image / reference reuse map", "", "## Character references → shots", "",
          "| Reference | Kind | Used in shots | Count |", "|---|---|---|---|"]
    for r, shots in sorted(use.items(), key=lambda x: -len(x[1])):
        kind = "master (locked)" if r in SPEC["characters"] else "minor"
        md.append(f"| {r} | {kind} | {', '.join(dict.fromkeys(shots))} | {len(set(shots))} |")
    md += ["", "## Environment plates that can be shared", "", "| Plate (first words) | Shots |", "|---|---|"]
    md += [f"| {k} | {', '.join(v)} |" for k, v in plates.items()]
    md += ["", "Shared sets: the cave chamber (6a, 6c, 9a, 9b, 9c) is ONE plate re-framed by camera; the cave arena "
           "(7a, 8a) one plate; the Dwaraka court (3a, 10a, 10b) one plate. This keeps sets consistent and saves "
           "≈ 8 generations."]
    write(plans / "07_reference_reuse_map.md", "\n".join(md))

    # ---------------------------------------------------------------- 08 asset checklist
    narr = list((pdir / "audio").glob("*.wav")) + list((pdir / "audio").glob("*.mp3")) if (pdir / "audio").exists() else []
    masters = {cid: sorted(p.name for p in (chars_dir / cid).glob("master_s*.png")) for cid in SPEC["characters"]}
    sheets = {cid: sorted(p.name for p in (chars_dir / cid).glob("sheet_s*.png")) for cid in SPEC["characters"]}
    rows = [("User's Telugu narration (approved script, own voice)", "audio/", bool(narr), "**BLOCKER — user records it**"),
            ("Master character references (6)", "characters/*/master_s*.png", all(masters.values()), "generated here"),
            ("Turnaround sheets (5)", "characters/*/sheet_s*.png",
             all(v for k, v in sheets.items() if not SPEC['characters'][k].get('no_sheet')), "generated here"),
            ("Chosen master per character", "characters/selection.json", sel_path.exists(), "chosen after review"),
            ("Environment plates (≈ 19 unique)", "scenes/<shot>/plate.png", False, "next milestone"),
            ("Character pose layers (≈ 30)", "scenes/<shot>/<char>.png", False, "BLOCKED on method: img2img keeps identity but not new poses (tested)"),
            ("Minor figures (Prasena, nurse, boy, Ugrasena)", "scenes/<shot>/", False, "next milestone"),
            ("SFX bank (34 sound types, 48 cues)", "sfx/", False, f"{sum(1 for s in SFX_BANK.values() if s[1] == 'ready')} exist, rest to synthesise"),
            ("Music beds (devotional, mystery, battle, held chord)", "music/", False, "2 moods exist in music.py; 2 to build"),
            ("Comic-panel HyperFrames template", "templates/hyperframes/comic-panels", False, "to build"),
            ("End screen", "templates/hyperframes/end-screen", True, "exists"),
            ("Fonts (Noto Serif/Sans Telugu)", "assets/fonts", True, "exists"),
            ("Captions (exact script)", "plans/04 + script", True, "text ready; times from recording")]
    md = ["# Required vs missing assets", "", "| Asset | Location | Present | Note |", "|---|---|---|---|"]
    md += [f"| {a} | `{b}` | {'✅' if c else '❌'} | {d} |" for a, b, c, d in rows]
    md += ["", "Master files present: " + ", ".join(f"{k}: {len(v)}" for k, v in masters.items()),
           "", "Sheet files present: " + ", ".join(f"{k}: {len(v)}" for k, v in sheets.items())]
    write(plans / "08_asset_checklist.md", "\n".join(md))

    # ---------------------------------------------------------------- Mode B storyboard + claims (for studio check)
    claims = {"slug": SLUG, "claims": []}
    cid_by_scene = {}
    for sc in P.SCENES:
        if sc["basis"] == "-" or sc["beat"] == "hook":
            continue
        cid = f"C{sc['n']:02d}"
        cid_by_scene[sc["n"]] = cid
        claims["claims"].append({"id": cid, "text": sc["title"], "type": "scriptural-account", "status": "verified",
                                 "sources": [{"title": "Śrīmad Bhāgavatam, Skandha 10 (GRETIL Sanskrit e-text)",
                                              "url": "https://gretil.sub.uni-goettingen.de/gretil/1_sanskr/3_purana/bhagp/bhp_10u.htm",
                                              "locator": sc["basis"]}]})
    sb = {"slug": SLUG, "title": "జాంబవంతుడు vs కృష్ణుడు — శమంతకమణి కథ", "format": "shorts", "language": "te",
          "target_duration_s": 120, "scenes": []}
    for sc, sh in all_shots():
        line = T[sh["line"]]
        sb["scenes"].append({"id": f"s{sh['id']}", "beat": sc["beat"], "narration": line["text"],
                             "claims": [cid_by_scene[sc["n"]]] if sc["n"] in cid_by_scene else [],
                             "optional": line["optional"],
                             "visual": {"source": "missing", "need": f"plate + layers for shot {sh['id']} (see plans/02)",
                                        "characters": [r for r, _ in sh["chars"]]},
                             "est_duration_s": round(line["end"] - line["start"] + GAP, 2)})
    (pdir / "storyboard.json").write_text(json.dumps(sb, ensure_ascii=False, indent=2), encoding="utf-8")
    (pdir / "claims.json").write_text(json.dumps(claims, ensure_ascii=False, indent=2), encoding="utf-8")

    v["timing"] = {"all_lines_s": round(total, 1), "required_only_s": round(req_total, 1)}
    (plans / "validation.json").write_text(json.dumps(v, ensure_ascii=False, indent=2), encoding="utf-8")

    out = ROOT / "output" / "HKstories-ep1-prep"
    out.mkdir(parents=True, exist_ok=True)
    for f in plans.glob("*.md"):
        shutil.copyfile(f, out / f.name)
    print(json.dumps(v, ensure_ascii=False, indent=1))
    print(f"[ep1] plans -> {plans}  (copies in {out})")


if __name__ == "__main__":
    main()
