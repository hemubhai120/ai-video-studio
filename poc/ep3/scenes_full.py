"""Ep3 (Savitri and Yama) full-video shot list, keyed to the narration LINES of
output/HKstories-ep3-savitri-voiceover.txt (L01..L50 story, L51..L55 part outros).

Shot = (id, line, frac0, frac1, who, prompt, seed, move, fx): the shot covers [frac0, frac1] of that line's
time in the user's recording (times come from timing.json, made by poc/ep3/timing.py). Story scenes: no
hand-held items except Narada's veena and Yama's mace (user's reference images); Yama's noose is shown as a soft rope of golden light, never gripped; Satyavan's axe is never shown.
who = IP-Adapter identity reference id (see gen_scenes.EXTRA) or None.
"""
SAV = "Savitri, young Indian princess, long black braid with jasmine, golden silk saree with red border, gold jewellery"
SAVF = "Savitri, young Indian woman, soft feminine face, long black braid, red and golden-yellow saree, simple gold earrings"   # = corrected master (master_s303_lipfix)
SAT = "Satyavan, young Indian man, clean-shaven, black hair tied up, saffron cotton dhoti, bare chest, rudraksha beads"
ASH = "King Ashvapati, majestic king, black beard, tall jewelled golden crown, crimson and gold silk robes, gold necklaces"
DYU = "old blind king Dyumatsena, white beard, white hair topknot, eyes closed, white cotton robes"
NAR = "sage Narada, old divine sage, long white beard, white hair topknot, saffron and gold robes, tulasi beads, holding a wooden veena"
YAMA = "Yama, god of death, dark brown skin, thick curled moustache, golden crown with buffalo horns, black and gold royal robes, gold jewellery"
FOREST = "deep Indian forest"

SHOTS = [
    # hook
    ("a01", "L01", 0, .5, None, "young Indian couple in simple clothes standing face to face at sunset in a forest clearing, silhouettes, wedding flower garlands, golden backlight", 3001, "push-in", "title"),
    ("a02", "L01", .5, 1, "savf", f"close-up of {SAVF}, tears in her eyes, quiet resolve, forest at dusk", 3002, "push-in", ""),
    ("a03", "L02", 0, 1, None, "a young woman in a red and golden-yellow saree walking behind a tall dark-skinned god in black and gold robes with horned golden crown along a dark misty forest path, seen from behind, eerie light", 3003, "drift-right", ""),
    ("a04", "L03", 0, .5, "yama", f"{YAMA}, standing above a misty forest lake, divine light, majestic", 3004, "rise", ""),
    ("a05", "L03", .5, 1, "yama", f"{YAMA} looking down with a faint gentle smile at a young woman with folded hands, misty forest, twilight", 3005, "push-in", ""),
    ("a06", None, 0, 0, None, "", 0, "", ""),  # placeholder removed below
    # origin
    ("a07", "L04", 0, 1, None, "ancient palm-leaf manuscript bundle on a carved wooden stand, oil lamp glowing, temple, Mahabharata, still life", 3007, "push-in", ""),
    ("a08", "L05", 0, .55, "ash", f"{ASH} sitting cross-legged before a sacred fire altar in prayer, eyes closed, palace temple, glowing", 3008, "push-in", "glow"),
    ("a09", "L05", .55, 1, None, "a radiant golden goddess figure of light rising from a sacred fire, flames, divine glow, temple, no face details", 3009, "rise", "shimmer"),
    ("a10", "L06", 0, 1, "sav", f"{SAV} standing in a royal palace hall, radiant glowing aura, courtiers bowing at a distance", 3010, "push-in", ""),
    ("a11", "L07", 0, 1, "ash", f"{ASH} smiling gently at his daughter, a princess in golden saree with folded hands, royal court with pillars", 3011, "drift-left", ""),
    # the choice
    ("a12", "L08", 0, .5, "sav", f"{SAV} riding in an ornate golden chariot along a forest road, old ministers walking beside, morning", 3012, "drift-right", ""),
    ("a13", "L08", .5, 1, "nar", f"{NAR} seated in a royal court beside a king in crimson robes, glowing, a princess bowing before them", 3013, "push-in", ""),
    ("a14", "L09", 0, .5, "dyu", f"{DYU} seated on a kusha grass mat under a sala tree, forest hermitage, his wife beside him, peaceful", 3014, "drift-left", ""),
    ("a15", "L09", .5, 1, "sat", f"portrait of {SAT}, kind gentle smile, sunlit forest", 3015, "push-in", ""),
    ("a16", "L10", 0, 1, "nar", f"{NAR} speaking with a warm smile, divine glow, royal court", 3016, "push-in", ""),
    ("a17", "L11", 0, 1, "sat", f"{SAT} standing alone in a forest at sunset, long shadow, ominous red sky, wide shot", 3017, "pull-out", ""),
    ("a18", "L12", 0, 1, "ash", f"{ASH} worried, raising his open palm, speaking urgently, royal court", 3018, "push-in", ""),
    ("a19", "L13", 0, 1, "sav", f"close-up of {SAV}, calm determined eyes, soft palace light", 3019, "push-in", ""),
    ("a20", "L14", 0, 1, "nar", f"{NAR} raising his right palm in blessing towards a princess with folded hands, a king beside him, royal court", 3020, "pull-out", "shimmer"),
    # counting days
    ("a21", "L15", 0, .5, "sat", f"forest hermitage wedding, {SAT} and a bride in golden saree exchanging flower garlands, sacred fire, sages", 3021, "push-in", ""),
    ("a22", "L15", .5, 1, "savf", f"{SAVF} gently guiding an old blind white-bearded man by the arm, forest hermitage huts, morning", 3022, "drift-left", ""),
    ("a23", "L16", 0, 1, "savf", f"{SAVF} sitting outside a hermitage hut at night, looking at the moon, worried, oil lamp", 3023, "push-in", ""),
    ("a24", "L17", 0, 1, "savf", f"{SAVF} sitting cross-legged in meditation before a small sacred fire, fasting, night, hermitage", 3024, "push-in", "glow"),
    ("a25", "L18", 0, 1, None, "ominous blood red sunrise over a deep forest, mist, crows flying, no people", 3025, "rise", ""),
    # forest
    ("a26", "L19", 0, 1, "sat", f"{SAT} walking out of a hermitage into the forest, a young woman in a red and golden-yellow saree following him, morning", 3026, "drift-right", ""),
    ("a27", "L20", 0, 1, "savf", f"close-up of {SAVF}, smiling softly with tears in her eyes, forest flowers", 3027, "push-in", ""),
    ("a28", "L21", 0, 1, "sat", f"{SAT} sitting against a tree trunk, both hands on his forehead in pain, exhausted, fallen branches, forest", 3028, "push-in", ""),
    ("a29", "L22", 0, 1, "savf", f"{SAVF} sitting on the forest floor under a big tree, a young man lying with his head on her lap, eyes closed, dappled light", 3029, "pull-out", ""),
    ("a30", "L23", 0, 1, "yama", f"{YAMA} appearing in a forest, shining like the sun, rays of light, golden mace, awe", 3030, "push-in", "flash"),
    ("a31", "L24", 0, .5, "yama", f"close-up of {YAMA}, calm stern face, speaking, forest light", 3031, "push-in", ""),
    ("a32", "L24", .5, 1, "savf", f"{SAVF} standing with folded hands, trembling, facing a glowing divine figure, forest", 3032, "drift-left", ""),
    ("a33", "L25", 0, 1, "yama", f"{YAMA} walking away south through a misty forest, a tiny glowing orb of light bound by a soft golden rope of light floating beside him", 3033, "drift-left", "glow"),
    ("a34", "L26", 0, .5, "savf", f"{SAVF} walking after a glowing figure along a dark misty forest path, seen from behind", 3034, "push-in", ""),
    ("a35", "L26", .5, 1, None, "a long misty forest path at twilight, two tiny figures far away, one glowing gold, eerie, wide shot", 3035, "pull-out", ""),
    # boons
    ("a36", "L27", 0, 1, "yama", f"{YAMA} turning back, raising his open palm to stop her, misty forest path", 3036, "push-in", ""),
    ("a37", "L28", 0, .5, "savf", f"{SAVF} speaking with folded hands, calm and wise, misty forest path, twilight", 3037, "push-in", ""),
    ("a38", "L28", .5, 1, None, "seven glowing golden footprints on a misty forest path, magical, close-up, no people", 3038, "rise", "shimmer"),
    ("a39", "L29", 0, 1, "yama", f"{YAMA} with a faint smile, raising his right palm in blessing, golden light, misty forest", 3039, "push-in", "glow"),
    ("a40", "L30", 0, 1, "dyu", f"{DYU} opening his eyes, golden light filling his face, joyful tears, forest hermitage", 3040, "push-in", "shimmer"),
    ("a41", "L31", 0, 1, "dyu", f"{DYU} with eyes open, crowned, seated on a royal throne, palace, golden light", 3041, "pull-out", ""),
    ("a42", "L32", 0, 1, "ash", f"{ASH} smiling joyfully, surrounded by many young princes, palace courtyard", 3042, "pull-out", ""),
    ("a43", "L33", 0, 1, "yama", f"{YAMA} walking on a misty path, looking back over his shoulder, twilight", 3043, "drift-right", ""),
    ("a44", "L34", 0, 1, "savf", f"{SAVF} walking tirelessly with a serene smile, misty twilight forest path", 3044, "drift-left", ""),
    ("a45", "L35", 0, 1, "yama", f"{YAMA}, impressed, gentle smile, warm glow, misty forest", 3045, "push-in", ""),
    ("a46", "L36", 0, 1, "savf", f"close-up of {SAVF}, bright decisive eyes, golden rim light, mist", 3046, "push-in", "flash"),
    # the twist
    ("a47", "L37", 0, 1, "savf", f"{SAVF} with folded hands asking, facing a glowing divine king, misty forest", 3047, "drift-right", ""),
    ("a48", "L38", 0, 1, "yama", f"{YAMA} raising his right palm, saying tathastu, burst of golden light", 3048, "push-in", "shimmer"),
    ("a49", "L39", 0, 1, "savf", f"{SAVF} bowing with folded hands, speaking humbly, golden light, mist", 3049, "push-in", ""),
    ("a50", "L40", 0, 1, "yama", f"close-up of {YAMA}, surprised, thinking, eyes wide, misty forest", 3050, "push-in", ""),
    ("a51", "L41", 0, 1, "yama", f"{YAMA} smiling, a soft golden rope of light dissolving into sparkles, a small glowing orb floating free", 3051, "rise", "shimmer"),
    ("a52", "L42", 0, 1, "yama", f"{YAMA} blessing with raised palm, fading into golden light, forest", 3052, "pull-out", "glow"),
    # revival
    ("a53", "L43", 0, 1, "sat", f"{SAT} waking up, opening his eyes, his head on the lap of a young woman in a red and golden-yellow saree, moonlit forest", 3053, "push-in", "bell"),
    ("a54", "L44", 0, .5, None, "a young couple walking hand in hand through a moonlit forest towards a hermitage with a glowing fire", 3054, "drift-right", ""),
    ("a55", "L44", .5, 1, "dyu", f"{DYU} with eyes open, joyful, embracing his son, sages around a fire, hermitage at night", 3055, "push-in", ""),
    # moral
    ("a56", "L45", 0, 1, "savf", f"{SAVF} standing serene with folded hands, morning sun, forest", 3056, "push-in", ""),
    ("a57", "L46", 0, 1, "savf", f"{SAVF} and a dark-skinned god in black and gold robes facing each other peacefully, golden light, wide shot", 3057, "pull-out", ""),
    ("a58", "L47", 0, 1, "savf", f"{SAVF} with a young husband and old parents together, happy family, forest hermitage, warm light", 3058, "drift-left", ""),
    ("a59", "L48", 0, .5, None, "modern Indian mother in a simple saree sitting alone on a bench in a hospital corridor at night, waiting, hopeful, painterly", 3059, "push-in", ""),
    ("a60", "L48", .5, 1, None, "modern Indian woman comforting her two children at home, warm lamp light, strength, painterly", 3060, "drift-right", ""),
    ("a61", "L49", 0, 1, "savf", f"portrait of {SAVF}, gentle smile, golden light, flowers", 3061, "push-in", ""),
    ("a62", "L50", 0, 1, None, "a young couple walking away along a forest path into a golden sunset, silhouettes, peaceful, wide shot", 3062, "pull-out", "end"),
]
SHOTS = [s for s in SHOTS if s[1]]

NEG_BASE = ("text, watermark, logo, signature, blurry, lowres, deformed, bad anatomy, extra limbs, extra fingers, "
            "two heads, cropped head, gore, blood, photo, 3d render")
NO_ITEMS = "weapon, sword, axe, spear, bow, staff, rope in hand, holding objects"


ITEMS_OK = {"nar", "yama"}   # user's choice (reference images): Narada with his veena, Yama with his mace


def negative(shot) -> str:
    sid, who = shot[0], shot[4]
    neg = NEG_BASE if who in ITEMS_OK else f"{NEG_BASE}, {NO_ITEMS}"
    if sid not in ("a59", "a60"):
        neg += ", modern clothes"
    if who in ("sav", "savf"):
        neg += ", moustache, mustache, facial hair, beard shadow, stubble, masculine face"
    return neg
