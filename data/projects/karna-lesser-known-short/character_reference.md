# Karna — character reference prompt & consistency checklist (for review; NOT generated)

Status: prepared only. **No images generated, no models downloaded.** Generation waits for your explicit approval.

## A. Generation plan
- **Model:** SSD-1B (segmind, Apache-2.0, commercial use OK). It is **already in the local cache** (`data/models/hf`, 4.2 GB from the Octopus benchmark): no download, no paid tool, ₹0.
- **Settings:** 768×1344 (9:16), 20 steps, CFG 6.0, DPM++ Karras, bf16 on CPU. About **166 s per image** (measured in Z0).
- **Order:** R1 = 4 identity candidates (seeds 101–104) → **you pick one face** → R2–R4 reuse that seed → you approve the set → only then scene images.
- **Total:** 7 images ≈ **20 min CPU**. Each gets a `.meta.json` sidecar (model, licence, prompt, seed, timing).

## B. Important finding: prompt length
SSD-1B/SDXL reads at most **77 CLIP tokens** (75 usable) and **silently drops the rest**. I measured with the model's own tokenizer, offline:
- the rev 3.1 Karna identity text alone is **85 tokens**;
- the scene prompts are **83–250 tokens** once the default style suffix (32 tokens) is added.

So as written, most of each scene's action, and even part of Karna's face description, would never reach the model. The reference prompts below are compressed and checked to ≤ 75 tokens, and they are run **without** the automatic style suffix (`style=False`). After the reference is approved, the 15 scene prompts must be compressed the same way: identity block ≈ 40 tokens + action ≈ 25 + style ≈ 10. That is a storyboard edit for your review, not a code change.

## C. Prompt blocks (reused verbatim in every Karna scene)
| Block | Text | Tokens |
|---|---|---|
| Identity | Karna, broad-shouldered Indian warrior, 35, bronze skin, strong jaw, calm brown eyes, thin moustache, no beard, black hair in high top-knot, red tilak | 40 |
| Before Indra (scenes 4–10) | golden scale armour on chest, golden sun-disc ear-rings | 13 |
| After Indra (scenes 1, 11, 13, 16) | bronze armour with sun emblem, no ear-rings | 10 |
| Style | warm rim light, photorealistic cinematic 3D render | 10 |

What was dropped to fit, and why that is acceptable:
- **Gold top-knot band, maroon sash, armlets.** Small details; the checklist enforces them and the reviewer rejects misses.
- **"Faint golden sheen" on the skin.** Moved into the rim-light motif.

**Negative prompt** (43 tokens): `text, watermark, logo, blurry, lowres, deformed, extra fingers, extra limbs, cartoon, anime, painting, crown, beard, blue skin, modern clothing, multiple people, woman, child`

## D. Reference prompts
| ID | Purpose | Prompt | Tokens | Seed |
|---|---|---|---|---|
| R1 | identity candidates — you pick one face | Karna, broad-shouldered Indian warrior, 35, bronze skin, strong jaw, calm brown eyes, thin moustache, no beard, black hair in high top-knot, red tilak, golden scale armour on chest, golden sun-disc ear-rings, three-quarter portrait, dark background, warm rim light, photorealistic cinematic 3D render | 73 | 101, 102, 103, 104 |
| R2 | profile, chosen seed | Karna, broad-shouldered Indian warrior, 35, bronze skin, strong jaw, calm brown eyes, thin moustache, no beard, black hair in high top-knot, red tilak, golden scale armour on chest, golden sun-disc ear-rings, side profile portrait, dark background, warm rim light, photorealistic cinematic 3D render | 72 | chosen |
| R3 | full body with bow, chosen seed | Karna, broad-shouldered Indian warrior, 35, bronze skin, strong jaw, calm brown eyes, thin moustache, no beard, black hair in high top-knot, red tilak, golden scale armour on chest, golden sun-disc ear-rings, saffron dhoti, full body, holding bow, warm rim light, photorealistic cinematic 3D render | 75 | chosen |
| R4 | after-Indra costume, chosen seed | Karna, broad-shouldered Indian warrior, 35, bronze skin, strong jaw, calm brown eyes, thin moustache, no beard, black hair in high top-knot, red tilak, bronze armour with sun emblem, no ear-rings, three-quarter portrait, dark background, warm rim light, photorealistic cinematic 3D render | 70 | chosen |

## E. Character consistency checklist (applied to every reference and scene image)
Each item is pass/fail. Any **must** failure → regenerate (new seed) or drop the image.

**Identity (must)**
1. Same face as the approved R1: jaw, nose, eye shape, brow line. Compare side by side with R1.
2. Thin black moustache, **clean-shaven chin, no beard**.
3. Warm bronze skin; not pale, not blue, not grey.
4. Long black hair in a **high top-knot**; gold band if visible; never loose modern hair.
5. Small red tilak on the forehead when the face is visible.
6. Adult build, broad shoulders, archer's arms. Scenes 4–8 may look late 20s, same face.

**Costume by scene (must)**

7. **Scenes 4–10:** golden scale armour **fused to the body** (not a separate breastplate) **and** golden sun-disc ear-rings in **both** ears.
8. **Scenes 1, 11, 13, 16:** bronze armour with a small sun emblem and **no ear-rings**. Earlobes bare: Indra took them.
9. Scene 6 only: a Brahmin-student look (sacred thread, simple cloth), because he claimed to be a Brahmin; ear-rings still visible.
10. Saffron/maroon palette. **No crown** on Karna in any scene. Nothing modern: no zips, prints or modern jewellery.
11. Bow: large dark-wood recurve with gold bands. Don't name the bow, and don't show a specific divine bow.

**Story and source (must)**

12. The image shows what the narration says (section 7 table and its italic source note); nothing unrelated.
13. Other characters match the bible. Only **Surya** glows (scene 9A). **Indra's Brahmin has no glow.** Bhishma lies on arrows (13). The Brahmin and Parashurama look clearly different.
14. Scene 10: no gore, no blood; divine light and flower rain. Scene 13: kneeling and listening, one-arm gesture only.

**Image quality (must)**

15. Hands: 5 fingers, natural grip on the bow or wheel. No extra limbs, no merged bodies.
16. Ear-rings symmetric where both ears show; the armour pattern doesn't melt into the skin.
17. No text, letters, watermark or logo. Frame 9:16, subject inside the caption-safe area (top 75 %).

**Style (should)**

18. Warm sunlight rim light on Karna (the Surya motif); supporting characters lit cooler.
19. Photorealistic cinematic 3D look; not cartoon, anime or painting.
20. Consistent colour grade across scenes: gold, saffron, dusk tones.

**Process**

21. Record the seed, prompt and token count in the sidecar; reuse the R1 seed as the base seed for Karna scenes.
22. Log rejects with the reason, as in the Octopus benchmark.

## F. Honest limits
- Prompt and seed alone **cannot guarantee** an identical face across 15 different compositions. Expect a family resemblance, held together by costume, hair, tilak and lighting.
- For near-identical faces, an identity adapter (IP-Adapter for SDXL) or a small LoRA trained on R1–R4 would be needed. Either is an **extra model download** and needs your separate approval; neither is part of this plan.
