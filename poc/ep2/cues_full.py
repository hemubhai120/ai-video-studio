#!/usr/bin/env python3
"""Ep2 full cue sheet (sound design) from scenes_full.SUBS: one cue per caption line, measured times.

Music: gentle violin / flute beds that follow the story (no drums, no orchestral hits), ducked under the voice;
soft ambience; few action sounds, snapped to pauses (sfx_policy "pause") or kept 18 dB under the voice. The lake
segment reuses the reviewed lake cue sheet (cuesheet_lake.json) with its sounds 4 dB softer and the tense
orchestral bed replaced by violin.

  python3 poc/ep2/cues_full.py   -> <data>/projects/ep2-yaksha-prashna/cinematic/cuesheet_full.json
"""
from __future__ import annotations

import copy
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("HKSTORIES_DATA", str(ROOT / "data"))
sys.path.insert(0, str(Path(__file__).parent))
import scenes_full as SF  # noqa: E402

PD = Path(os.environ["HKSTORIES_DATA"]) / "projects/ep2-yaksha-prashna"
CIN = PD / "cinematic"

# (from time, music style, mood, db): the bed changes only at these story turns (crossfaded)
MUSIC = [(0.0, "violin", "sad", -17), (33.0, "flute", "peaceful", -17), (72.0, "violin", "sad", -18),
         (127.8, "flute", "peaceful", -18), (174.4, "violin", "peaceful", -17), (235.4, "flute", "peaceful", -17)]
AMB = [(0.0, [("ph_amb_lake", -28)]), (33.0, [("ph_amb_forest", -27)]), (63.3, None),  # None = lake sheet
       (111.7, [("ph_amb_mystic", -29), ("ph_amb_lake", -30)]), (133.5, [("ph_amb_mystic", -31)]),
       (174.4, [("ph_amb_lake", -29)]), (235.4, [("ph_amb_forest", -30)]), (247.7, [])]
SFX = {  # caption start time -> [(asset, word, db, offset, action)]
    47.94: [("ph_sfx_footsteps_grass", "పరుగెత్తారు", -16, 0.0, "the brothers run after the deer")],
    51.49: [("ph_tr_whoosh", "కనిపించలేదు", -22, 0.2, "the deer vanishes into the mist")],
    127.83: [("ph_sfx_divine_shimmer", "ప్రత్యక్షమయ్యాడు", -16, 0.0, "the Yaksha appears")],
    174.60: [("ph_sfx_divine_shimmer", "సంతోషించాడు", -20, 0.0, "the Yaksha is pleased")],
    219.61: [("ph_sfx_divine_shimmer", "నిజరూపం", -14, 0.0, "the true form is revealed")],
    228.03: [("ph_sfx_divine_shimmer", "బతికించాడు", -16, 0.2, "the four brothers are revived")],
}


REAL = {"ph_sfx_footsteps_grass": "fs_footsteps_grass", "ph_sfx_water_scoop": "fs_water_splash_small",
        "ph_sfx_water_splash": "fs_water_splash_small", "ph_sfx_body_fall": "fs_body_fall_1",
        "ph_sfx_bow_twang": "fs_longbow_release", "ph_sfx_arrows": "fs_arrow_whoosh", "ph_sfx_thunder": "fs_distant_thunder",
        "ph_sfx_divine_shimmer": "fs_shimmer", "ph_amb_forest": "fs_amb_forest_birds", "ph_amb_lake": "fs_amb_lake_waves",
        "ph_amb_wind": "fs_amb_gentle_wind"}


def at(table, t):
    cur = table[0][1:] if len(table[0]) > 2 else table[0][1]
    for row in table:
        if t + 1e-6 >= row[0]:
            cur = row[1:] if len(row) > 2 else row[1]
    return cur


def main() -> None:
    lake = json.loads((CIN / "cuesheet_lake.json").read_text())
    by_t0 = {round(c["t0"], 1): c for c in lake["cues"]}
    cs = {k: copy.deepcopy(lake[k]) for k in ("version", "language", "narration", "defaults")}
    cs["title"] = "Ep2 Yaksha Prashna — full narration (0–277.4 s)"
    cs["notes"] = ("Times = measured sentence boundaries of the recording. Text = recorded wording (best reading). "
                   "Gentle violin/flute beds; sounds are local generated placeholders (generated-local licence).")
    cs["defaults"].update({"music": {"style": "violin", "mood": "sad"}, "music_db": -17, "duck_db": 9, "ambience_db": -28,
                           "crossfade_s": 3.0})
    cues, last_m, last_a = [], None, "x"
    for i, (t0, t1, text) in enumerate(SF.SUBS, 1):
        shot = next((s[0] for s in SF.SHOTS if s[1] <= t0 + 0.3 < s[2]), SF.SHOTS[-1][0])
        c = {"id": f"C{i:02d}", "t0": t0, "t1": t1, "text": text, "timing": "measured", "shot": shot}
        src = by_t0.get(round(t0, 1)) if 63.3 <= t0 < 111.8 else None
        if src:                                                   # reviewed lake cue, softened
            for s in src.get("sfx", []):
                if "impact" in s["asset"]:
                    continue                                  # QC: too close to the voice; dropped
                s = dict(s); s["db"] = s.get("db", cs["defaults"]["sfx_db"]) - 4
                c.setdefault("sfx", []).append(s)
        m = at(MUSIC, t0)
        if m != last_m:
            c["music"] = {"style": m[0], "mood": m[1], "db": m[2]}; last_m = m
        a = at(AMB, t0)
        if a is None:
            if src and src.get("ambience"):
                c["ambience"] = [{"asset": x["asset"], "db": x["db"] - 3} for x in src["ambience"]]; last_a = "lake"
        elif a != last_a:
            c["ambience"] = [{"asset": k, "db": d} for k, d in a]; last_a = a
        for k, w, d, off, act in SFX.get(t0, []):
            c.setdefault("sfx", []).append({"asset": k, "word": w, "db": d, "offset_s": off, "action": act})
        cues.append(c)
    for c in cues:                                               # real CC0 recordings (Openverse/Freesound) where found
        for lst in (c.get("sfx", []), c.get("ambience", [])):
            for x in lst:
                x["asset"] = REAL.get(x["asset"], x["asset"])
        if c["t0"] >= 47.9 and c["t0"] < 51.0:
            for x in c.get("sfx", []):
                x["asset"] = "fs_running_grass" if "footsteps" in x["asset"] else x["asset"]
        if c["t0"] in (127.83, 174.60, 228.03):
            for x in c.get("sfx", []):
                x["asset"] = "fs_singing_bowl_soft"
    for c in cues:
        for x in c.get("sfx", []):
            if x["asset"] in ("fs_footsteps_grass", "fs_running_grass"):
                x["db"] = x.get("db", -10) - 8              # real footsteps are bright; QC wants 18 dB under the voice
    for c in cues:                                               # QC: 10 s of steps under continuous speech
        if c["t0"] == 88.39:
            c["sfx"] = [x for x in c.get("sfx", []) if "footsteps" not in x["asset"]]
    falls = [x for c in cues for x in c.get("sfx", []) if x["asset"] == "fs_body_fall_1"]
    for i, x in enumerate(falls):
        x["asset"] = ("fs_body_fall_1", "fs_body_fall_3")[i % 2]
    cs["cues"] = cues
    out = CIN / "cuesheet_full.json"
    out.write_text(json.dumps(cs, indent=2, ensure_ascii=False), encoding="utf-8")
    print(out, len(cues), "cues")


if __name__ == "__main__":
    main()
