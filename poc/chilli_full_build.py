"""Chilli Short — FULL video (all 16 lines) in the approved v6 animation style.

Same pipeline as poc/chilli_sample_build.py (approved sample), for the whole narration:
  * the project's own narration (fullvoice/source.wav, the user's upload) is the only voice, unchanged in timing
    (GAPS empty: no inserted silence); a cold open (chilli bite) plays before the first word,
  * every action, label, panel, effect and subtitle is anchored to the aligned phrases of the recording,
  * lines s14+s15 reuse the approved sample plan unchanged (chilli_sample_build.plan without its opening/ending),
  * produce.py (ducked generated music, generated effects, burned subtitles, badge) + voice-preserving master.
Read-only towards the project/job. Output: <data root>/poc/chilli-full/.

  python3 poc/chilli_full_build.py [project dir] [--plan-only]    # default: the active chilli job's project
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from studio import config  # noqa: E402
from studio.production import branding, loudness, music, subtitles  # noqa: E402
from studio.production import narration_sync as ns  # noqa: E402
import lipsync  # noqa: E402
import chilli_sample_build as smp  # noqa: E402

SR = smp.SR
IDS = [f"s{i:02d}" for i in range(1, 17)]
T0, TAIL = 4.75, 3.7               # cold open before the first word; end card after the last word
GAPS: dict[int, float] = {}         # no inserted pauses: the recording's own timing
TIP = 26                            # first phrase of s14 (the approved sample plan starts here)
SLUG = "chilli-full"

LABELS = {**smp.LABELS,
          "stop": {"text": "ఆగండి!", "color": "#d81f1f"},
          "fact": {"text": "కొత్త ఫ్యాక్ట్", "color": "#2f80ed"},
          "mouth": {"text": "నోరు మండుతోందా?", "color": "#d81f1f"},
          "nofire": {"text": "నోట్లో అసలు మంట లేదు", "color": "#2f80ed"},
          "fooled": {"text": "మెదడు మోసపోతోంది!", "color": "#c2185b"},
          "tipsoon": {"text": "చిట్కా వస్తోంది… 💡", "color": "#f29e1f"},
          "watch": {"text": "చివరి వరకు చూడండి", "color": "#1f8a5b"},
          "caps": {"text": "క్యాప్సైసిన్ = ఘాటుకు కారణం", "color": "#c0392b"},
          "sensor": {"text": "వేడి సెన్సార్ (TRPV1)", "color": "#2f80ed"},
          "alarm": {"text": "43°C → అలారం! 🔔", "color": "#d81f1f"},
          "on": {"text": "క్యాప్సైసిన్ సెన్సార్‌ను ఆన్ చేస్తుంది", "color": "#c0392b"},
          "nohot": {"text": "అసలు వేడి: లేదు ✓", "color": "#1f8a5b"},
          "brainburn": {"text": "మెదడు: కాలిపోతోంది!", "color": "#c2185b"},
          "sweat": {"text": "చెమట = శరీరం కూలింగ్", "color": "#2f80ed"},
          "julius": {"text": "డేవిడ్ జూలియస్ · నోబెల్ 2021", "color": "#b8860b"},
          "twist": {"text": "ట్విస్ట్!", "color": "#7b2cbf"},
          "ours": {"text": "మిరపకాయ మనదేనా?", "color": "#7b2cbf"},
          "years": {"text": "~500 ఏళ్ల క్రితం · 16వ శతాబ్దం", "color": "#8a5a00"},
          "route": {"text": "అమెరికా → గోవా", "color": "#d81f1f"},
          "pepper": {"text": "ఘాటు కోసం: మిరియాలు", "color": "#3a2a1a"},
          "ap": {"text": "నం.1 మిర్చి రాష్ట్రం: ఆంధ్రప్రదేశ్", "color": "#c45f00"},
          "guntur": {"text": "గుంటూరు మిర్చి యార్డ్", "color": "#d81f1f"},
          "asia": {"text": "ఆసియాలోనే అతిపెద్ద ఎండు మిర్చి మార్కెట్", "color": "#8a1022"},
          "curd": {"text": "పెరుగన్నం తప్పనిసరా? 🤔", "color": "#2f80ed"},
          "comment": {"text": "కామెంట్‌లో చెప్పండి 💬", "color": "#2f80ed"},
          "follow": {"text": "Follow HKstories", "color": "#d81f1f"}}


def plan(c: list[dict]) -> tuple[list[dict], list[tuple[str, float, float]]]:
    """Whole-video actions + effects (clip times); "src" says what each time is based on (see the sample)."""
    act, sfx = [], []

    def w(i, word, where=0.0):
        return ns.word_time(c, i, word, where), f"word:{word}"

    def A(t, do, src="phrase", **k):
        if isinstance(t, tuple):
            t, src = t
        act.append({"t": round(t, 3), "do": do, "src": src, **k})

    X = lambda name, t, vol: sfx.append((name, round(t, 3), vol))
    sh = lambda tw, d: (tw[0] + d, tw[1])
    S, E = (lambda i: c[i]["start"]), (lambda i: c[i]["end"])
    cur = {"lab": None}

    def L(t, name):                      # one label at a time: the previous one fades as the next pops
        tt = t[0] if isinstance(t, tuple) else t
        if cur["lab"]:
            A((tt - .2, t[1] if isinstance(t, tuple) else "phrase"), f"unlabel:{cur['lab']}")
        A(t, f"label:{name}"); cur["lab"] = name

    def UL(t):
        if cur["lab"]:
            A(t, f"unlabel:{cur['lab']}"); cur["lab"] = None

    A(0, "set", "open", v={"okOn": 0, "molOn": 0, "carry": 1, "g_tongue": 1, "g_thermo": 1, "tagN": 7})
    # ---- cold open: pick, show, bite, burn (identical to the approved sample) ----
    smp.cold_open(A, X, pant_until=E(1))
    # s01 "ఆగండి ఆగండి! స్క్రోల్ చేయకండి… ఈరోజు ఒక కొత్త ఫ్యాక్ట్‌తో ..." — still burning, palm up: "stop!"
    A(S(0) - .05, "stop", dur=E(1) - S(0)); L(w(0, "ఆగండి"), "stop")
    L(w(2, "కొత్త"), "fact"); A(w(2, "వచ్చేశాను"), "nod")
    # s02 "కారం తిన్నప్పుడు నోరు మండిపోతుంది కదా?" — flare-up
    L(sh(w(3, "నోరు"), -.1), "mouth"); A(w(3, "మండిపోతుంది"), "stillHot")
    # "నిజానికి మీ నోట్లో ఏదీ కాలట్లేదు…" — close-up of the tongue: heat sensor reads a normal 37 °C
    A(S(4) - .3, "bubbleOn"); A(w(4, "కాలట్లేదు"), "tw", v={"calm": .55}, dur=.6); L(w(4, "కాలట్లేదు"), "nofire")
    # "మీ మెదడు మోసపోతోంది!" — X-ray brain on his head, confused
    A(S(5) - .1, "tw", v={"brain": 1, "brainQ": 1}, dur=.35); L(w(5, "మెదడు"), "fooled")
    # s03 "ఎలాగో చెప్తాను. చివర్లో ... చిట్కా కూడా ఉంది — చివరి వరకు చూడండి."
    A(S(6) - .1, "bubbleOff"); A(S(6), "nod"); A(E(6), "tw", v={"brain": 0, "brainQ": 0}, dur=.35)
    A(sh(w(7, "చిట్కా"), -.1), "tip", dur=1.3); L(w(7, "చిట్కా"), "tipsoon")
    A(S(8) - .05, "point", dur=E(8) - S(8)); L(S(8), "watch")
    # s04 "మిరపకాయలో క్యాప్సైసిన్ అనే రసాయనం ఉంటుంది." — chilli -> capsaicin molecule; the heat has eased
    A(S(9) - .5, "panel", show=["g_mol"], tag=1); A(S(9) - .3, "bubbleOn"); A(S(9), "tw", v={"calm": .75}, dur=1.0)
    A(sh(w(9, "క్యాప్సైసిన్"), -.1), "tw", v={"molPop": 1}, dur=.5, ease="back.out(1.6)"); L(w(9, "క్యాప్సైసిన్"), "caps")
    # s05 "మన నోట్లోని నరాలకు వేడిని గుర్తించే సెన్సార్లు ఉంటాయి." — tongue + sensors (closed, green) + thermometer
    A(S(10) - .3, "panel", show=["g_tongue", "g_thermo"], tag=7); A(S(10), "credit")
    L(w(10, "సెన్సార్లు"), "sensor")
    # "సుమారు 43 డిగ్రీల వేడి తగిలితే అవి అలారం మోగిస్తాయి." — temperature climbs to 43, gates open red, bell rings
    t43 = w(11, "43")
    A(sh(t43, -.1), "tw", v={"temp": 43}, dur=max(.6, w(11, "తగిలితే", 1)[0] - t43[0] + .1), ease="power1.inOut")
    ta = w(11, "అలారం")
    A(sh(ta, -.15), "tw", v={"carry": 0}, dur=.4); A(ta, "tw", v={"bell": 1}, dur=.15); L(ta, "alarm")
    A((S(12) - .2, "phrase"), "tw", v={"bell": 0}, dur=.2)
    X("alarm", E(11) + .05, 1.0)                       # beeps in the pause, while the bell is still ringing
    # s06 "క్యాప్సైసిన్ సరిగ్గా ఆ సెన్సార్లనే ఆన్ చేస్తుంది." — reset to 37/green, capsaicin docks, sensors switch on
    A(S(12) - .15, "tw", v={"temp": 37, "carry": 1}, dur=.3); A(S(12) + .2, "set", v={"molOn": 1})
    tc0, ton = w(12, "క్యాప్సైసిన్"), w(12, "ఆన్")
    A((tc0[0] + .25, tc0[1]), "tw", v={"carry": 0}, dur=max(.6, ton[0] - tc0[0] - .25), ease="power1.inOut")   # molecules come in and dock
    L(ton, "on")
    # "అందుకే అసలు వేడి లేకపోయినా," — the thermometer still says 37
    L(w(13, "అసలు"), "nohot")
    # "మెదడు నోరు కాలిపోతోంది అనుకుంటుంది." — brain thinks it burns: flames on the brain, flare-up
    A(S(14) - .1, "tw", v={"brain": 1, "brainHot": 1}, dur=.35); L(w(14, "కాలిపోతోంది"), "brainburn")
    A(w(14, "కాలిపోతోంది"), "tw", v={"calm": .25}, dur=.4); A(sh(w(14, "కాలిపోతోంది"), .05), "stillHot")
    # s07 "అందుకే చెమటలు పడతాయి — శరీరం తనను తాను చల్లబరచుకోవడానికి ప్రయత్నిస్తుంది."
    A(S(15) - .2, "bubbleOff"); A(S(15), "tw", v={"brain": 0, "brainHot": 0}, dur=.35)
    A(sh(w(15, "చెమటలు"), -.1), "sweat"); A(w(15, "చెమటలు"), "brow"); L(S(16), "sweat")
    A(w(16, "చల్లబరచుకోవడానికి"), "fan", dur=E(16) - w(16, "చల్లబరచుకోవడానికి")[0] - .2)
    # s08 "... డేవిడ్ జూలియస్‌కు 2021లో నోబెల్ బహుమతి వచ్చింది." — Nobel medal close-up
    A(S(17) - .45, "panel", show=["g_medal"], tag=2); A(S(17) - .3, "bubbleOn"); A(S(17), "tw", v={"calm": .8}, dur=1.2)
    L(w(17, "డేవిడ్"), "julius"); A(sh(w(17, "2021"), -.2), "zoomBubble", dur=1.8); A(w(17, "నోబెల్"), "nod")
    # s09 "ఇప్పుడు ఒక ట్విస్ట్! మిరపకాయ అసలు మన దేశానిదే కాదు." — surprise, world map, head shake
    tt = w(18, "ట్విస్ట్")
    A(sh(tt, -.1), "tw", v={"lShock": 1, "shock": .6}, dur=.25, ease="power3.out"); L(tt, "twist")
    A((E(18) + .05, "phrase"), "tw", v={"lShock": 0, "shock": 0}, dur=.35)
    A(S(19) - .3, "panel", show=["g_world"], tag=3); L(S(19), "ours"); A(w(19, "మన"), "tw", v={"wQ": 1}, dur=.3)
    A(w(19, "కాదు"), "no")
    # s10 "సుమారు ఐదు వందల ఏళ్ల క్రితం, పోర్చుగీస్ వ్యాపారులు అమెరికా ఖండం నుండి గోవాకు తీసుకొచ్చారు."
    A(S(20), "tw", v={"wQ": 0, "wAm": 1}, dur=.3); L(w(20, "ఐదు"), "years")
    tam, tgo = w(21, "అమెరికా"), w(21, "గోవాకు", 1)
    A(sh(tam, -.1), "tw", v={"route": 1}, dur=tgo[0] - tam[0] + .1, ease="power1.inOut"); A(sh(tgo, -.1), "tw", v={"wGoa": 1}, dur=.3)
    A(sh(tam, -.3), "zoomBubble", dur=tgo[0] - tam[0] + .9); L(tam, "route")
    # s11 "అంతకుముందు మన వంటల్లో ఘాటు కోసం మిరియాలు వాడేవాళ్లు." — peppercorns (before) -> chilli (after)
    A(S(22) - .3, "panel", show=["g_pepper"], tag=4); L(w(22, "మిరియాలు"), "pepper")
    A(w(22, "వాడేవాళ్లు", 1), "tw", v={"pep": 1}, dur=.4, ease="back.out(1.6)")
    # s12 "... దేశంలో అత్యధికంగా మిర్చి పండించే రాష్ట్రం మన ఆంధ్రప్రదేశ్." — India map, AP lights up
    A(S(23) - .3, "panel", show=["g_india"], tag=5)
    tap = w(23, "ఆంధ్రప్రదేశ్")
    A(sh(tap, -.1), "tw", v={"apOn": 1}, dur=.35); L(tap, "ap"); A(sh(tap, .1), "nod")
    # s13 "గుంటూరు మిర్చి యార్డ్ — ఆసియాలోనే అతిపెద్ద ఎండు మిర్చి మార్కెట్!" — zoom into AP, Guntur pin
    tg = w(24, "గుంటూరు")
    A(sh(tg, -.2), "tw", v={"apZoom": 1}, dur=.8); A(sh(tg, .2), "tw", v={"pin": 1}, dur=.35, ease="back.out(2)"); L(tg, "guntur")
    A(sh(tg, -.2), "zoomBubble", dur=E(25) - tg[0] - .3); L(w(25, "ఆసియాలోనే"), "asia")
    # s14 + s15: the approved sample plan, after resetting the close-up to the tongue; the burn comes back first
    A(E(25) + .05, "bubbleOff"); UL(E(25) + .05)
    A(E(25) + .45, "set", v={"g_tongue": 1, "g_thermo": 0, "g_india": 0, "tagN": 0, "molOn": 1, "carry": 0, "okOn": 1, "bell": 0})
    A(S(TIP) - .1, "reheat"); X("fire", S(TIP) - .1 - .28, .45)
    a2, s2 = smp.plan(c[TIP:TIP + 7], opening=False, ending=False)
    act += a2; sfx += s2
    # s16 "మీ ఇంట్లో కారం తర్వాత పెరుగన్నం తప్పనిసరా? కామెంట్‌లో చెప్పండి. ... HKstories ని ఫాలో అవ్వండి!"
    A(S(33) - .45, "unlabel:protein")
    A(S(33) - .45, "panel", show=["g_curd"], tag=6); A(S(33) - .3, "bubbleOn"); L(w(33, "పెరుగన్నం"), "curd")
    A(w(33, "తప్పనిసరా"), "think", dur=E(33) - w(33, "తప్పనిసరా")[0])
    A(S(34), "tw", v={"com": 1}, dur=.35, ease="back.out(2)"); L(S(34), "comment"); A(S(34) + .05, "point", dur=E(34) - S(34))
    A(S(35) + .1, "bubbleOff"); A(sh(w(35, "ఫాలో"), -.1), "thumb"); L(w(35, "ఫాలో"), "follow")
    A(E(35) + 1.2, "endcard", "after:thumb")
    return sorted(act, key=lambda a: a["t"]), sorted(sfx, key=lambda s: s[1])


def credits(c: list[dict], sc: dict) -> list:
    """Source line per section (shown top-right while that part is narrated)."""
    src = lambda i: sc[i].get("visual", {}).get("vars", {}).get("source", "")
    return [[c[10]["start"], src("s05")], [c[17]["start"], src("s08")], [c[18]["start"], ""], [c[20]["start"], src("s10")],
            [c[22]["start"], ""], [c[23]["start"], src("s12")], [c[24]["start"], src("s13")], [c[TIP]["start"], src("s14")],
            [c[30]["start"], src("s15")], [c[33]["start"], ""]]


def sfx_bank() -> dict:
    bank = smp.sfx_bank()
    beep = np.concatenate([np.concatenate([smp.tone(1250, 1250, .09, 3, .8), np.zeros(int(.05 * SR))]) for _ in range(3)])
    bank["alarm"] = beep
    return bank


def path_d(svg: Path) -> str:
    return re.search(r'<path[^>]* d="([^"]+)"', svg.read_text()).group(1)


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    plan_only = "--plan-only" in sys.argv          # timing.json + vars.json only (for the checks), no render
    pdir = Path(args[0]) if args else smp.find_project()
    out = config.data_root() / "poc" / SLUG
    if out.exists():
        shutil.rmtree(out)
    for d in ("audio", "clips", "sfx", "music", "subs", "branding"):
        (out / d).mkdir(parents=True, exist_ok=True)
    sb = json.loads((pdir / "storyboard.json").read_text(encoding="utf-8"))
    scenes = {s["id"]: s for s in sb["scenes"]}
    narr = ns.project_narration(pdir, IDS)
    x, sr, _ = ns.load_lines(narr, IDS)
    phr = [p for i in IDS for p in ns.phrases(scenes[i]["narration"])]
    segs = ns.speech_segments(x, sr)
    al = ns.align(phr, segs)
    x2, al2, inserted = ns.insert_pauses(x, sr, al, GAPS)
    ns.write_wav(out / "audio/narration.wav", x2, sr)
    c = ns.shift(al2, T0)
    dur = round(c[-1]["end"] + TAIL, 2)

    t = time.time()
    mouth = ns.clean_mouth(lipsync.mouth_cues(out / "audio/narration.wav", offset=T0), c)
    lip_s = time.time() - t
    actions, sfx = plan(c)
    sfx = smp.duck_sfx(sfx, c)
    speech = [[p["start"], p["end"]] for p in c]
    cr = credits(c, scenes)
    maps = pdir / "maps"
    (out / "timing.json").write_text(json.dumps({"narration": narr, "ids": IDS, "phrases": c, "inserted_pauses": inserted, "actions": actions,
                                                 "t0": T0, "sfx": sfx, "credits": cr, "duration": dur}, ensure_ascii=False, indent=1), encoding="utf-8")
    vars_ = {"mouth": json.dumps(mouth), "actions": json.dumps(actions, ensure_ascii=False),
             "labels": json.dumps(LABELS, ensure_ascii=False), "speech": json.dumps(speech),
             "credit": "", "credits": json.dumps(cr, ensure_ascii=False),
             "geo": (maps / "world/world.json").read_text(), "geoIN": (maps / "india/india.json").read_text(),
             "mapLand": path_d(maps / "world/land.svg"), "mapIndiaW": path_d(maps / "world/india.svg"),
             "mapIndia": path_d(maps / "india/india.svg"), "mapAP": path_d(maps / "india/state_andhra_pradesh.svg")}
    (out / "vars.json").write_text(json.dumps(vars_, ensure_ascii=False), encoding="utf-8")
    if plan_only:
        print(f"plan: {len(actions)} actions, {len(sfx)} effects, {dur} s -> {out}")
        return
    t = time.time()
    subprocess.run(["node", str(REPO / "scripts/hf_render.mjs"), "presenter2d", "--format", "shorts", "--duration", str(dur),
                    "--vars", str(out / "vars.json"), "-o", str(out / "clips/full.mp4")], check=True, cwd=REPO)
    render_s = time.time() - t

    for name, y in sfx_bank().items():
        music.write(out / "sfx" / f"{name}.wav", np.asarray(y, dtype=np.float32), "sfx")
    music.write(out / "music/loop.wav", smp.playful_loop(dur + 2), "music", mood="playful", seconds=dur + 2)
    emph = [e for i in IDS for e in scenes[i].get("emphasis", [])] + ["కలవదు", "ప్రోటీన్లు"]
    subs = subtitles.write_all(ns.subtitle_cues(c, emph), out / "subs" / f"{SLUG}.te")
    branding.badge("HKstories", out / "branding/logo.png")
    burn_t = next(a["t"] for a in actions if a["do"] == "burn") + .9
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{burn_t:.2f}", "-i", str(out / "clips/full.mp4"), "-frames:v", "1",
                    str(out / "clips/thumb.png")], check=True)
    project = {"title": "Chilli — full video (animation)", "slug": SLUG, "type": "facts-short",
               "format": "shorts", "language": "te", "style": "shorts", "fit": "cover", "output_dir": str(out / "render"),
               "intro": {"enabled": False}, "outro": {"enabled": False}, "transition": "fade", "transition_duration": 0.5,
               "scene_padding": 0.0, "narration_fit": "video", "narration_tail": 0.0,
               "scenes": [{"video": "clips/full.mp4", "narration": "audio/narration.wav", "duration": dur, "narration_delay": T0}],
               "subtitles": {"mode": "srt", "srt": str(Path(subs["burn_srt"]).relative_to(out)), "language": "te", "burn": True, "style": "shorts"},
               "music": {"file": "music/loop.wav", "volume": 0.18, "duck": True, "fade_in": 0.6, "fade_out": 1.2},
               "sfx": [f"sfx/{n}.wav@{at:.2f}:{vol}" for n, at, vol in sfx], "fade": 0,
               "logo": "branding/logo.png", "logo_pos": "tl", "logo_width": 0.24,
               "thumbnail": {"title": "కారం మంట", "subtitle": "మెదడు మోసపోతోంది!", "image": "clips/thumb.png"}}
    (out / "project.json").write_text(json.dumps(project, ensure_ascii=False, indent=2), encoding="utf-8")
    t = time.time()
    subprocess.run([sys.executable, str(REPO / "scripts/produce.py"), str(out / "project.json")], check=True, cwd=REPO)
    produce_s = time.time() - t
    final = out / "render" / f"{SLUG}.mp4"
    tmp = final.with_name("mastered.mp4")
    lv = loudness.master(final, out / "render" / "work" / "mixed.mp4", tmp)
    tmp.replace(final)
    summary = {"project": str(pdir), "narration": narr["kind"], "clip_s": dur, "phrases": len(c), "segments": len(segs),
               "inserted_pauses_s": round(sum(a for _, a in inserted), 2), "mouth_cues": len(mouth),
               "lipsync_s": round(lip_s, 1), "animation_render_s": round(render_s, 1), "produce_s": round(produce_s, 1),
               "loudness": lv}
    (out / "build.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
