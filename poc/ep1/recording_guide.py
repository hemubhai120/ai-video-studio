#!/usr/bin/env python3
"""Ep1 narrator recording guide + plain script (for the user's own Telugu narration).

  python3 poc/ep1/recording_guide.py
Writes <project>/plans/11_narration_recording_guide.md and 11_narration_script.txt (one paragraph per
line, for reading from a phone), and copies both to output/HKstories-ep1-prep/.

The script text is the approved script, verbatim (plan_data.LINES). The direction column only says HOW
to speak a line (mood, pace, pause, stress); it never changes the words.
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).parent))

import make_docs as MD  # noqa: E402
import plan_data as P  # noqa: E402
from studio import config  # noqa: E402

B_PD = config.project_dir("ep1-jambavan-krishna")

# delivery notes per line: (mood, direction). Words are never changed.
DIRECTION = {
    "L01": ("mystery", "Slow, low and intimate, like opening a secret. Let the final … hang (≈ 0.8 s)."),
    "L02": ("wonder", "Build up through 'ఇరవై ఎనిమిది రోజులు'; short pause at —; land 'తెలియకుండా!' with quiet amazement, not a shout."),
    "L03": ("storytelling", "Warm, even. Slight pause at the comma after సూర్యభక్తుడికి. Pause at —, then name 'శమంతకమణి' slowly and clearly."),
    "L04": ("wonder", "Light, a hint of a smile: people were dazzled."),
    "L05": ("storytelling", "Matter-of-fact, steady. (Optional line — record it anyway.)"),
    "L06": ("tension", "Calm, a little firmer on 'ఇవ్వలేదు' (the refusal)."),
    "L07": ("mystery", "Slow down after 'వెళ్లాడు'; long pause at … (≈ 1 s); 'తిరిగి రాలేదు' soft and grave."),
    "L08": ("tension", "The quoted accusation in a sharper, accusing tone (not shouted); then return to the narrator voice for 'సత్రాజిత్తు మాట… పాకింది', a little faster (rumour spreading)."),
    "L09": ("resolve", "Steady, determined, forward-moving."),
    "L10": ("mystery", "First sentence plain; short pause; the second sentence rising to a surprised 'ఎలుగుబంటి చంపింది!'."),
    "L11": ("suspense", "Hushed. Pause at … (≈ 1 s). 'కృష్ణుడు ఒక్కడే' slow and weighty."),
    "L12": ("mystery → alarm", "Soft and gentle for the child and the jewel; small pause at the full stop; 'దాది కేక వేసింది' quicker, alarmed."),
    "L13": ("tension", "Fast, strong energy on 'కోపంతో దూసుకొచ్చాడు'; pause at —; announce 'ఎలుగుబంట్ల రాజు, జాంబవంతుడు!' boldly."),
    "L14": ("poignant", "Drop the energy right down; slow, almost a whisper of irony. (Optional line — record it anyway.)"),
    "L15": ("battle", "Four quick, punchy beats 'ఆయుధాలు, రాళ్లు, చెట్లు, పిడికిళ్లు' with a tiny gap after each; pause at …; "
                      "'పగలూ రాత్రీ' slower; pause at —; 'ఇరవై ఎనిమిది రోజులు!' big and clear."),
    "L16": ("sad", "Slower, heavier; let the comma breathe; 'ఆశ వదులుకుని' with disappointment. (Optional line — record it anyway.)"),
    "L17": ("awe", "Tired, slowing down; end on — as if about to speak."),
    "L18": ("devotion", "The most emotional line: Jambavan's recognition. Reverent, rising through the list "
                        "(సముద్రం… సేతువు… లంక) with short pauses at each comma/—; 'ఆ రాముడివి నువ్వే, ప్రభూ!' full of devotion. Not theatrical shouting."),
    "L19": ("compassion", "Soft, warm, slow; end on — leading into the quote."),
    "L20": ("calm", "Krishna's words: gentle, calm, no anger. Small pause at —."),
    "L21": ("devotion", "Warm and respectful; slight weight on 'జాంబవతిని'."),
    "L22": ("resolution", "Clear, dignified."),
    "L23": ("quiet", "Short and quiet. (Optional line — record it anyway.)"),
    "L24": ("devotion", "Reflective and sincere; pause at —; 'అందుకే చవితి రోజు ఈ కథ వింటాం' warm, like sharing a family tradition."),
    "L25": ("friendly", "Bright, friendly, a smile in the voice. Say HKstories as 'హెచ్ కే స్టోరీస్' the same way every time."),
}

NAMES = ["జాంబవంతుడు", "జాంబవతి", "సత్రాజిత్తు", "ప్రసేనుడు / ప్రసేనుణ్ణి", "ఉగ్రసేనుడు", "శమంతకమణి", "ద్వారక",
         "సూర్యభక్తుడికి", "తమ్ముణ్ణి", "అపనింద", "చిమ్మచీకటి", "సాక్షాత్తు విష్ణువువి", "సేతువు", "పిడికిళ్లు",
         "ఎలుగుబంట్ల", "దూసుకొచ్చాడు", "భాగవతం", "చవితి", "అపకీర్తి", "HKstories"]


def guide() -> str:
    T, _ = MD.timing()
    total = sum(T[l[0]]["end"] - T[l[0]]["start"] for l in P.LINES)
    L = ["# Ep1 narration recording guide — జాంబవంతుడు & శమంతకమణి", "",
         f"{len(P.LINES)} lines · estimated speaking time ≈ {total:.0f} s at a calm storytelling pace · "
         "the words are the APPROVED script and must be read exactly as written.", "",
         "## The narrator voice", "",
         "- One adult male narrator (about 26–30), **warm, medium-deep**, native Telugu pronunciation.",
         "- Cinematic storytelling, as if telling the story to a family in the evening: natural breathing, "
         "natural pauses, never rushed, never robotic or monotonous.",
         "- Emotion follows the scene (column *Mood*): mystery → tension → battle → devotion → warmth.",
         "- **Same voice, same distance, same speed in every line.** Emotion changes; the voice does not.",
         "- The studio will NOT change your pitch, speed or words. It only trims silence at the start/end, "
         "reduces background noise and levels the loudness. So record it the way you want it to sound.", "",
         "## Before you start", "",
         "- Record all 25 lines in **one session**, same room, same microphone, same position.",
         "- Quiet, soft-furnished room (curtains, bed, clothes cupboard). Fans/AC off, phone in airplane mode.",
         "- Drink water; warm up by reading lines L01–L03 once aloud before recording.",
         "- Practise these names and words once (say them the same way every time):", "",
         "  " + " · ".join(NAMES), "",
         "## Recording format", "",
         "| Option | Settings |", "|---|---|",
         "| Phone voice recorder | highest quality (WAV, or M4A/AAC ≥ 128 kb/s) |",
         "| PC (Audacity etc.) | WAV, 48 kHz (44.1 kHz fine), 16/24-bit, mono, **no effects** |",
         "| Studio browser recorder | `python -m studio ui`, ● Record per line |", "",
         "- Microphone 15–20 cm away, slightly to the side (avoids pops on ప, బ).",
         "- Loudest words must not clip; leave **1 s of silence before and after** each line.",
         "- One file per line, named **`L01.wav` … `L25.wav`** (or `.m4a`). If you prefer one long file, leave "
         "≈ 1.5 s of silence between lines and say nothing else in between; it can be cut at the pauses.",
         "- If you stumble, record the whole line again. Keep only the best take.", "",
         "## Pauses and punctuation", "",
         "- `,` short breath (≈ 0.2–0.3 s) · `.` (≈ 0.5 s) · `—` a dramatic beat (≈ 0.4–0.6 s) · "
         "`…` a held, suspenseful pause (≈ 0.8–1 s).",
         "- Quoted lines (L08, L18, L20) are characters speaking: change the *emotion* a little, keep your own "
         "voice (no impressions, no pitch shift).", "",
         "## What happens with your recording", "",
         "0. Put the files in one folder; the studio checks and imports them unchanged "
         "(`python3 -m studio.production.narrator import <folder> <dst> --lines L12,...` — see docs/NARRATION.md). "
         "A clipped, missing or too-short file is refused with the reason, so you can re-record just that line.",
         "1. Each line's real length sets the scene timings; the animation, captions and sound effects move to "
         "your words (e.g. the battle drums hit on 'ఆయుధాలు, రాళ్లు, చెట్లు, పిడికిళ్లు').",
         "2. Music sits under your voice and dips while you speak; the mix is mastered to −14 LUFS.",
         "3. You listen to the result and approve it. Nothing is marked *voice-approved* before you have checked it.", "",
         "## The lines", "",
         "| # | File | Scene | Mood | ≈ s | Text (verbatim) | How to say it |", "|---|---|---|---|---|---|---|"]
    for lid, sc, opt, txt in P.LINES:
        mood, how = DIRECTION[lid]
        d = T[lid]["end"] - T[lid]["start"]
        L.append(f"| {lid[1:]} | `{lid}.wav` | {sc}{' (opt.)' if opt else ''} | {mood} | {d:.1f} | {txt} | {how} |")
    L += ["", "*≈ s* is only a guide for a calm pace (±25 % is fine). Optional lines may be cut in the edit; record them anyway.",
          "", "## Checklist", ""] + [f"- [ ] {lid} recorded   - [ ] {lid} listened back" for lid, *_ in P.LINES]
    return "\n".join(L) + "\n"


TEST_LINES = ["L12", "L13", "L14", "L15", "L16"]
TEST_DIR = "data/projects/ep1-jambavan-krishna/recordings/voice-test-1"


def voice_test() -> str:
    """One-page sheet for the first genuine narrator test: lines L12-L16 (scenes 6-7)."""
    T, _ = MD.timing()
    text = {lid: (sc, opt, txt) for lid, sc, opt, txt in P.LINES}
    L = ["# Voice test 1 — lines L12–L16 (scenes 6–7)", "",
         "Five lines from the approved script, word for word. They drive the scenes 6–7 preview: cave, the "
         "nurse's cry, Jambavan's charge, the 28-day battle, the people leaving.", "",
         "## Voice", "",
         "Adult male narrator (≈ 26–30), warm, medium-deep, native Telugu, cinematic storytelling. Natural "
         "breathing and pauses. Same voice, distance and speed in all five lines; only the emotion changes.", "",
         "## Files", "",
         f"Save exactly these five files in **`{TEST_DIR}/`**:", "",
         "| File | Line | Mood | ≈ s |", "|---|---|---|---|"]
    for lid in TEST_LINES:
        L.append(f"| `{lid}.wav` | {lid} | {DIRECTION[lid][0]} | {T[lid]['end'] - T[lid]['start']:.1f} |")
    L += ["", "WAV, 44.1 or 48 kHz, 16- or 24-bit, mono, no effects (phone: highest-quality WAV, or M4A if WAV is "
          "not offered). Upload them in this chat if you record away from the studio; they will be placed there.", "",
          "## The lines (read exactly as written)", ""]
    for lid in TEST_LINES:
        sc, opt, txt = text[lid]
        L += [f"### {lid}.wav — {DIRECTION[lid][0]}{' (optional line — record it anyway)' if opt else ''}", "",
              f"> {txt}", "", f"How: {DIRECTION[lid][1]}", ""]
    L += ["Pauses: `,` short breath · `.` ≈ 0.5 s · `—` dramatic beat ≈ 0.5 s · `…` held pause ≈ 1 s.", "",
          "Practise once: జాంబవంతుడు · ఎలుగుబంట్ల · దూసుకొచ్చాడు · పిడికిళ్లు · ఇరవై ఎనిమిది · పన్నెండు · ద్వారకకు", "",
          "## Checklist", "",
          "- [ ] Quiet room, fan/AC off, phone in airplane mode",
          "- [ ] Microphone 15–20 cm away, slightly to the side; same position for all five lines",
          "- [ ] Test level: loudest word does not distort (no red meter / no clipping)",
          "- [ ] About 1 s of silence before and after every line",
          "- [ ] L12 recorded and listened back", "- [ ] L13 recorded and listened back",
          "- [ ] L14 recorded and listened back", "- [ ] L15 recorded and listened back",
          "- [ ] L16 recorded and listened back",
          "- [ ] Words exactly as written (no added or changed words)",
          "- [ ] Files named L12.wav … L16.wav, nothing else in the folder name changed", "",
          "## What the studio does with them", "",
          "Checks each file (missing, clipping, silence, noise, cut-off syllables, a line that sounds different), "
          "converts it to 48 kHz mono and trims only the silence before/after the speech. Pitch, speed, words "
          "and the pauses inside the line are not changed. The real lengths then set the shot cuts, the "
          "character actions, the subtitles, the SFX and the music. The preview stays marked NOT FOR UPLOAD "
          "until you approve it.", ""]
    return "\n".join(L)


def script_txt() -> str:
    return "\n\n".join(f"{lid}\n{txt}" for lid, _sc, _opt, txt in P.LINES) + "\n"


def main() -> None:
    plans = B_PD / "plans"
    out = ROOT / "output" / "HKstories-ep1-prep"
    out.mkdir(parents=True, exist_ok=True)
    rec = ROOT / TEST_DIR
    rec.mkdir(parents=True, exist_ok=True)
    for name, text in (("11_narration_recording_guide.md", guide()), ("11_narration_script.txt", script_txt()),
                       ("12_voice_test_L12-L16.md", voice_test())):
        (plans / name).write_text(text, encoding="utf-8")
        shutil.copyfile(plans / name, out / name)
        print(out / name)


if __name__ == "__main__":
    main()
