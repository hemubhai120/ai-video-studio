# Animation proof of concept — real 2D character animation (branch `claude/animation-poc`)

Scene: Octopus s14, "ఇంకా — ఎముకలే లేని దీని శరీరం, తనకంటే చాలా చిన్న సందుల్లోంచి కూడా దూరిపోగలదు."
Build: `python3 poc/octo2d_build.py` → `<data root>/poc/octo2d/render/octo2d-poc.mp4`.
The approved Octopus job is only read (its `s14.wav` is copied); nothing in it is changed.

## Engine selected: SVG character rig + GSAP, rendered by HyperFrames (already in the repo)
- The character is a rig, not a picture: mantle with squash/stretch, 8 procedural tentacles (each a tapered
  curve recomputed every frame), eyes that look and blink, brows/mouth expressions (surprise, strain, smile).
- Environment moves on its own: light rays, swaying seaweed, rising bubbles, a fish school (scatters),
  a crab that reacts. Camera pushes in on the gap.
- Actions follow the words: "ఎముకలే" → jelly wobble + skeleton crossed out; "చిన్న సందు" → camera + arrow
  to the gap; "సందుల్లోంచి … దూరిపోగలదు" → arms reach in, body flattens, squeezes through, pops out happy.
- Sound: narration (master timeline) + generated ocean music ducked under the voice + 6 synthesised effects
  at the cue times (bubbles, wobble, ding, squish, pop) → -14.2 LUFS; Telugu subtitles burned with
  complex shaping (conjuncts correct), keywords highlighted.

## Measured (this cloud container: 4 vCPU, 15 GB RAM, no GPU)
| | |
|---|---|
| Animation render, 7.7 s of 1080×1920 30 fps | 15 s (≈ 2 s per second of video) |
| Mix + subtitles + master (produce.py) | 15 s |
| Download needed | none (GSAP + HyperFrames already installed, fonts vendored) |
| RAM | < 1.5 GB (headless Chrome) |
| Determinism | every frame is a function of time → identical re-renders |

## Character consistency
One rig definition = the same character in every scene (colours, proportions, face). New actions are
new timelines on the same rig. A human character needs its own rig (head/torso/limb parts + IK arms +
visemes for talking) — same technique, more drawing work (see char3d for an IK example).

## Lip-sync for an on-screen speaking presenter (hook)
Mouth shapes can be driven by the narration's loudness envelope (no download), or by Rhubarb Lip Sync
(MIT licence, ~20 MB binary, language-independent "phonetic" mode) — not installed yet; ask first.

## Other engines checked (licences)
| Tool | Licence / cost | Fit here |
|---|---|---|
| Blender 4.0 (apt) | GPL; your renders are yours (commercial OK) | 3D documentary style; Cycles on CPU is slow (minutes per frame for realistic scenes); Eevee needs a GPU/OpenGL. Good on a GPU machine. |
| Synfig 1.5 (apt) | GPL, outputs free | 2D bones, CLI render works headless; authoring by script is laborious |
| OpenToonz | BSD | GUI tool, not scriptable for automation |
| Rive | runtime MIT, editor proprietary (free tier limits) | not automatable from here |
| Spine | paid | excluded (₹0) |
| Lottie (lottie-web MIT) | animations from LottieFiles: per-file licence (Lottie Simple License allows commercial use) | could add ready-made characters; needs downloads you approve |
| Text-to-motion models (MDM, MotionGPT, T2M-GPT) | code MIT, but trained on HumanML3D/AMASS data with **non-commercial** terms | not usable for a monetised channel |
| Wan 2.1 / 2.2 video models | Apache-2.0 (commercial OK) | realistic AI video like the Instagram reference, but needs a GPU (≈8 GB+ VRAM for 1.3B, 480p); CPU here is impractical. Free option: Kaggle GPU (30 h/week) run by you; character consistency across shots is weak. |

## Limits (honest)
- Style is clean flat cartoon, not the photoreal 3D of the bamboo-house reference; that look needs a GPU
  (Blender Cycles/Eevee or Wan on Kaggle).
- Cue times for this line were estimated from the line's pauses + letter positions; Whisper word timing
  for Telugu is currently unreliable in this container (it mis-recognises even known-good audio).
- Each new kind of action is hand-built animation code (reusable once made).
