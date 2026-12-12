"""Ep2 shot list (times from the recording's measured pauses, see plans/EP2_PREP_REPORT.md section 3).
Character tags repeat the approved v2 reference designs (characters_v2.json) so costumes/props/colours stay the same."""
STYLE = "epic Indian mythology digital painting, cinematic, painterly, golden rim light"
NEG = ("photo, photorealistic, 3d render, cartoon, text, watermark, logo, signature, blurry, lowres, deformed, "
       "bad anatomy, extra limbs, extra fingers, two heads, gore, blood, modern clothes")
Y = "Yudhishthira in ivory white and gold silk, golden crown, black beard"
B = "Bhima, giant muscular man, saffron dhoti, gold armbands, long wild hair"
A = "Arjuna in green and white, gold headband, golden bow"
N = "young prince Nakula in sky blue tunic"
S = "young prince Sahadeva in purple robe"
LAKE = "a pristine forest lake with lotus flowers"

# id, start, end, prompt (without STYLE), seed, camera move, fx
SAMPLE = [
    ("k01", 63.30, 67.90, f"{N} stepping out of a forest to {LAKE}, sunbeams, wide shot", 301, "push-in", ""),
    ("k02", 67.90, 72.06, f"{N} kneeling at the edge of {LAKE}, reaching for water, dark clouds gathering", 302, "drift-right", ""),
    ("k03", 72.06, 79.78, "stormy sky over a misty forest lake, swirling dark clouds, a giant pair of glowing golden eyes in the clouds, no people", 303, "push-in", "flash"),
    ("k04", 79.78, 84.53, f"close-up of {N} kneeling, scooping lake water with bare cupped hands to his mouth, no cup, ripples", 314, "push-in", ""),
    ("k05", 84.53, 88.39, f"{N} collapsed lying unconscious on the shore of a misty lake", 305, "pull-out", "thud"),
    ("k06", 88.39, 92.83, f"{S} running along a misty lake shore, shocked, a body lying on the shore", 306, "drift-left", ""),
    ("k07", 92.83, 96.20, f"{A} drawing a huge golden longbow, arrow aimed at the stormy sky above a lake, archer pose", 317, "rise", "arrows"),
    ("k08", 96.20, 99.24, f"{B} roaring with clenched fists at a misty lake shore, angry", 308, "push-in", ""),
    ("k09", 99.24, 104.78, "two unconscious warriors lying flat on their backs on a muddy lake shore, one in green, one giant in saffron dhoti, mist, no boat", 319, "pull-out", "thud"),
    ("k10", 104.78, 107.91, f"{Y} walking out of a dark forest towards a misty lake, worried face", 310, "push-in", ""),
    ("k11", 107.91, 111.92, f"close-up of {Y}, tears in his eyes, shocked grief, misty lake at dusk behind him", 331, "pull-out", ""),
]
SUBS = [  # recorded wording, best reading (EP2_PREP_REPORT 2a) - clear passages only
    (63.55, 67.90, "నకులుడికి ఒక అందమైన సరస్సు కనిపించింది."),
    (67.90, 71.70, "నీళ్లు తాగబోతుండగా ఆకాశం నుంచి ఒక గొంతు వినిపించింది —"),
    (72.06, 73.25, "\"ఆగు!\""),
    (73.25, 79.78, "\"ఈ సరస్సు నాది. ముందు నా ప్రశ్నలకు సమాధానం చెప్పు, ఆ తర్వాతే నీళ్లు తాగు.\""),
    (79.78, 84.53, "కానీ దాహంతో ఉన్న నకులుడు ఆ హెచ్చరికను పట్టించుకోలేదు."),
    (84.53, 88.39, "నీళ్లు తాగగానే అక్కడే కూలిపోయాడు."),
    (88.39, 92.69, "తమ్ముడి కోసం వచ్చిన సహదేవుడికీ అదే పరిస్థితి ఎదురైంది."),
    (92.98, 99.01, "అర్జునుడు అదృశ్య గొంతు వైపు బాణాలు వేశాడు. భీముడు తన బలంతో ఎదిరించాలనుకున్నాడు."),
    (99.48, 104.78, "కానీ ఇద్దరూ హెచ్చరికను పట్టించుకోకుండా నీళ్లు తాగి నేలకొరిగారు."),
    (104.78, 107.91, "చివరికి ధర్మరాజు అక్కడికి చేరుకున్నాడు."),
    (107.91, 111.72, "ఎదురుగా — ప్రాణం లేని నలుగురు తమ్ముళ్లు."),
]
