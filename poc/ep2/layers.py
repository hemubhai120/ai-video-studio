"""Ep2 corrected sample: character POSE layers (plain grey background -> cut-out) and EMPTY background plates.
Identity tags = the approved v2 references (characters_v2.json); one seed each."""
PST = "digital painting, painterly, cinematic rim light, sharp detailed face"
GREY = "plain light grey background"
NK = "young prince Nakula, clean-shaven, wavy black hair, sky blue tunic, gold sash"
SD = "young prince Sahadeva, clean-shaven, wavy black hair, purple robe, gold sash"
AR = "Arjuna, gold headband, long black hair, green and white dhoti, gold arm guards, golden bow"
BH = "Bhima, giant muscular man, thick moustache, long wild hair, bare chest, saffron dhoti, gold armbands"
YU = "Yudhishthira, black beard, golden crown, ivory white and gold silk robes, gold necklaces"
PSTL = "epic Indian mythology digital painting, cinematic, painterly, golden rim light"
# id, prompt, seed, (w, h)
POSES = [
    ("nak_walk", f"{NK}, walking forward towards viewer, calm face, full body, {GREY}, {PST}", 401, (832, 1216)),
    ("nak_kneel", f"{NK}, kneeling on one knee, side view, leaning forward, drinking water from cupped hands, full body, {GREY}, {PST}", 402, (1024, 1024)),
    ("nak_lie", f"{NK}, unconscious, lying flat on his back, eyes closed, side view, full body, {GREY}, {PST}", 403, (1216, 832)),
    ("sah_walk", f"{SD}, walking forward, worried face, full body, {GREY}, {PST}", 404, (832, 1216)),
    ("sah_lie", f"{SD}, unconscious, lying flat on his back, eyes closed, side view, full body, {GREY}, {PST}", 405, (1216, 832)),
    ("arj_bow", f"{AR}, drawing the bow aiming upward, angry face, full body, {GREY}, {PST}", 406, (832, 1216)),
    ("arj_lie", f"{AR}, unconscious, lying flat on his back, eyes closed, side view, full body, {GREY}, {PST}", 407, (1216, 832)),
    ("bhi_angry", f"{BH}, roaring angrily, fists clenched, full body, {GREY}, {PST}", 408, (832, 1216)),
    ("bhi_lie", f"{BH}, unconscious, lying flat on his back, eyes closed, side view, full body, {GREY}, {PST}", 409, (1216, 832)),
    ("yud_walk", f"{YU}, walking forward, worried face, full body, {GREY}, {PST}", 410, (832, 1216)),
    ("yud_kneel", f"{YU}, kneeling, grief-stricken, tears, hands raised in despair, full body, {GREY}, {PST}", 411, (832, 1216)),
]
PLATES = [
    ("bg_forest_lake", f"forest edge opening onto a pristine lake with lotus flowers, sunbeams, wide shot, empty, no people, {PSTL}", 421),
    ("bg_water_edge", f"edge of a calm forest lake at water level, lotus pads, reeds, clouds gathering, empty, no people, {PSTL}", 422),
    ("bg_shore_wide", f"large flat grassy lake bank filling the lower half of the image, calm misty lake behind, forest, dusk, empty, no people, {PSTL}", 433),
    ("bg_mist_sky", f"dark misty sky over a forest lake at dusk, swirling emerald green mist, eerie, empty, no people, {PSTL}", 424),
]
