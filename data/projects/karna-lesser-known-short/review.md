# HKstories · Mode B · Karna — research & script review (REVISION 3.1 — rev 3 approved in principle; image generation awaiting approval)

Topic: *Interesting and lesser-known events from Karna's life in the Mahabharata* · Telugu · YouTube Short 9:16 · ≤ 120 s
Stage: **research + script only.** No images, no model downloads, no renders. Octopus benchmark and Phase 1 untouched.

## 0. Revision log
### Rev 3.1 (your final Telugu corrections; rev 3 approved in principle)
| Scene | New Telugu | Source check |
|---|---|---|
| 10 | కవచాన్ని శరీరం నుంచి కోసి, కుండలాలను తీసి, నవ్వుతూ దానం చేశాడు. (rest unchanged) | CE Vana 3.294.35–38: cut the armour from his body; likewise cut out the ear-rings and gave them; smiling again and again. “తీసి” is gentler than the text's “cut out”, but the fact is the same. C4 and C5 unchanged. |
| 16 | …రథచక్రం భూమిలో కూరుకుపోయింది; గురువు శాపం వల్ల అవసరమైన సమయంలో బ్రహ్మాస్త్రం అతనికి గుర్తుకు రాలేదు. | CE 8.66.42 (Rama's weapon *apratibhāti*) + curse 12.3.30–31 (the brahmastra will not come to mind at his time of death). It still names only the brahmastra and only “at the needed moment”, not “forgot all weapons”. C10 unchanged. Highlight is now **గుర్తుకు రాలేదు**. |
| 17 | అలా నీ అన్నకు శాపం తగిలింది; అతడు ఎందరో చేతిలో మోసపోయాడు — అని నారదుడు వివరించాడు. (question unchanged) | CE 12.5.15a *evaṃ śaptas tava bhrātā bahubhiś cāpi vañcitaḥ*. “By many” stays with “deceived” only. No quotation marks. C1 unchanged. Hook H2 updated to match. |

Also fixed: section 9 still said Indra-as-Brahmin has “a faint divine glow in the eyes”. It now matches rev 3: **no glow**, so that only Surya glows in scene 9.
Validation: `studio check` **PASS** (17 scenes, 16 claims). Pytest 16/16. Length is now **236 words** (+8): see section 6.

### Rev 3
| # | Your request | What the source says | Change |
|---|---|---|---|
| 1 | Scene 9: dream warning first, then Indra-Brahmin receiving | CE Vana 3.284.7–9: at night, while Karna slept on a costly bed, Surya came *as a handsome Veda-learned Brahmin* (*brāhmaṇo vedavid bhūtvā … rūpavān*). 3.294.1–5: Indra came *in Brahmin disguise* and asked for the armour and ear-rings | Scene 9 is now **two shots**, cut at the comma: **A** night dream — Surya with a golden glow and halo (so he cannot be confused with Indra, who also looks like a Brahmin) warns the sleeping Karna; **B** daylight — Karna with joined hands, an ordinary old Brahmin with **no** glow stretches out his palms. The cutting itself stays in scene 10. The rev 2 river-at-sunrise setting was not in the text and is gone. |
| 2 | Scene 13: remove the embrace unless the source supports it | **The source does support it.** CE Bhishma 6.117.4: Karna, voice choked with tears, fell at Bhishma's feet. 6.117.7: Bhishma sent the guards away and **embraced him with one arm, like a father his son** (*piteva putraṃ gāṅgeyaḥ pariṣvajyaikabāhunā*). Ganguli Bhishma Parva CXXII says the same | Following your instruction, Karna now **kneels beside the arrow-bed, listening with tears**, as the main action. Bhishma's one arm rests on his shoulder (the gesture in 6.117.7), not a full embrace. Kneeling pose, dusk and torches are labelled **artistic visualization**. If you prefer no physical contact at all, I'll remove the arm. |
| 3 | Scene 16 wording; keep the two curses distinct | CE 8.66.42: the chariot reeled *brāhmaṇasyābhiśāpāt* (from the Brahmin's curse); the weapon from Rama *apratibhāti* (did not come to mind). 8.66.59: the earth swallowed the wheel. Parashurama's curse, 12.3.30–31: the brahmastra will come to mind *except at your time of death, when you meet your equal* | Now: “…బ్రాహ్మణుడి శాపంతో రథచక్రం భూమిలో **కూరుకుపోయింది**; గురువు శాపంతో పరశురాముడి అస్త్రం **స్ఫురించలేదు**.” Each curse is named with its own effect. “రెండు శాపాలూ ఆ పోరాటంలోనే ఫలించాయి” was dropped: it is now redundant, and dropping it saves time. |
| 4 | Scene 17: exact wording of the Narada line | CE 12.5.15a: *evaṃ śaptas tava bhrātā bahubhiś cāpi vañcitaḥ* = “**thus** your brother **was cursed**, and **deceived by many** as well”. Ganguli Santi Parva V: “Even thus had thy brother been cursed and beguiled by many.” “By many” goes only with “deceived”. The rev 2 line (“ఎందరో శపించారు, ఎందరో మోసం చేశారు”) was a **paraphrase that overstated** the curses | Quotation marks removed. Now presented as Narada's explanation: “అలా నీ అన్న శాపాలకు గురయ్యాడు, ఎందరి చేతిలోనో మోసపోయాడు — అని నారదుడు వివరించాడు.” Hook H2 updated the same way. |
| 5 | Recheck all scenes (narration ↔ visual and quotes) | Quotes compared with the CE | **Scene 2** quote now follows 12.1.43 closely (“ఎలా శాపం పొందాడు? … ఎలా మింగింది?”; rev 2 had “ఎందుకు” and dropped the curse question). **Scene 8** quote now follows 12.3.30–31 (“నీ మరణ సమయంలో, సమానుడితో పోరాడేటప్పుడు … స్ఫురించదు”; rev 2's “అవసరమైన క్షణంలో … గుర్తుకు రాదు” was looser), and the visual now shows Karna fallen, trembling, with joined hands, as 12.3.29 says. **Scene 10** adds the flower rain (3.294.37). **Scene 13** quote is marked as condensed from 6.117.9, 10 and 13. Every visual now carries a source note, with artistic elements labelled. Full table in section 7. |
| 6 | Keep A1, all eight reasons, script structure | — | Kept: 17 scenes, same order, same countdown 1–8. |
| 7 | Durations and voice-over timing | — | Section 6: **228 words, storyboard total 118.2 s**, realistic VO range below. |

Earlier revisions: rev 2 (Surya dream verified in the CE Vana, C8 informants, Telugu rewrites); rev 1 (claim ids, attribution carry-forward). Backups of rev 1 and rev 2 were kept outside the repo.

## 1. How the research was done
- **Primary texts, read directly** (not from memory, not from blogs):
  - *Mahabharata, Critical Edition* (BORI, Pune), Sanskrit e-text on GRETIL (Göttingen). Books 1, 3, 5, 6, 8 and 12 were checked. Verse numbers are CE numbers.
  - K. M. Ganguli's English translation (1883–96, public domain, Project Gutenberg vols 1–3). It follows the **vulgate** (Nilakantha) text; differences from the CE are noted.
- The CE e-text includes **star passages** (*) and **appendix passages** (@): lines found only in some manuscripts, outside the constituted text. That is how manuscript-dependent material was separated from the core text.
- Popular claims were checked by web search; anything not found in the text is excluded.
- Not accessible here: the Telugu *Andhra Mahabharatamu* (Kavitrayam). Nothing in the script relies on it.

## 2. Research findings — by category

### A. Original epic account (verified in the CE constituted text **and** Ganguli)
| Event | CE reference |
|---|---|
| Yudhishthira asks Narada how the earth swallowed his brother's wheel and how he was cursed; says Karna's feet resembled Kunti's | Shanti 12.1.41–43, 12.2.1 |
| Narada lists 8 causes of Karna's fall, ending (12.5.15) “thus your brother was cursed, and deceived by many as well” | Shanti 12.5.11–15 |
| Brahmin's curse after Karna accidentally killed a homa cow — “the earth will swallow your wheel” | Shanti 12.2.20–24; Karna 8.29.31–33 |
| Karna told Parashurama “I am a Brahmin of the Bhrigu lineage”; worm **Alarka**; he did not move; curse | Shanti 12.2.15, 12.3.9–31; Karna 8.29.4–7 |
| Surya, appearing as a Veda-learned Brahmin, warned the sleeping Karna in a dream at night; he still gave armour and ear-rings to Indra disguised as a Brahmin; cut them off smiling; no scar | Vana 3.284.6–15, 3.286.17, 3.294.1–5, 3.294.30–38 |
| Earlier name **Vasusena**; by that deed he became **Vaikartana** | Adi 1.104.15, 1.104.21; Vana 3.294.38 |
| Promise to Kunti: will spare four brothers; she will always have five sons | Udyoga 5.144.20–22 |
| Bhishma counted him “half a ratha” | Shanti 12.5.12 |
| Karna falls at Bhishma's feet in tears; Bhishma sends the guards away and embraces him with one arm “like a father his son”; then: “you are Kaunteya, not Radheya… no hatred… harsh words to curb your ardour / so the family would not split” | Bhishma 6.117.7–13 |
| Shalya's secret promise to Yudhishthira (*tejovadha*) | Udyoga 5.8.27–28, 5.18.23 |
| Final duel: chariot reeled from the Brahmin's curse and the earth seized the wheel; Rama's weapon “did not shine forth” (Parashurama's curse) | Karna 8.66.42, 8.66.59–64 |
| Coronation: bowed to Adhiratha with head still wet from the abhisheka | Adi 1.127.2–4 |
| Wrestled Jarasandha; received the town **Malini** | Shanti 12.5.1–7 |
| Refused Krishna's offer out of love for Radha and Adhiratha | Udyoga 5.138.15, 5.139.5–7 |
| Yudhishthira cursed women that they could not keep secrets (sensitive; not used) | Shanti 12.6.10 |

### B. Disputed or version-dependent claims
- **Draupadi's “I will not choose a Suta”**: in Ganguli (Adi 190), but a **star passage (*1827)** in the CE, found only in some manuscripts. *Disputed*; not narrated.
- **Cow or calf?** Shanti 12.2.20 says the homa cow; Karna's own account (Karna 8.29.33) says the *calf* of the homa cow. The script says హోమధేనువు, attributed to the Shanti Parva.
- **“Vaikartana”**: the text says “by that deed” (1.104.21; 3.294.38). Elsewhere the epic also uses it as “son of Vikartana (the Sun)”. The script gives the textual explanation, with attribution.
- **“Forgot the Brahmastra”**: CE 8.66.42 says Rama's weapon “did not shine forth”, yet Karna still invokes a brahmastra in the same duel (8.66.48; 8.67.8). Order in the CE: 8.66.42 wheel falls, chariot reels, Rama's weapon does not shine forth → 8.66.48 he invokes a brahmastra → 8.66.59 earth swallows the wheel → 8.67.8 brahmastra again. Rev 3.1 says “అవసరమైన సమయంలో బ్రహ్మాస్త్రం అతనికి గుర్తుకు రాలేదు”: true of the moment in 8.66.42 and matching the curse (12.3.30–31). It does not say he forgot all weapons or never used one again. A manuscript variant, star passage *1123 (not in the CE text), says outright “the great brahma weapon vanished from his mind”.
- **Bhishma's informants**: CE names Narada, Vyasa and Krishna; Ganguli names Narada and Vyasa. Not narrated.
- **Surya's dream in the Adi Parva**: only an appendix passage in the CE Adi Parva (1.104.17 @060), but **constituted text in the Vana Parva** (3.284). The script cites the Vana Parva.

### C. Later retellings and traditional beliefs (not the Vyasa text) — excluded
| Popular claim | Why excluded |
|---|---|
| Karna's wife was named Vrushali | The epic does not name her; the name is from modern Marathi literature (Shivaji Sawant's Mrityunjaya, 1967; Ranjit Desai's Radheya). Sources: https://en.wikipedia.org/wiki/Wives_of_Karna |
| In heaven Karna received gold instead of food; this is the origin of Pitru Paksha / Mahalaya | Traditional belief / later devotional story; not found in the Mahabharata texts checked. Only usable as 'సంప్రదాయ విశ్వాసం'. Sources: https://en.wikipedia.org/wiki/Pitri_Paksha |
| Dying Karna broke his gold tooth and gave it to Krishna disguised as a Brahmin | Folk tale; no Mahabharata source found (only blogs). Unsupported — not narrated. |
| The Earth goddess (Bhudevi) cursed Karna, so his wheel sank | Popular retelling; the Vyasa text (CE 8.66.42, 12.2) attributes the wheel to the Brahmin's curse. Not narrated. |
| Karna completely forgot the Brahmastra and could not use any divine weapon | Over-simplified: in the CE duel he still invokes a brahmastra (8.66.48, 8.67.8). Use C10 wording instead. |
| Karna's bow was the 'Vijaya' bow given by Parashurama; famous dialogues of NTR's 'Daana Veera Soora Karna' (1977) | Later/cinematic material not verified against the epic; the film is a 20th-century retelling. Not narrated. |

## 3. Three storytelling angles
| | Angle | Emotional driver | Why it works for Telugu viewers | Risk |
|---|---|---|---|---|
| **A1 (recommended)** | **నారదుడి చిట్టా — కర్ణుడిని ఓడించిన 8 కారణాలు**: the epic's own list of why Karna fell | tragic irony + countdown curiosity | Telugu audiences know Karna as the noble loser (NTR's *Daana Veera Soora Karna*); this shows *why*, from the source itself | fast pace; some episodes familiar |
| A2 | **కర్ణుడికి ముందే తెలుసు**: he knew he was Kunti's son and still chose loyalty | loyalty, foster-mother's love | very emotional; Radha's milk, the wet-head bow to Adhiratha | the Krishna–Karna dialogue is well known; less “lesser-known” |
| A3 | **సినిమా కర్ణుడు vs వ్యాసుడి కర్ణుడు**: myth vs text | surprise, credibility | builds HKstories' trust brand | may upset devotees/film fans; needs very careful tone |

## 4. Three opening hooks
1. **H1 (recommended):** “కర్ణుడిని ఓడించింది అర్జునుడి బాణం ఒక్కటేనా? మహాభారతం ప్రకారం — కాదు.” (C1)
2. H2: “కర్ణుడి మరణం తర్వాత నారదుడు ధర్మరాజుకు వివరించాడు — అలా నీ అన్నకు శాపం తగిలింది; అతడు ఎందరో చేతిలో మోసపోయాడు.” (C1, CE 12.5.15a, given as an explanation without quotation marks; used as the closing line instead)
3. H3: “పట్టాభిషేకపు నీళ్ళు ఇంకా ఆరని తలతో, ఒక రాజు ఒక సారథి కాళ్ళకు నమస్కరించాడు — అతనే కర్ణుడు.” (C11; best hook for A2)

## 5. Recommendation: A1 + H1 (unchanged)
- The structure *is* the source: Yudhishthira's question (12.1.43) and Narada's list (12.5.11–15) frame the video, so nothing is invented.
- Every narrated beat is verified in the CE constituted text, and in Ganguli.
- Familiar episodes get new, verifiable details: the Bhrigu-lineage claim, Alarka, the homa cow, Karna smiling as he cut, Vaikartana, Shalya's secret pact, Bhishma's reasons.
- H1 is a 3-second question; the payoff is emotional without exaggeration: Yudhishthira's “నా అన్న” (scene 2) is answered by Narada's “నీ అన్న” (scene 17).

## 6. Telugu narration script (rev 3.1: 236 words, 17 scenes, storyboard total 118.2 s)
1. కర్ణుడిని ఓడించింది అర్జునుడి బాణం ఒక్కటేనా? మహాభారతం ప్రకారం — కాదు.
2. శాంతి పర్వం ప్రకారం, ధర్మరాజు నారదుడిని అడిగాడు: 'నా అన్న కర్ణుడు ఎలా శాపం పొందాడు? అతని రథచక్రాన్ని భూమి ఎలా మింగింది?'
3. నారదుడు చెప్పిన కారణాలు ఒకటి కాదు — ఎనిమిది.
4. ఒకటి — బ్రాహ్మణుడి శాపం. అదే పర్వం ప్రకారం, కర్ణుడి బాణం పొరపాటున ఒక హోమధేనువును చంపింది.
5. 'యుద్ధంలో నీ రథచక్రాన్ని భూమి మింగుతుంది' — అని ఆ బ్రాహ్మణుడు శపించాడు.
6. రెండు — గురువు శాపం. అదే పర్వం ప్రకారం, 'నేను భృగువంశపు బ్రాహ్మణుడిని' అని చెప్పి, కర్ణుడు పరశురాముడి దగ్గర బ్రహ్మాస్త్రం నేర్చుకున్నాడు.
7. గురువు ఒడిలో నిద్రిస్తుంటే, అలర్కం అనే పురుగు కర్ణుడి తొడను తొలిచింది. గురువు కోసం అతను కదలలేదు.
8. నిజం తెలిసిన పరశురాముడు శపించాడు: 'నీ మరణ సమయంలో, సమానుడితో పోరాడేటప్పుడు ఆ బ్రహ్మాస్త్రం నీకు స్ఫురించదు.'
9. మూడు — ఇంద్రుడి మాయ. వనపర్వం ప్రకారం, సూర్యుడు కలలో హెచ్చరించినా, బ్రాహ్మణ వేషంలో వచ్చిన ఇంద్రుడికి కర్ణుడు కవచకుండలాలు ఇచ్చేశాడు.
10. కవచాన్ని శరీరం నుంచి కోసి, కుండలాలను తీసి, నవ్వుతూ దానం చేశాడు. ఆదిపర్వం ప్రకారం, ఆ పని వల్లే అతను 'వైకర్తనుడు' అయ్యాడు.
11. నాలుగు — కుంతికి ఇచ్చిన మాట. ఉద్యోగ పర్వం ప్రకారం: 'అర్జునుడిని తప్ప నీ కొడుకులెవరినీ చంపను.'
12. ఐదు — భీష్ముడి అవమానం. శాంతి పర్వం ప్రకారం, యోధుల లెక్కలో భీష్ముడు కర్ణుడిని 'అర్ధరథుడు' అన్నాడు.
13. కానీ భీష్మ పర్వం ప్రకారం, అంపశయ్యపై భీష్ముడు అన్నాడు: 'నువ్వు కుంతి కొడుకువి. నీపై ద్వేషం లేదు. కుటుంబం చీలకూడదనే కఠినంగా మాట్లాడాను.'
14. ఆరు — శల్యుడి రహస్య ఒప్పందం. ఉద్యోగ పర్వం ప్రకారం, సారథిగా కర్ణుడి ధైర్యాన్ని దెబ్బతీస్తానని శల్యుడు ముందే ధర్మరాజుకు మాటిచ్చాడు.
15. ఏడు, ఎనిమిది — కృష్ణుడి వ్యూహం, అర్జునుడి దివ్యాస్త్రాలు.
16. కర్ణ పర్వం ప్రకారం, చివరి పోరాటంలో బ్రాహ్మణుడి శాపంతో రథచక్రం భూమిలో కూరుకుపోయింది; గురువు శాపం వల్ల అవసరమైన సమయంలో బ్రహ్మాస్త్రం అతనికి గుర్తుకు రాలేదు.
17. అలా నీ అన్నకు శాపం తగిలింది; అతడు ఎందరో చేతిలో మోసపోయాడు — అని నారదుడు వివరించాడు. ఈ ఎనిమిదింటిలో కర్ణుడిని ఎక్కువగా దెబ్బతీసింది ఏది?

`studio check`: **PASS**. Every factual sentence links to a claim, every scriptural claim is attributed, and no banned phrases. Its one warning: 236 words ≈ 105–149 s at its widest speaking-rate band.

**Realistic voice-over estimate.** 236 words, about 1,560 Telugu characters without spaces:
| Delivery | Speech | + pauses between scenes (16 × 0.4–0.6 s) | Total |
|---|---|---|---|
| brisk storyteller, 125 wpm | 113 s | +6–10 s | **≈ 120–123 s** |
| calm documentary, 118 wpm | 120 s | +6–10 s | ≈ 126–130 s |
| slow, emotional, 110 wpm | 129 s | +6–10 s | ≈ 135–138 s |

**After rev 3.1 (+8 words) even a brisk read is about 120–123 s, just over the 120 s target.** The storyboard's 118.2 s total is a squeezed estimate. Fallback (a) alone brings a brisk read under 120 s; (a)+(b) bring a calm read to about 120–124 s. None is applied yet; your call after the voice is recorded. Fallbacks, in order, without changing the structure: (a) scene 15 becomes a silent 3 s card, saving about 4 s (“ఏడు, ఎనిమిది” shown on screen only); (b) shorten scene 13 to “'నువ్వు కుంతి కొడుకువి. కుటుంబం చీలకూడదనే కఠినంగా మాట్లాడాను.'”, saving about 2 s; (c) drop “అదే పర్వం ప్రకారం” in scene 6, saving about 1 s, since attribution carries forward from scene 4. Your real recording decides: `studio voice` measures it and the build fits the scenes to it.
**Pronunciation notes:** భృగువంశపు (bhṛ-gu-vam-śa-pu), వైకర్తనుడు (vai-kar-ta-nu-ḍu), అలర్కం (a-lar-kam), అర్ధరథుడు (ar-dha-ra-thu-ḍu), హోమధేనువు (hō-ma-dhē-nu-vu), స్ఫురించదు (sphu-rin-cha-du, scene 8), కుండలాలను (kuṇ-ḍa-lā-la-nu), కవచకుండలాలు (ka-va-cha-kuṇ-ḍa-lā-lu), కూరుకుపోయింది (kū-ru-ku-pō-yin-di).
**Please review as a native speaker:** the Telugu was written by me.

## 7. Scene-by-scene storyboard (rev 3)
Captions are split into lines of ≤ 30 characters; **bold** marks the highlighted words (yellow in the video). Duration is estimated speech plus padding; your recording decides the real timing. The italic note in each Visual cell gives the source for what is shown and labels anything that is **artistic visualization**.
Character tags: [Karna] = base design (section 9); [Karna + kavacha] = natural golden armour and sun-disc ear-rings (scenes 4–10); [Karna, after Indra] = bronze armour, no ear-rings.

| # | Beat | Narration | Est. s | Visual | Camera | Highlighted captions | Claims |
|---|---|---|---|---|---|---|---|
| 1 | hook | కర్ణుడిని ఓడించింది అర్జునుడి బాణం ఒక్కటేనా? మహాభారతం ప్రకారం — కాదు. | 4.8 | [Karna, after Indra], standing alone on a battlefield at sunset, back three-quarter view, a single arrow streaking past in the foreground, dust and smoke _(Symbolic hook image; not a specific event.)_ | slow push-in on Karna's silhouette; arrow streak foreground | కర్ణుడిని ఓడించింది అర్జునుడి / **బాణం** ఒక్కటేనా? / మహాభారతం ప్రకారం — **కాదు**. | C1 |
| 2 | context | శాంతి పర్వం ప్రకారం, ధర్మరాజు నారదుడిని అడిగాడు: 'నా అన్న కర్ణుడు ఎలా శాపం పొందాడు? అతని రథచక్రాన్ని భూమి ఎలా మింగింది?' | 7.6 | grieving king Yudhishthira in white mourning cloth asking sage Narada, who has a white beard and a veena, on the bank of the Ganga at dusk, funeral smoke in the distance _(Ganga bank and grief: 12.1.8. Funeral smoke is artistic.)_ | drift-left, slow | శాంతి పర్వం ప్రకారం, / ధర్మరాజు నారదుడిని అడిగాడు: / '**నా అన్న** కర్ణుడు **ఎలా శాపం** / పొందాడు? / అతని రథచక్రాన్ని భూమి ఎలా / మింగింది?' | C16 |
| 3 | context | నారదుడు చెప్పిన కారణాలు ఒకటి కాదు — ఎనిమిది. | 5.0 | CARD: **8** కారణాలు — శాపాలు · మాయ · మాట · వ్యూహం (మూలం: మహాభారతం (BORI) 12.5.11–15) | static | నారదుడు చెప్పిన కారణాలు ఒకటి కాదు — / **ఎనిమిది**. | C1 |
| 4 | secret-1 | ఒకటి — బ్రాహ్మణుడి శాపం. అదే పర్వం ప్రకారం, కర్ణుడి బాణం పొరపాటున ఒక హోమధేనువును చంపింది. | 5.8 | [Karna + kavacha], young, kneeling remorsefully beside a fallen white cow near a seaside hermitage with a sacred fire, an angry elderly Brahmin standing over him, bow lying on the sand _(Sea-coast near the Mahendra hermitage, accident, Karna informs the Brahmin: 12.2.17–21. Composition artistic.)_ | rise (low to eye level) | ఒకటి — **బ్రాహ్మణుడి శాపం**. / అదే పర్వం ప్రకారం, / కర్ణుడి బాణం **పొరపాటున** ఒక / హోమధేనువును చంపింది. | C2 |
| 5 | secret-1 | 'యుద్ధంలో నీ రథచక్రాన్ని భూమి మింగుతుంది' — అని ఆ బ్రాహ్మణుడు శపించాడు. | 4.8 | close-up of a golden chariot wheel half-sunk into cracked dark earth, dust rising, ominous red sky _(Symbolic: the curse's content (12.2.24).)_ | push-in on the wheel | 'యుద్ధంలో నీ **రథచక్రాన్ని** భూమి / **మింగుతుంది**' — / అని ఆ బ్రాహ్మణుడు శపించాడు. | C2 |
| 6 | secret-2 | రెండు — గురువు శాపం. అదే పర్వం ప్రకారం, 'నేను భృగువంశపు బ్రాహ్మణుడిని' అని చెప్పి, కర్ణుడు పరశురాముడి దగ్గర బ్రహ్మాస్త్రం నేర్చుకున్నాడు. | 8.8 | [Karna + kavacha], young, dressed as a young Brahmin student with sacred thread, sitting cross-legged as a disciple before the sage Parashurama, an elderly ascetic with white matted hair and beard holding a battle axe, Mahendra mountain hermitage at dawn _(Mahendra mountain: 12.2.17. Brahmin-student dress is artistic (he claimed to be a Bhargava Brahmin).)_ | drift-right | రెండు — **గురువు శాపం**. / అదే పర్వం ప్రకారం, / 'నేను **భృగువంశపు** బ్రాహ్మణుడిని' / అని చెప్పి, / కర్ణుడు పరశురాముడి దగ్గర / బ్రహ్మాస్త్రం నేర్చుకున్నాడు. | C3 |
| 7 | secret-2 | గురువు ఒడిలో నిద్రిస్తుంటే, అలర్కం అనే పురుగు కర్ణుడి తొడను తొలిచింది. గురువు కోసం అతను కదలలేదు. | 6.2 | [Karna + kavacha], young, seated under a tree, sage Parashurama asleep with his head on Karna's lap, a small dark bristled worm biting Karna's thigh, a trickle of blood, Karna's face enduring pain silently _(Alarka bristled worm: 12.3.13. Tree setting artistic.)_ | slow push-in to Karna's face | గురువు ఒడిలో నిద్రిస్తుంటే, / **అలర్కం** అనే పురుగు కర్ణుడి / తొడను తొలిచింది. / గురువు కోసం అతను **కదలలేదు**. | C3 |
| 8 | secret-2 | నిజం తెలిసిన పరశురాముడు శపించాడు: 'నీ మరణ సమయంలో, సమానుడితో పోరాడేటప్పుడు ఆ బ్రహ్మాస్త్రం నీకు స్ఫురించదు.' | 7.0 | [Karna + kavacha], young, fallen on the ground trembling with joined hands, before the angry sage Parashurama who stands over him with a bitter half-smile, Mahendra mountain hermitage, gathering clouds _(Karna fallen, trembling, joined hands; Rama angry yet half-smiling: 12.3.29.)_ | pull-out | నిజం తెలిసిన పరశురాముడు / శపించాడు: / 'నీ **మరణ సమయంలో**, / సమానుడితో పోరాడేటప్పుడు ఆ / బ్రహ్మాస్త్రం నీకు / **స్ఫురించదు**.' | C3 |
| 9 | secret-3 | మూడు — ఇంద్రుడి మాయ. వనపర్వం ప్రకారం, సూర్యుడు కలలో హెచ్చరించినా, బ్రాహ్మణ వేషంలో వచ్చిన ఇంద్రుడికి కర్ణుడు కవచకుండలాలు ఇచ్చేశాడు. | 8.3 |  **Shot A:** night, [Karna + kavacha], asleep on a rich royal bed in a dim chamber, above him in a dream-like golden glow [surya-dream] leaning close and warning him with a raised hand, soft dream haze **Shot B:** daylight, [Karna + kavacha], standing with joined hands in welcome before [indra-brahmin] who stretches out his open palms asking for the golden armour and ear-rings, simple royal courtyard _(Shot A = dream warning (Vana 3.284.7–15: night, Karna asleep, Surya as a Veda-learned Brahmin). Shot B = Indra in Brahmin disguise asks for armour and ear-rings (3.294.1–5). The cutting itself is scene 10. Settings, lighting and the halo are artistic visualization.)_ | A: slow push-in toward the glowing dream figure; B: slow drift-right from the Brahmin's open palms to Karna's face (cut at the comma after “హెచ్చరించినా,”) | మూడు — ఇంద్రుడి మాయ. / వనపర్వం ప్రకారం, / సూర్యుడు కలలో **హెచ్చరించినా**, / బ్రాహ్మణ వేషంలో వచ్చిన / ఇంద్రుడికి కర్ణుడు **కవచకుండలాలు** / ఇచ్చేశాడు. | C4 |
| 10 | secret-3 | కవచాన్ని శరీరం నుంచి కోసి, కుండలాలను తీసి, నవ్వుతూ దానం చేశాడు. ఆదిపర్వం ప్రకారం, ఆ పని వల్లే అతను 'వైకర్తనుడు' అయ్యాడు. | 7.6 | [Karna + kavacha], close-up, with a faint serene smile, peeling the golden armour away from his chest with a blade, offering the glowing golden ear-rings in his other palm, celestial flowers falling from the sky, no gore, divine golden light _(Cutting, smiling, divine drums and flower rain: 3.294.35–38. No-gore depiction is an editorial choice (the text says no scar remained).)_ | slow pull-out | కవచాన్ని శరీరం నుంచి కోసి, / కుండలాలను తీసి, / **నవ్వుతూ** దానం చేశాడు. / ఆదిపర్వం ప్రకారం, / ఆ పని వల్లే అతను '**వైకర్తనుడు**' / అయ్యాడు. | C4, C5 |
| 11 | secret-4 | నాలుగు — కుంతికి ఇచ్చిన మాట. ఉద్యోగ పర్వం ప్రకారం: 'అర్జునుడిని తప్ప నీ కొడుకులెవరినీ చంపను.' | 6.1 | [Karna, after Indra], standing on the bank of the Ganga facing queen Kunti, a middle-aged woman in a cream sari with tears in her eyes, Karna's hand on his heart, afternoon sun _(Ganga bank meeting: Udyoga 5.143–144. Pose artistic.)_ | drift-left | నాలుగు — / **కుంతికి** ఇచ్చిన మాట. / ఉద్యోగ పర్వం ప్రకారం: / '**అర్జునుడిని తప్ప** నీ / కొడుకులెవరినీ చంపను.' | C6 |
| 12 | secret-5 | ఐదు — భీష్ముడి అవమానం. శాంతి పర్వం ప్రకారం, యోధుల లెక్కలో భీష్ముడు కర్ణుడిని 'అర్ధరథుడు' అన్నాడు. | 6.4 | CARD: **½** అర్ధరథుడు — భీష్ముడి లెక్కలో · శాంతి పర్వం (మూలం: మహాభారతం (BORI) 12.5.12) | static | ఐదు — భీష్ముడి అవమానం. / శాంతి పర్వం ప్రకారం, / యోధుల లెక్కలో భీష్ముడు / కర్ణుడిని '**అర్ధరథుడు**' అన్నాడు. | C7 |
| 13 | secret-5 | కానీ భీష్మ పర్వం ప్రకారం, అంపశయ్యపై భీష్ముడు అన్నాడు: 'నువ్వు కుంతి కొడుకువి. నీపై ద్వేషం లేదు. కుటుంబం చీలకూడదనే కఠినంగా మాట్లాడాను.' | 8.6 | [Karna, after Indra], kneeling at the side of the ancient warrior Bhishma, very old with a long white beard, lying on a bed of arrows, Karna listening with tear-filled eyes, Bhishma's one arm resting around Karna's shoulders, no guards nearby, dusk light and a few distant torches _(Source: Karna falls at Bhishma's feet with tears (6.117.4); Bhishma sends the guards away and embraces him with one arm like a father (6.117.7). Kneeling pose, time of day and torchlight are artistic visualization.)_ | slow push-in | కానీ భీష్మ పర్వం ప్రకారం, / అంపశయ్యపై భీష్ముడు అన్నాడు: / 'నువ్వు **కుంతి కొడుకువి**. / నీపై **ద్వేషం లేదు**. / కుటుంబం చీలకూడదనే కఠినంగా / మాట్లాడాను.' | C8 |
| 14 | secret-6 | ఆరు — శల్యుడి రహస్య ఒప్పందం. ఉద్యోగ పర్వం ప్రకారం, సారథిగా కర్ణుడి ధైర్యాన్ని దెబ్బతీస్తానని శల్యుడు ముందే ధర్మరాజుకు మాటిచ్చాడు. | 8.2 | king Shalya, a middle-aged king with a grey-streaked beard and Madra crown, secretly clasping hands with Yudhishthira inside a dim tent, lamp light, whispered pact _(Pact: Udyoga 5.8. Tent/lamp setting artistic.)_ | drift-right | ఆరు — శల్యుడి **రహస్య ఒప్పందం**. / ఉద్యోగ పర్వం ప్రకారం, / సారథిగా కర్ణుడి **ధైర్యాన్ని** / దెబ్బతీస్తానని శల్యుడు ముందే / ధర్మరాజుకు మాటిచ్చాడు. | C9 |
| 15 | secret-7-8 | ఏడు, ఎనిమిది — కృష్ణుడి వ్యూహం, అర్జునుడి దివ్యాస్త్రాలు. | 5.0 | CARD: **7·8** వ్యూహం · అస్త్రాలు — కృష్ణుడు · అర్జునుడు (మూలం: మహాభారతం (BORI) 12.5.12–14) | static | ఏడు, ఎనిమిది — / **కృష్ణుడి వ్యూహం**, / అర్జునుడి **దివ్యాస్త్రాలు**. | C1 |
| 16 | payoff | కర్ణ పర్వం ప్రకారం, చివరి పోరాటంలో బ్రాహ్మణుడి శాపంతో రథచక్రం భూమిలో కూరుకుపోయింది; గురువు శాపం వల్ల అవసరమైన సమయంలో బ్రహ్మాస్త్రం అతనికి గుర్తుకు రాలేదు. | 9.7 | [Karna, after Indra], down from his chariot straining with both arms to lift the chariot wheel sunk deep in the earth, tears of anger in his eyes, bow set aside, Arjuna's chariot blurred in the distance, golden sunset, dust _(Wheel seized, Karna's tears of anger: 8.66.59–60. Composition artistic.)_ | low angle, slow push-in | కర్ణ పర్వం ప్రకారం, / చివరి పోరాటంలో బ్రాహ్మణుడి / శాపంతో రథచక్రం భూమిలో / **కూరుకుపోయింది**; / గురువు శాపం వల్ల అవసరమైన / సమయంలో బ్రహ్మాస్త్రం అతనికి / **గుర్తుకు రాలేదు**. | C10 |
| 17 | engagement | అలా నీ అన్నకు శాపం తగిలింది; అతడు ఎందరో చేతిలో మోసపోయాడు — అని నారదుడు వివరించాడు. ఈ ఎనిమిదింటిలో కర్ణుడిని ఎక్కువగా దెబ్బతీసింది ఏది? | 8.3 | fallen bow and a broken chariot wheel on the empty battlefield at dusk, sun setting directly behind, a single saffron cloth fluttering _(Symbolic closing image.)_ | slow pull-out, fade to end card | అలా **నీ అన్నకు** శాపం తగిలింది; / అతడు ఎందరో చేతిలో **మోసపోయాడు** — / అని నారదుడు వివరించాడు. / ఈ ఎనిమిదింటిలో కర్ణుడిని / ఎక్కువగా దెబ్బతీసింది **ఏది?** | C1 |

**Total: 118.2 s** (17 scenes). All generated visuals use the style suffix *“realistic cinematic 3D render, epic Indian mythology film still, dramatic warm sunlight rim light, volumetric haze, 9:16 vertical”*. Cards use the HKstories fact-card template.

**Narration ↔ visual check (rev 3), scene by scene:**
1 hook: symbolic (Karna after Indra, an arrow) ✓ · 2 Yudhishthira questions Narada at the Ganga (12.1) ✓ · 3 card “8” ✓ · 4 the homa cow accident, the Brahmin (12.2.20–21) ✓ · 5 the curse's content: the sinking wheel (symbolic, no people) ✓ · 6 learning from Parashurama on Mahendra ✓ · 7 Alarka worm, Karna motionless, the guru asleep ✓ · 8 **fixed**: Karna fallen and trembling, the angry guru (12.3.29) ✓ · 9 **fixed**: Shot A dream → Shot B the request; the two Brahmin figures are visually distinct ✓ · 10 cutting while smiling, flower rain ✓ · 11 Kunti at the Ganga ✓ · 12 card “½” ✓ · 13 **fixed**: kneeling and listening, one-arm gesture sourced ✓ · 14 Shalya promises Yudhishthira ✓ · 15 card “7·8” ✓ · 16 wheel sunk in the earth; Karna's tears of anger (8.66.60); rev 3.1 wording names each curse with its own effect ✓ · 17 symbolic closing (fallen bow, broken wheel) ✓.
Karna's look: kavacha and ear-rings in scenes 4–10 (before Indra); bronze armour without ear-rings in scenes 1, 11, 13 and 16. **Build note:** scene 9's two shots need the build step to cut one scene into two images at the comma. This is a small addition to the Mode B compile step (not Phase 1), made only after you approve images.

## 8. Source register
**C1** (scriptural-account, verified) — After the war, Narada tells the grieving Yudhishthira that Karna was slain because of: a Brahmin's curse, Rama's (Parashurama's) curse, the boon given to Kunti, Indra's illusion, Bhishma's slight (counting him as half a ratha), Shalya's destruction of his energy (tejovadha), Vasudeva's policy, and the divine weapons Arjuna obtained; 'thus was your brother cursed and deceived by many'.
  - GRETIL, Göttingen: Shanti Parva 12.5.11–15 (closing line 12.5.15a) — “brāhmaṇasyābhiśāpena rāmasya ca mahātmanaḥ / kuntyāś ca varadānena māyayā ca śatakratoḥ … evaṃ śaptas tava bhrātā bahubhiś cāpi vañcitaḥ” — https://gretil.sub.uni-goettingen.de/gretil/1_sanskr/2_epic/mbh/mbh_12_u.htm
  - Project Gutenberg: Santi Parva, Section V — “In consequence of a Brahmana's curse, as also of the curse of the illustrious Rama, of the boon granted to Kunti and the illusion practised on him by Indra, of his depreciation by Bhishma … Even thus had thy brother been cursed and beguiled by many.” — https://www.gutenberg.org/ebooks/15476
  - _Note:_ Narrated as Narada's account. Closing line (scene 17, rev 3.1: 'అలా నీ అన్నకు శాపం తగిలింది; అతడు ఎందరో చేతిలో మోసపోయాడు — అని నారదుడు వివరించాడు', no quotation marks) renders CE 12.5.15a 'evaṃ śaptas tava bhrātā bahubhiś cāpi vañcitaḥ' = 'thus your brother was cursed, and deceived by many as well' (bahubhiḥ 'by many' goes with vañcitaḥ 'deceived', not with 'cursed'). 12.5.15c continues: 'that tiger among men is not to be mourned, for he died in battle'. '8 కారణాలు' is our count of the list in 12.5.11–14.

**C2** (scriptural-account, verified) — Near Parashurama's hermitage Karna inadvertently killed a Brahmin's homa cow (Karna Parva: the calf of the homa cow) and was cursed that the earth would swallow his chariot wheel while he fought.
  - GRETIL, Göttingen: Shanti Parva 12.2.20 (homadhenu) — “jaghānājñānataḥ pārtha homadhenuṃ yadṛcchayā” — https://gretil.sub.uni-goettingen.de/gretil/1_sanskr/2_epic/mbh/mbh_12_u.htm
  - GRETIL, Göttingen: Karna Parva 8.29.31, 8.29.33 (Karna's own account: calf of the homa cow) — “śvabhre te patatāṃ cakram iti me brāhmaṇo 'vadat … homadhenvā vatsam asya pramatta iṣuṇāhanam” — https://gretil.sub.uni-goettingen.de/gretil/1_sanskr/2_epic/mbh/mbh_08_u.htm
  - Project Gutenberg: Santi Parva, Section II — “he inadvertently slew, without witting it, the Homa cow … the earth shall swallow the wheel of thy car!” — https://www.gutenberg.org/ebooks/15476
  - _Note:_ Variant inside the epic itself: cow (Shanti) vs calf of the cow (Karna Parva). Narration says 'హోమధేనువు' attributed to Shanti Parva.

**C3** (scriptural-account, verified) — Karna went to Parashurama saying 'I am a Brahmin of the Bhrigu (Bhargava) lineage' and learnt the Brahma weapon; a worm named Alarka bored his thigh while the guru slept on his lap; Karna did not move; on learning the truth Rama cursed that the Brahma weapon would not stay with him at the decisive time (when facing an equal / at the hour of death).
  - GRETIL, Göttingen: Shanti Parva 12.2.15; 12.3.28 — “brāhmaṇo bhārgavo 'smīti gauraveṇābhyagacchata … ato bhārgava ity uktaṃ mayā gotraṃ tavāntike” — https://gretil.sub.uni-goettingen.de/gretil/1_sanskr/2_epic/mbh/mbh_12_u.htm
  - GRETIL, Göttingen: Shanti Parva 12.3.29–31 (exact curse) — “yasmān mithyopacarito astralobhād iha tvayā / tasmād etad dhi te mūḍha brahmāstraṃ pratibhāsyati / anyatra vadhakālāt te sadṛśena sameyuṣaḥ” — https://gretil.sub.uni-goettingen.de/gretil/1_sanskr/2_epic/mbh/mbh_12_u.htm
  - GRETIL, Göttingen: Shanti Parva 12.3.13 (alarka), 12.3 curse — “romabhiḥ saṃniruddhāṅgam alarkaṃ nāma nāmataḥ” — https://gretil.sub.uni-goettingen.de/gretil/1_sanskr/2_epic/mbh/mbh_12_u.htm
  - GRETIL, Göttingen: Karna Parva 8.29.4–7 (Karna tells Shalya) — “avātsaṃ vai brāhmaṇacchadmanāhaṃ … sūto 'ham asmīti sa māṃ śaśāpa” — https://gretil.sub.uni-goettingen.de/gretil/1_sanskr/2_epic/mbh/mbh_08_u.htm
  - Project Gutenberg: Santi Parva, Sections II–III — “this Brahma weapon shall not, up to the time of thy death, dwell in thee when thou shalt be engaged with a warrior equal to thyself!” — https://www.gutenberg.org/ebooks/15476
  - _Note:_ Scene 8 quote translates 12.3.30–31: the brahmastra will come to you, except at the time of your death when you meet your equal. Fallen, trembling, joined hands; Rama angry yet half-smiling: 12.3.29.

**C4** (scriptural-account, verified) — Surya, in a dream, warned Karna that Indra would come disguised as a Brahmin to beg for his ear-rings and armour; Karna told Surya he would still give them; he cut them from his body — smiling — and gave them to Indra in exchange for an unfailing Shakti that kills one foe; Indra granted that no scar or disfigurement would remain.
  - GRETIL, Göttingen: Vana Parva 3.284.7–9 (dream setting and Surya's form) — “mahārhe śayane vīraṃ … śayānam … svapnānte niśi … brāhmaṇo vedavid bhūtvā sūryo yogād dhi rūpavān” — https://gretil.sub.uni-goettingen.de/gretil/1_sanskr/2_epic/mbh/mbh_03_u.htm
  - GRETIL, Göttingen: Vana Parva 3.294.1–5 (Indra arrives disguised, asks for armour and ear-rings) — “devarājam anuprāptaṃ brāhmaṇacchadmanā vṛṣaḥ … yad etat sahajaṃ varma kuṇḍale ca tavānagha / etad utkṛtya me dehi” — https://gretil.sub.uni-goettingen.de/gretil/1_sanskr/2_epic/mbh/mbh_03_u.htm
  - GRETIL, Göttingen: Vana Parva 3.284.6–15 (Surya's dream warning, constituted text), 3.286.17 — “svapnānte niśi rājendra darśayām āsa raśmivān … brāhmaṇacchadmanā karṇa kuṇḍalāpajihīrṣayā … tasmai prayācamānāya na deye kuṇḍale tvayā” — https://gretil.sub.uni-goettingen.de/gretil/1_sanskr/2_epic/mbh/mbh_03_u.htm
  - GRETIL, Göttingen: Vana Parva 3.294.30–38 (cutting, no scar, smiling) — “na te bībhatsatā karṇa bhaviṣyati kathaṃ cana / vraṇaś cāpi na gātreṣu … dṛṣṭvā karṇaṃ śastrasaṃkṛttagātraṃ; muhuś cāpi smayamānaṃ nṛvīram” — https://gretil.sub.uni-goettingen.de/gretil/1_sanskr/2_epic/mbh/mbh_03_u.htm
  - Project Gutenberg: Vana Parva, Sections CCC–CCCX — “Karna related his dream unto the Sun … I shall bestow on thee my mail and ear-rings, cutting them off my person … thy person shall not be unsightly, or shall any scar remain on it.” — https://www.gutenberg.org/ebooks/15474
  - GRETIL, Göttingen: Adi Parva 1.104.17 ff., 1.104.19 — “karṇas tu kuṇḍale chittvā prāyacchat sa kṛtāñjaliḥ” — https://gretil.sub.uni-goettingen.de/gretil/1_sanskr/2_epic/mbh/mbh_01_u.htm
  - _Note:_ Surya's dream warning is in the Critical Edition's constituted Vana Parva text (3.284), not only in Ganguli/vulgate — verified. In the CE Adi Parva (1.104.17) the dream lines are only in an appendix passage; the Vana Parva is the primary account. Scene 10 (rev 3.1) 'కవచాన్ని శరీరం నుంచి కోసి, కుండలాలను తీసి, నవ్వుతూ దానం చేశాడు' follows 3.294.35–38: he cut the armour from his body (chittvā kavacaṃ … aṅgāt), likewise cut out the ear-rings (tathotkṛtya … kuṇḍale) and gave them (pradadau), smiling again and again (muhuś … smayamānam). 'తీసి' (removed) is a gentler verb than the text's 'cut out', but it does not change the fact.

**C5** (scriptural-account, verified) — Karna's earlier name was Vasusena; by that deed (cutting off the armour) he became 'Vaikartana'.
  - GRETIL, Göttingen: Adi Parva 1.104.21 — “purā nāma tu tasyāsīd vasuṣeṇa iti śrutam / tato vaikartanaḥ karṇaḥ karmaṇā tena so 'bhavat” — https://gretil.sub.uni-goettingen.de/gretil/1_sanskr/2_epic/mbh/mbh_01_u.htm
  - GRETIL, Göttingen: Vana Parva 3.294.38 — “tathotkṛtya pradadau kuṇḍale te; vaikartanaḥ karmaṇā tena karṇaḥ” — https://gretil.sub.uni-goettingen.de/gretil/1_sanskr/2_epic/mbh/mbh_03_u.htm
  - Project Gutenberg: Adi Parva, Section CXI — “The son of Surya was before this known by the name of Vasusena. But since he cut off his natural armour, he came to be called Karna (the cutter or peeler of his own cover).” — https://www.gutenberg.org/ebooks/15474
  - _Note:_ Both CE passages (1.104.21, 3.294.38) say he became 'Vaikartana' by that deed (karmaṇā tena = the cutting). Elsewhere the epic also uses 'Vaikartana' as 'son of Vikartana (the Sun)'. Narrate the textual explanation with attribution; do not claim it is the only etymology. Ganguli's English links the name 'Karna' itself to the cutting; use the CE reading.

**C6** (scriptural-account, verified) — Karna promised Kunti he would not slay Yudhishthira, Bhima, Nakula or Sahadeva, only fight Arjuna, so that she would always have five sons — with Arjuna or with Karna.
  - GRETIL, Göttingen: Udyoga Parva 5.144.20–22 — “yudhiṣṭhiraṃ ca bhīmaṃ ca yamau caivārjunād ṛte … na te jātu naśiṣyanti putrāḥ pañca yaśasvini / nirarjunāḥ sakarṇā vā sārjunā vā hate mayi” — https://gretil.sub.uni-goettingen.de/gretil/1_sanskr/2_epic/mbh/mbh_05_u.htm
  - Project Gutenberg: Udyoga Parva, Section CXLVI — “O famous lady, the number of thy sons will never be less than five.” — https://www.gutenberg.org/ebooks/15475

**C7** (scriptural-account, verified) — Bhishma depreciated Karna by counting him as only half a ratha (ardharatha) in the count of warriors.
  - GRETIL, Göttingen: Shanti Parva 12.5.12 — “bhīṣmāvamānāt saṃkhyāyāṃ rathānām ardhakīrtanāt” — https://gretil.sub.uni-goettingen.de/gretil/1_sanskr/2_epic/mbh/mbh_12_u.htm
  - Project Gutenberg: Santi Parva, Section V — “of his depreciation by Bhishma as only half a car-warrior, at the tale of Rathas and Atirathas” — https://www.gutenberg.org/ebooks/15476
  - _Note:_ The full Rathatiratha count is in Udyoga Parva (Rathatiratha-sankhyana); Shanti 12.5.12 is the direct statement used here.

**C8** (scriptural-account, verified) — On the bed of arrows Bhishma, sending the guards away, embraced Karna like a father: 'You are Kaunteya, not Radheya'; 'I have no hatred for you; I spoke harshly to curb your ardour (tejovadha)'; 'fearing a split in the family (kulabheda) I always spoke harshly'.
  - GRETIL, Göttingen: Bhishma Parva 6.117.7–13 — “piteva putraṃ gāṅgeyaḥ pariṣvajyaikabāhunā … kaunteyas tvaṃ na rādheyo vidito nāradān mama / kṛṣṇadvaipāyanāc caiva keśavāc ca na saṃśayaḥ / na ca dveṣo 'sti me tāta … tejovadhanimittaṃ tu paruṣāṇy aham uktavān … kulabhedaṃ ca matvāhaṃ sadā paruṣam uktavān” — https://gretil.sub.uni-goettingen.de/gretil/1_sanskr/2_epic/mbh/mbh_06_u.htm
  - Project Gutenberg: Bhishma Parva, final section — “Thou art Kunti's son, not Radha's! … I heard all this about thee from Narada as also from Krishna-Dwaipayana! … For fear of intestine dissensions I always spoke harsh words about thee.” — https://www.gutenberg.org/ebooks/15475
  - _Note:_ Source of Bhishma's knowledge differs by version: CE 6.117.9 names Narada, Krishna-Dvaipayana (Vyasa) AND Keshava (Krishna); Ganguli/vulgate names Narada and Krishna-Dwaipayana only. The script does not narrate the informants, so it is unaffected. Visual: Karna fell at Bhishma's feet with tears (6.117.4); Bhishma sent the guards away and embraced him with one arm, like a father his son (6.117.7: piteva putraṃ gāṅgeyaḥ pariṣvajyaikabāhunā). Scene 13 quote is condensed from 6.117.9a, 6.117.10a and 6.117.13c.

**C9** (scriptural-account, verified) — Before the war Yudhishthira asked Shalya, as Karna's future charioteer, to destroy Karna's energy (tejovadha) by praising Arjuna; Shalya agreed.
  - GRETIL, Göttingen: Udyoga Parva 5.8.27–28, 5.18.23 — “tejovadhaś ca te kāryaḥ sauter asmajjayāvahaḥ” — https://gretil.sub.uni-goettingen.de/gretil/1_sanskr/2_epic/mbh/mbh_05_u.htm
  - Project Gutenberg: Udyoga Parva, Section XVIII — “Thou must damp the spirits of Karna then by recounting the praises of Arjuna.' Salya said, 'Let it be so.'” — https://www.gutenberg.org/ebooks/15475

**C10** (scriptural-account, verified) — In the final duel the earth seized Karna's wheel; his chariot reeled 'from the Brahmin's curse' and 'the weapon obtained from Rama did not shine forth' in him.
  - GRETIL, Göttingen: Karna Parva 8.66.42, 8.66.59–64 — “ghūrṇe rathe brāhmaṇasyābhiśāpād; rāmād upātte 'pratibhāti cāstre … tato 'grasan mahī cakraṃ rādheyasya” — https://gretil.sub.uni-goettingen.de/gretil/1_sanskr/2_epic/mbh/mbh_08_u.htm
  - Project Gutenberg: Karna Parva, Section XC — “When his car began to reel from the curse of the Brahmana, and when the high weapon he had obtained from Rama no longer shone in him” — https://www.gutenberg.org/ebooks/15476
  - _Note:_ CE 8.66.42: the wheel sank into the ground; the chariot reeled 'from the Brahmin's curse' (brāhmaṇasyābhiśāpāt); the weapon received from Rama 'did not shine forth' (apratibhāti) — i.e. Parashurama's curse (12.3.30–31). 8.66.59–60: the earth seized the wheel; Karna shed tears of anger. Do not say 'forgot all weapons' (he still invokes a brahmastra, 8.66.48; 8.67.8) or 'same instant'. Scene 16 (rev 3.1) says the brahmastra did not come to his mind 'అవసరమైన సమయంలో' (at the needed moment). This matches 8.66.42 and the curse wording 12.3.30–31 (the weapon from Rama is the brahmastra of 12.3.29–31). It does not say he forgot every weapon.

**C11** (scriptural-account, verified) — When Duryodhana crowned Karna king of Anga, Adhiratha (his foster father) arrived; Karna, his head still wet from the coronation water, bowed his head to him.
  - GRETIL, Göttingen: Adi Parva 1.127.2–4 — “karṇo 'bhiṣekārdraśirāḥ śirasā samavandata” — https://gretil.sub.uni-goettingen.de/gretil/1_sanskr/2_epic/mbh/mbh_01_u.htm
  - Project Gutenberg: Adi Parva, Section CXXXIX — “Karna left his bow and impelled by filial regard bowed down his head still wet with the water of inauguration.” — https://www.gutenberg.org/ebooks/15474

**C12** (scriptural-account, verified) — Jarasandha challenged Karna; after weapons were exhausted they wrestled; Karna began to split the joint of Jarasandha's body; pleased, Jarasandha gave him the town of Malini; Karna ruled Champa with Duryodhana's consent.
  - GRETIL, Göttingen: Shanti Parva 12.5.1–7 — “bibheda saṃdhiṃ dehasya jarayā śleṣitasya ha … prītyā dadau sa karṇāya mālinīṃ nagarīm” — https://gretil.sub.uni-goettingen.de/gretil/1_sanskr/2_epic/mbh/mbh_12_u.htm
  - Project Gutenberg: Santi Parva, Section V — “From friendship he then gave unto Karna the town Malini.” — https://www.gutenberg.org/ebooks/15476

**C13** (scriptural-account, verified) — Karna refused Krishna's offer of the throne (and Draupadi in the sixth turn) because Adhiratha raised him and Radha's breasts filled with milk out of love for him; he would not deprive her of her pinda.
  - GRETIL, Göttingen: Udyoga Parva 5.138.15, 5.139.5–7 — “ṣaṣṭhe ca tvāṃ tathā kāle draupady upagamiṣyati … matsnehāc caiva rādhāyāḥ sadyaḥ kṣīram avātarat” — https://gretil.sub.uni-goettingen.de/gretil/1_sanskr/2_epic/mbh/mbh_05_u.htm
  - Project Gutenberg: Udyoga Parva, Sections CXL–CXLI — “from her affection for me, Radha's breasts were filled with milk that very day” — https://www.gutenberg.org/ebooks/15475

**C14** (scriptural-account, verified) — After learning Karna was his elder brother, Yudhishthira cursed all women that they would not be able to keep a secret.
  - GRETIL, Göttingen: Shanti Parva 12.6.10 — “śaśāpa ca mahātejāḥ sarvalokeṣu ca striyaḥ / na guhyaṃ dhārayiṣyantīti” — https://gretil.sub.uni-goettingen.de/gretil/1_sanskr/2_epic/mbh/mbh_12_u.htm
  - Project Gutenberg: Santi Parva, Section VI — “cursed all the women of the world, saying, 'Henceforth no woman shall succeed in keeping a secret.'” — https://www.gutenberg.org/ebooks/15476
  - _Note:_ Sensitive (gendered curse). Not used in the recommended script; if used, present as the text's account without endorsing it.

**C15** (regional-variation, disputed) — At Draupadi's svayamvara, Draupadi says 'I will not select a Suta' and Karna throws down the strung bow.
  - Project Gutenberg: Adi Parva, Section CXC (vulgate) — “But seeing Karna, Draupadi loudly said, 'I will not select a Suta for my lord.'” — https://www.gutenberg.org/ebooks/15474
  - GRETIL, Göttingen: Adi Parva 1.178.17 — star passage *1827 (relegated to the apparatus, NOT in the constituted text) — “jagāda nāhaṃ varayāmi sūtam (in *1827_10)” — https://gretil.sub.uni-goettingen.de/gretil/1_sanskr/2_epic/mbh/mbh_01_u.htm
  - _Note:_ Present in the vulgate/Ganguli, excluded from the Critical Edition text. If ever narrated: 'కొన్ని ప్రతుల్లో…'.

**C16** (scriptural-account, verified) — After the war, grieving at the Ganga, Yudhishthira tells Narada that Karna was Kunti's son and their elder brother, that his anger cooled on seeing Karna's feet, which resembled Kunti's, and asks: how did the earth swallow his wheel in battle, how was my brother cursed? Narada then narrates the curses.
  - GRETIL, Göttingen: Shanti Parva 12.1.8–9, 12.1.37–43, 12.2.1 — “kuntyā hi sadṛśau pādau karṇasyeti matir mama … kathaṃ nu tasya saṃgrāme pṛthivī cakram agrasat / kathaṃ ca śapto bhrātā me tat tvaṃ vaktum ihārhasi … kathayām āsa tat sarvaṃ yathā śaptaḥ sa sūtajaḥ” — https://gretil.sub.uni-goettingen.de/gretil/1_sanskr/2_epic/mbh/mbh_12_u.htm
  - Project Gutenberg: Santi Parva, Section I — “It seemed to me that Karna's feet resembled the feet of our mother Kunti … Why, indeed, did the earth swallow up the wheels of …” — https://www.gutenberg.org/ebooks/15476
  - _Note:_ Scene 2 quote translates 12.1.43: 'kathaṃ nu tasya saṃgrāme pṛthivī cakram agrasat / kathaṃ ca śapto bhrātā me' — How did the earth swallow his wheel in battle? And how was my brother cursed?

**Excluded (not narrated):**
- Karna's wife was named Vrushali — The epic does not name her; the name is from modern Marathi literature (Shivaji Sawant's Mrityunjaya, 1967; Ranjit Desai's Radheya). Sources: https://en.wikipedia.org/wiki/Wives_of_Karna
- In heaven Karna received gold instead of food; this is the origin of Pitru Paksha / Mahalaya — Traditional belief / later devotional story; not found in the Mahabharata texts checked. Only usable as 'సంప్రదాయ విశ్వాసం'. Sources: https://en.wikipedia.org/wiki/Pitri_Paksha
- Dying Karna broke his gold tooth and gave it to Krishna disguised as a Brahmin — Folk tale; no Mahabharata source found (only blogs). Unsupported — not narrated.
- The Earth goddess (Bhudevi) cursed Karna, so his wheel sank — Popular retelling; the Vyasa text (CE 8.66.42, 12.2) attributes the wheel to the Brahmin's curse. Not narrated.
- Karna completely forgot the Brahmastra and could not use any divine weapon — Over-simplified: in the CE duel he still invokes a brahmastra (8.66.48, 8.67.8). Use C10 wording instead.
- Karna's bow was the 'Vijaya' bow given by Parashurama; famous dialogues of NTR's 'Daana Veera Soora Karna' (1977) — Later/cinematic material not verified against the epic; the film is a 20th-century retelling. Not narrated.

## 9. Karna character design reference (for all future visuals)

**Identity (every scene):**
- **Base:** Karna, a tall broad-shouldered Indian warrior in his mid-thirties, warm bronze skin with a faint golden sheen, strong jaw, straight nose, large dark-brown calm eyes, thick eyebrows, thin black moustache, clean-shaven chin, long wavy black hair tied in a high top-knot with a gold band, small red tilak, saffron dhoti with deep maroon sash, gold armlets.
- **Before Indra (scenes 4–10):** golden scale-like natural armour fused to his chest and shoulders, glowing golden sun-disc ear-rings.
- **After Indra (scenes 1, 11, 13, 16):** polished bronze armour with a small sun emblem, no ear-rings.
- **Body and age:** tall, athletic archer's build (broad shoulders, strong forearms), mid-30s. The epic gives no age; this is a design choice. In scenes 4–8 he can look slightly younger (late 20s), same face. Scene 6: dressed as a young Brahmin student (sacred thread), because he claimed to be one.
- **Signature motif:** warm sunlight rim-light (Surya) on Karna in every shot, and a gold/saffron/maroon palette. Other characters are lit cooler.
- **Weapon:** a large dark-wood recurve bow with gold bands and a quiver of arrows. Don't name the bow: no verified name in the text.
- **Expression range:** calm dignity, controlled pain (Alarka scene), a faint serene smile while giving the armour (CE 3.294.37), tears without collapse (Bhishma, Kunti).
- **Never:** modern clothes or hair, a crown in the young scenes, blue skin, extra limbs, text or logos, gore (the armour-cutting scene is shown with divine light and no blood; the text says no scar remained).

**Supporting characters:** Parashurama — elderly ascetic, white matted hair piled high, long white beard, lean muscular body, bark-cloth and saffron garments, rudraksha beads, large battle axe. Kunti — queen Kunti, middle-aged, graceful, cream/white silk sari with thin gold border, simple jewellery, hair in a bun. Bhishma — Bhishma, very old warrior, long flowing white beard and hair, white garments, lying on a bed of arrows. Shalya — king Shalya of Madra, middle-aged, grey-streaked beard, ornate silver-gold crown, charioteer's whip. Narada — sage Narada, white beard, saffron robe, veena on shoulder. Indra-as-Brahmin — old Brahmin (Indra in disguise): plain white dhoti and upper cloth, wooden staff, kind but sly face, **no halo or glow** (only Surya glows, scene 9). Surya (dream, scene 9) — handsome Veda-learned Brahmin, golden light from his skin, soft solar halo, gold-white robes. Brahmin — elderly Brahmin, shaven head with tuft, white dhoti and upper cloth, sacred thread, angry expression. Yudhishthira — king Yudhishthira, calm bearded face, simple crown, white mourning cloth.

**Reference prompt and consistency checklist (rev 3.1):** see `character_reference.md` / `.json` in this folder. 7 reference images with SSD-1B (already cached), every prompt ≤ 75 CLIP tokens. **Finding:** the current identity text (85 tokens) and the scene prompts (83–250 tokens) exceed SSD-1B's 77-token limit, and the excess is silently dropped. Scene prompts will be compressed for your review after the reference is approved.

**How consistency will be achieved (after approval):**
1. Generate a **Karna reference sheet** first (front, three-quarter, profile; with and without kavacha). You pick one; its seed and prompt are frozen.
2. Every Karna prompt starts with the same identity text; seeds are fixed per scene; images are cached.
3. Compositions favour silhouette, costume and rim-light (back three-quarter, wide, profile), so small face differences show less.
4. **Honest limit:** SSD-1B with prompts alone cannot guarantee the same face in every scene. For near-identical faces we would need an identity adapter (IP-Adapter) or a small LoRA trained on the chosen reference. Either is an extra model download and would need your approval (it could run on free Kaggle).
5. Each image is reviewed for anatomy, costume continuity and relevance. Rejects are regenerated, as in the Octopus benchmark.

## 10. After approval — what the next step would cost (estimates from the Octopus benchmark)
- 14 images × ~2.8 min ≈ **40 min CPU**, plus the reference sheet (≈ 4–6 images, ≈ 15 min). Build + render ≈ 10 min.
- Your narration: 17 lines per the recording sheet (generated after approval).
- Code: no changes in rev 2. Rev 1 changed `studio/mode_b/checks.py` (a verified scriptural claim stays attributed after it has been attributed once) and added one test (16/16 pass).
