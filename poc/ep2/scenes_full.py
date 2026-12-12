"""Ep2 full-video shot list: 0-278.9 s of the user's recording (sentence times: plans/EP2_PREP_REPORT.md section 3).

Each shot = one full-scene illustration (SSD-1B + IP-Adapter identity from the approved v2 references), animated with
2.5D depth parallax + camera move + light FX. Story scenes: no hand-held items (Arjuna's bow only in the shooting shot).
Fields: id, start, end, who (IP reference or None), prompt (action/scene first, CLIP sees 77 tokens), seed, move, fx
"""
N = "young prince Nakula, thin moustache, wavy black hair, sky blue tunic with gold trim, white trousers"
S = "young prince Sahadeva, wavy black hair, violet purple robe with gold sash"
A = "Arjuna, short black beard, long hair, gold headband, gold chest armour, green dhoti"
B = "Bhima, giant muscular man, bright saffron dhoti, bare chest, thick beard, long wild hair, gold armbands"
Y = "Yudhishthira, black beard, golden crown, ivory white and gold silk robes"
YK = "Yaksha, divine spirit, emerald green skin, glowing golden eyes, black beard, golden crown"
DH = "Yama Dharmaraja, divine king, gold crown with small horns, gold armour, maroon robe, black beard"
BR = "old Indian Brahmin priest, long white beard, white dhoti, sacred thread"
LAKE = "misty forest lake"
FOUR = ("four princes lying unconscious on a grassy lake shore, one in sky blue, one in purple, one in green, "
        "one giant in saffron")

SHOTS = [
    # 1 hook
    ("s01", 0.00, 5.80, None, f"dawn over a {LAKE}, four tiny figures lying on the far grassy shore, mist, wide establishing shot, no faces", 1001, "push-in", "title"),
    ("s02", 5.80, 11.20, "yud", f"{Y} standing alone, shocked, hand on his chest, on a misty lake shore, behind him three warriors lying unconscious on the grass, wide shot", 1102, "pull-out", ""),
    ("s03", 11.20, 14.20, "yud", f"close-up portrait of {Y}, sorrowful wet eyes, deep thought, misty lake behind", 1003, "push-in", ""),
    ("s04", 14.20, 18.20, "bhi", f"heroic portrait of {B}, standing proud, empty hands, forest at sunset", 1004, "push-in", ""),
    ("s05", 18.20, 22.40, "arj", f"heroic portrait of {A}, quiver on his back, empty hands, green forest, rim light", 1005, "push-in", ""),
    # 2 the question
    ("s06", 22.40, 26.50, "yud", f"{Y} standing in a forest clearing, calm noble king, sunbeams, medium shot", 1006, "drift-right", ""),
    ("s07", 26.50, 33.40, None, "ancient palm-leaf manuscript bundle on a carved wooden stand, oil lamp glowing, temple, Mahabharata, still life", 1007, "push-in", ""),
    # 3 brahmin
    ("s08", 33.40, 39.40, "bra", f"{BR} running anxiously towards a forest hermitage hut, five princes sitting under a tree, morning", 1008, "drift-left", ""),
    ("s09", 39.40, 44.70, "deer", "magical golden spotted stag with two wooden fire-sticks tangled in its antlers, misty forest, leaping", 1009, "drift-right", ""),
    ("s10", 44.70, 47.90, "bra", f"{BR}, pleading with folded hands, worried face, forest hermitage, close-up", 1010, "push-in", ""),
    # 4 deer chase
    ("s11", 47.90, 51.40, None, "five Indian princes running through a deep forest chasing a golden stag, seen from behind, dust, motion", 1011, "drift-right", ""),
    ("s12", 51.40, 54.70, None, "empty misty forest, faint golden glow fading between the trees, nobody there, mysterious", 1012, "push-in", ""),
    # 5 thirst
    ("s13", 54.70, 58.50, None, "five tired Indian princes resting under a big banyan tree, exhausted, hot sun, heat haze, forest", 1013, "drift-left", ""),
    ("s14", 58.50, 63.30, "yud", f"{Y} sitting under a tree, pointing towards the forest, speaking to a young prince in sky blue tunic", 1014, "push-in", ""),
    # 6 lake + voice
    ("s15", 63.30, 67.90, "nak", f"{N} walking out of the trees onto the grassy bank of a beautiful lotus lake, sunbeams", 1015, "push-in", ""),
    ("s16", 67.90, 72.06, "nak", f"side view, {N} kneeling on one knee on the grassy bank, leaning over the water, right hand touching the water surface, ripples, dark clouds", 1016, "drift-right", ""),
    ("s17", 72.06, 79.80, None, "stormy dark sky over a misty forest lake, swirling clouds, a giant pair of glowing golden eyes in the clouds, no people", 1017, "push-in", "flash"),
    # 7 nakula, sahadeva
    ("s18", 79.80, 84.50, "nak", f"close-up of {N} kneeling on the lake bank, drinking water from his cupped bare hands", 1018, "push-in", ""),
    ("s19", 84.50, 88.40, "nak", f"{N} lying unconscious on his back on the grassy lake shore, eyes closed, mist", 1019, "pull-out", "thud"),
    ("s20", 88.40, 92.85, "sah", f"{S} running along a misty lake shore, shocked face, his brother lying on the grass", 1020, "drift-left", ""),
    # 8 arjuna, bhima
    ("s21", 92.85, 96.20, "arj", f"{A} drawing a huge golden longbow, arrow aimed at the stormy sky above a lake", 1021, "rise", "arrows"),
    ("s22", 96.20, 99.45, "bhi", f"{B} roaring in anger with clenched fists on a lake shore, stormy sky", 1022, "push-in", ""),
    ("s23", 99.45, 104.80, None, "two warriors lying unconscious on a misty lake shore, one in green dhoti with gold armour, one giant in saffron dhoti, eyes closed", 1023, "pull-out", "thud"),
    # 9 yudhishthira arrives
    ("s24", 104.80, 107.90, "yud", f"{Y} walking out of a dark forest towards a misty lake, worried face", 1024, "push-in", ""),
    ("s25", 107.90, 111.80, "yud", f"{Y} kneeling in grief, tears, on a lake shore, his brothers lying on the grass around him, dusk", 1025, "pull-out", ""),
    # 10 the voice again
    ("s26", 111.80, 119.20, None, "emerald green mist swirling over a dark forest lake at dusk, glowing golden light in the mist, mysterious, no people", 1026, "push-in", "mist"),
    ("s27", 119.20, 122.50, "yud", f"{Y} standing still, calm and composed, looking up at the mist above the lake, dusk", 1027, "push-in", ""),
    ("s28", 122.50, 127.80, "yud", f"{Y} kneeling with folded hands in namaste, humble, eyes calm, misty lake at dusk", 1028, "pull-out", ""),
    ("s29", 127.80, 133.50, "yak", f"{YK} rising from a misty lake, towering, teal aura, night", 1029, "rise", "mist"),
    # 11 questions and answers
    ("s30", 133.50, 138.10, None, "Indian mother in a simple saree holding her baby lovingly, standing on green earth, warm sunrise, painterly", 1030, "push-in", "bell"),
    ("s31", 138.10, 142.50, None, "Indian father lifting his little son high towards a vast blue sky with clouds, joyful, painterly", 1031, "rise", "bell"),
    ("s32", 142.50, 147.10, None, "silhouette of a meditating man, his glowing mind as light streaks racing across the sky faster than the wind", 1032, "drift-right", "bell"),
    ("s33", 147.10, 151.60, None, "a man sitting alone in a field of tall grass, head in his hands, worried, grey clouds, painterly", 1033, "push-in", "bell"),
    # 12 the great wonder
    ("s34", 151.60, 159.50, "yak", f"close-up of {YK}, asking a question, mysterious, mist, night", 1034, "push-in", ""),
    ("s35", 159.50, 166.50, None, "river of countless oil lamps floating on a holy river at dusk, people walking along the ghats, timeless sky", 1035, "drift-right", ""),
    ("s36", 166.50, 174.40, "yud", f"close-up of {Y}, answering wisely, calm gentle smile, soft golden light", 1036, "push-in", ""),
    # 13 the boon
    ("s37", 174.40, 180.00, "yak", f"{YK} smiling, pleased, golden aura glowing over a calm lake", 1037, "pull-out", "chime"),
    ("s38", 180.00, 186.10, None, f"{FOUR}, peaceful, soft golden light, mist", 1038, "drift-left", ""),
    # 14 the choice
    ("s39", 186.10, 192.00, "yud", f"{Y} speaking firmly with an open hand, determined face, lake at dusk", 1039, "push-in", ""),
    ("s40", 192.00, 196.50, "yak", f"{YK} astonished, eyebrows raised, surprised face, emerald mist", 1040, "push-in", ""),
    ("s41", 196.50, 199.00, "bhi", f"{B} standing mighty, ghostly herd of elephants in the clouds behind him", 1041, "rise", ""),
    ("s42", 199.00, 201.30, "arj", f"{A}, noble archer prince, quiver on his back, empty hands, golden light", 1042, "push-in", ""),
    # 15 two mothers
    ("s43", 201.30, 207.80, "yud", f"{Y} explaining calmly with an open palm, wise face, standing by the lake", 1043, "drift-right", ""),
    ("s44", 207.80, 214.70, None, "two Indian queens in silk sarees seen from behind, standing side by side in a palace garden, silhouettes, no faces", 1044, "push-in", ""),
    ("s45", 214.70, 219.60, None, "a golden balance scale perfectly balanced, two lotus flowers on each side, soft divine light", 1045, "push-in", ""),
    # 16 reveal
    ("s46", 219.60, 224.90, "yak", f"{YK} transforming in a burst of golden divine light above a lake", 1046, "push-in", "flash"),
    ("s47", 224.90, 228.00, "dha", f"{DH} standing above a lake, divine golden light", 1047, "rise", ""),
    # 17 revival
    ("s48", 228.00, 231.60, None, f"{FOUR}, golden light flowing over them, waking up", 1048, "push-in", "chime"),
    ("s49", 231.60, 235.40, None, "five Indian prince brothers embracing joyfully on a sunlit lake shore, white, saffron, green, blue and purple clothes", 1049, "pull-out", ""),
    # 18 moral
    ("s50", 235.40, 239.80, "dha", f"{DH} blessing a kneeling king in white robes with his raised palm, golden light", 1050, "push-in", ""),
    ("s51", 239.80, 247.70, None, "a golden balance scale perfectly balanced at sunrise over a calm lake, lotus flowers, peaceful", 1051, "drift-right", ""),
    ("s52", 247.70, 253.10, None, "Indian mother at home sharing sweets equally between her two smiling children, warm light, painterly", 1052, "push-in", ""),
    ("s53", 253.10, 258.85, None, "modern Indian office, a manager congratulating one employee while others watch, painterly", 1053, "drift-left", ""),
    ("s54", 258.85, 264.80, None, "happy Indian family together in a sunlit courtyard, grandparents, parents and children, harmony, painterly", 1054, "pull-out", ""),
    # 19 call to action
    ("s55", 264.80, 270.50, "yud", f"{Y} standing on a lake shore at sunset, looking at the viewer, thoughtful", 1055, "push-in", ""),
    ("s56", 270.50, 278.90, None, "peaceful golden sunset over a calm forest lake, lotus flowers, birds flying, no people", 1056, "pull-out", "end"),
]

NEG_BASE = ("photo, photorealistic, 3d render, cartoon, anime, text, letters, watermark, logo, signature, blurry, lowres, "
            "deformed, bad anatomy, extra limbs, extra fingers, bad hands, two heads, gore, blood")
NO_ITEMS = "bow in hand, sword, spear, mace, club, weapon in hand, horse"


def negative(shot) -> str:
    sid, who = shot[0], shot[3]
    n = NEG_BASE
    if sid != "s21":
        n += ", " + NO_ITEMS
    if who in ("nak", "sah", "yud", "arj", "bhi"):
        n += ", modern clothes"
    return n


# Captions: the recording's wording (best reading, EP2_PREP_REPORT 2a); unclear spots use the approved script text.
SUBS = [
    (0.00, 1.79, "యక్ష ప్రశ్నలు"),
    (6.05, 10.88, "నీ నలుగురు తమ్ముళ్లు నీ కళ్ల ముందే ప్రాణం లేకుండా పడి ఉన్నారు."),
    (11.43, 13.97, "ఒక్కరిని మాత్రమే బతికిస్తాను అంటే —"),
    (14.34, 22.11, "మీరు ఎవరిని ఎంచుకుంటారు? బలవంతుడైన భీముణ్ణా? గొప్ప విలుకాడు అర్జునుణ్ణా?"),
    (22.75, 26.31, "ఈ ప్రశ్న ఒకప్పుడు మహారాజు ధర్మరాజుకే ఎదురైంది."),
    (26.75, 32.92, "మహాభారతం అరణ్య పర్వంలో జరిగిన ఈ ఘట్టం యక్ష ప్రశ్నలుగా ప్రసిద్ధి చెందింది."),
    (33.41, 39.43, "ఒక రోజు పాండవులు అరణ్యంలో ఉన్నప్పుడు, ఒక బ్రాహ్మణుడు పరుగెత్తుకొచ్చాడు."),
    (39.43, 44.72, "తన అరణి కర్రలు ఒక జింక కొమ్ములకు చిక్కుకుపోయాయి."),
    (44.72, 47.74, "\"దయచేసి వాటిని తీసుకురండి\" అని వేడుకున్నాడు."),
    (47.94, 51.06, "ఐదుగురు అన్నదమ్ములూ ఆ జింక వెంట పరుగెత్తారు."),
    (51.49, 54.49, "కానీ ఎంత వెతికినా ఆ జింక కనిపించలేదు."),
    (54.83, 58.26, "అలసట… విపరీతమైన దాహం."),
    (58.55, 63.06, "నీళ్ల కోసం ధర్మరాజు నకులుణ్ణి పంపాడు."),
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
    (111.72, 119.18, "అదే గొంతు మళ్లీ — \"నా ప్రశ్నలకు సమాధానం చెప్పు.\""),
    (119.18, 122.50, "ఈసారి ధర్మరాజు తొందరపడలేదు."),
    (122.50, 127.83, "\"అడగండి, మీ ప్రశ్నలకు సమాధానం చెబుతాను\" అన్నాడు వినయంగా."),
    (127.83, 133.12, "ఒక యక్షుడు ప్రత్యక్షమయ్యాడు. ప్రశ్నలు మొదలయ్యాయి —"),
    (133.74, 138.10, "\"భూమి కంటే బరువైనది ఏది?\" — \"తల్లి.\""),
    (138.10, 142.49, "\"ఆకాశం కంటే ఎత్తైనది ఏది?\" — \"తండ్రి.\""),
    (142.49, 147.12, "\"గాలి కంటే వేగంగా వెళ్లేది ఏది?\" — \"మనసు.\""),
    (147.12, 151.60, "\"గడ్డి కంటే వేగంగా పెరిగేది ఏది?\" — \"చింత.\""),
    (151.60, 159.49, "చివరగా యక్షుడు ఒక గొప్ప ప్రశ్న అడిగాడు — \"ప్రపంచంలో అతిపెద్ద ఆశ్చర్యం ఏమిటి?\""),
    (159.49, 166.80, "ధర్మరాజు సమాధానం ఇచ్చాడు: \"రోజూ ఎంతోమంది చనిపోతున్నా —"),
    (166.80, 174.11, "మిగిలినవాళ్లు తాము మాత్రం శాశ్వతంగా ఉంటామనుకోవడమే ఈ ప్రపంచంలోనే అతి పెద్ద ఆశ్చర్యం.\""),
    (174.60, 178.56, "ధర్మరాజు సమాధానాలకు యక్షుడు సంతోషించాడు."),
    (178.56, 184.45, "\"నీ జ్ఞానానికి మెచ్చాను. నీ తమ్ముళ్లలో ఒక్కరిని బతికిస్తాను."),
    (184.45, 186.05, "ఎవరిని కోరుకుంటావు?\""),
    (186.05, 191.99, "ధర్మరాజు ఒక్క క్షణం కూడా ఆలస్యం చేయకుండా — \"నకులుణ్ణి బతికించండి\" అన్నాడు."),
    (191.99, 193.87, "యక్షుడు ఆశ్చర్యపోయాడు —"),
    (193.87, 201.23, "\"పది వేల ఏనుగుల బలం ఉన్న భీముడు వద్దా? కుడిభుజం లాంటి అర్జునుడు వద్దా?\""),
    (201.23, 203.53, "అప్పుడు ధర్మరాజు ఇలా చెప్పాడు —"),
    (203.53, 207.82, "\"మా తండ్రికి ఇద్దరు భార్యలు — కుంతి, మాద్రి."),
    (207.82, 210.73, "కుంతి కుమారుడిగా నేను బతికే ఉన్నాను."),
    (210.73, 214.68, "అలాగే మాద్రి కుమారులలో కూడా ఒకరు బతికి ఉండాలి."),
    (214.68, 217.09, "ఇద్దరు తల్లులూ నాకు సమానమే."),
    (217.09, 219.61, "అందుకే నకులుణ్ణి కోరుకున్నాను.\""),
    (219.61, 224.63, "ఆ మాట విన్న యక్షుడు నిజరూపం చూపించాడు."),
    (224.91, 227.63, "ఆయన మామూలు యక్షుడు కాదు — సాక్షాత్తు ధర్మదేవుడు, యమధర్మరాజు!"),
    (228.03, 234.74, "ధర్మరాజు తండ్రి తన కుమారుడి న్యాయబుద్ధికి మెచ్చి, నలుగురు తమ్ముళ్లనూ బతికించాడు."),
    (235.79, 239.84, "ఈ కథ మనకు నేర్పే పాఠం ఒకటి —"),
    (239.84, 247.71, "నిజమైన న్యాయం అంటే మనకు ఇష్టమైనవాళ్లకే ప్రాధాన్యత ఇవ్వడం కాదు, అందరినీ సమానంగా చూడటం."),
    (247.71, 253.10, "ఇంట్లో ఇద్దరు పిల్లలుంటే, ఇష్టమైనవాడికే పెద్ద వాటా ఇవ్వడం…"),
    (253.10, 258.69, "ఆఫీసులో దగ్గరివాళ్లకే ప్రమోషన్ ఇవ్వడం — ఇవి మనం రోజూ చూసే అన్యాయాలు."),
    (258.97, 264.80, "ధర్మరాజులా ఆలోచిస్తే, మన కుటుంబంలోనూ సమాజంలోనూ న్యాయం నిలబడుతుంది."),
    (264.80, 270.09, "మరి మీరే ధర్మరాజు స్థానంలో ఉంటే ఎవరిని బతికించమని అడిగేవారు?"),
    (270.77, 272.49, "మీ సమాధానాన్ని కామెంట్‌లో చెప్పండి."),
    (273.06, 277.37, "ఇలాంటి కథల కోసం HKstories ని ఫాలో అవ్వండి!"),
]
