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
Integrated: **Rhubarb Lip Sync 1.13.0** (`scripts/lipsync.py`), see the next section.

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

## Rhubarb Lip Sync (mouth shapes) — integrated
- Licence: MIT (bundled LICENSE.md); dependencies Boost, BSD, CMU/Flite BSD-style. Commercial use allowed;
  the output (mouth timings) is yours. Not committed to the repo.
- Platforms: official builds for Windows, macOS and Linux. Not yet run on the Windows laptop.
- Install: extract the official release folder into `<data root>/tools/` (e.g.
  `tools/Rhubarb-Lip-Sync-1.13.0-Windows/rhubarb.exe`, from the GitHub releases page), or set
  `HKSTORIES_RHUBARB` to the executable. In this cloud container GitHub is blocked, so the official Linux
  build was taken from the npm package `rhubarb-lip-sync@0.0.1-alfa-3` (it contains the unmodified
  `Rhubarb-Lip-Sync-1.13.0-Linux` folder; binary sha256 `03e82c9c…7ef7dc2`). That checksum could not be
  compared with GitHub's release from here.
- Use: `python3 scripts/lipsync.py voice.wav --offset 0.3 -o mouth.json` → `[[t, shape]]`, shapes A–H/X;
  `-r phonetic` (language-independent; works on Telugu, approximate visemes). ~2 s for 17 s of audio.

## Chilli 2D presenter sample v2 (`presenter2d`, `poc/chilli_sample_build.py`)
**Narration-first** (`studio/production/narration_sync.py`): the narration already attached to the project is the
primary audio — accepted per-line takes in `audio/`, else `fullvoice/source.wav` with the per-line cut points in
`fullvoice/report.json`. No file argument, no new recording; it only asks when the narration is missing, unreadable
or silent. Read-only towards the project/job.
1. Speech phrases are detected from energy/pauses and the script's phrases (split at . , — ? !) are aligned to them
   (1:1 when counts match, else dynamic programming on letter share). Chilli s14+s15: 7 phrases = 7 segments.
2. Three existing pauses are lengthened (digital silence in the middle of the pause, +3.35 s in total) so the bite
   and the two drinks happen while nobody speaks; the presenter lip-syncs only while he talks. The voice samples are
   bit-identical to the recording (checked), at the original 24 kHz; produce.py only resamples to 48 kHz.
3. Every action, label, sound effect and subtitle is placed on a phrase or on a word inside it (letter position).
4. Rhubarb mouth shapes on the same file; `clean_mouth` closes the mouth in pauses (Rhubarb held it open in 43 %
   of the pauses in v1).
5. Subtitles = exact script text, one cue (or two chunks) per phrase, inside that phrase's speech.
6. Final master (`studio/production/loudness.py`): plain gain to -14 LUFS; only the loudest peaks are trimmed by a
   4x-oversampled limiter so the true peak stays <= -1 dBTP (measured after AAC). No EQ/compression/pitch change.

Template v2: body in a DOMMatrix transform (lean, breathing, weight shift), IK arms in body space with the elbow
chosen to hang outwards, props in world space following the hand; talking gestures/nods/brow accents from the speech
phrases; eye look targets + saccades + irregular blinks; bite = reach, lift, wide mouth, chomp (chilli tip gone,
crumbs), 4 chews with cheeks, swallow (Adam's apple); drink = grab, lift, raise, head back, progressive tilt, liquid
level falls with a level surface, 3 gulps, "ahh", glass put back empty; milk moustache + wipe; shock, burn, fanning,
head shake, nod, point at the close-up, hand on chin, thumbs up. Labels in a top band (no overlap with subtitles),
source credit top-right, close-up caption. No black fade at start/end; no frozen tail.

Result: 20.74 s, 1080×1920, 30 fps, H.264 High yuv420p, AAC 48 kHz stereo ~192k, -14.2 LUFS, true peak -1.1 dBTP,
narration peaks trimmed by up to 3.5 dB (the source recording peaks at -1.3 dBFS at -18 LUFS). Music ~16 dB under the
voice in pauses (ducked further under speech). Lip-sync 2 s, animation render ~35-40 s, produce ~25 s (4 vCPU).
Checks: phrase times vs speech in the final narration within 0.01 s; 0 s of speech during bite/drinks; mouth closed
in 100 % of pauses; darkest frame average luma 167/255.

### v3 (current default) — the recording's own timing, purposeful motion only
- No inserted silence (`GAPS = {}`): the narration is the supplied recording, sample-identical, same timing; only
  resampled to 48 kHz and normalised in the final master (-14 LUFS, <= -1 dBTP; noise floor -69 dBFS, so no noise
  reduction). The bite and the drinks use the mouth while the narration continues as voice-over (0.8-1.1 s each).
- Arms stay at rest; they move only for: pick up the chilli (and look at it), bite, grab water, drink, grab milk,
  drink, wipe the milk moustache, final thumbs up. No talking gestures, no pointing/fanning/waving. Body: breathing only.
- Close-up: water passes the capsaicin, which stays; milk proteins swim in, latch on and carry it away; receptors turn
  green; in-bubble tags (నీరు / పాల ప్రోటీన్లు / క్యాప్సైసిన్ / మంట తగ్గింది ✓).
- Sound effects only on actions: crunch on the chomp, gulps on each gulp frame, one whoosh peaking on the burn.
  Effects inside speech are played at 45 % (gulps 8-12 dB under the voice). Music ducked under the voice.
- Review script results: phrases = speech (0.00 s), mouth open in pauses 1 %, no identical-frame runs, no frame jumps.
  17.45 s, 1080x1920 30 fps, -14.2 LUFS, -1.1 dBTP.

## Sample v4 (after the V3 review)

Same character, rig, Rhubarb lip-sync and audio pipeline. The narration is still the supplied
Telugu recording, sample-identical, with no inserted silence; it now starts at **4.2 s** after a
wordless cold open. Clip: 22.0 s, 1080×1920, 30 fps, AAC 48 kHz, −14.2 LUFS, −1.3 dBTP.

- **Cold open (0–4.2 s):** he picks the chilli off the plate, holds it up beside his face towards
  the camera (camera push-in, grin), bites (crunch on the bite), chews, swallows and reacts
  (fire whoosh, red face, tears, steam), then pants.
- **Water / milk:** visible grab → lift → drink (glass tilts, level drops, gulps on each swallow)
  → lower → put down. The camera pushes in for each drink.
- **Heat:** panting, a brow wipe with the left hand on "మంటను", head shake on "తగ్గించవు".
- **Science bubble:** zooms in for the explanation (the magnifier handle hides while zoomed so it
  never crosses the face). Water: blue drops pass over the capsaicin without moving it. Milk:
  proteins drift in, latch on (rings), then a dashed arrow carries the capsaicin away and the
  receptors turn green. The bubble closes before the ending.
- **Ending:** relaxes, glances at the empty glass, looks back at the camera, nods, and gives a
  thumbs-up (closed fist with a thumb, not a raised finger).
- **Effects:** only crunch (bite), whoosh (burn) and gulps (drinks); music 0.18, ducked under speech.
- `presenter2d` new state/actions: `toward`, `brow`, `pant`, `zoomBubble`, `grin`, camera focus `fx/fy`.

Validation (measured): narration identical to the source; phrase timing 0.000 s from speech;
mouth open in pauses 1 %, closed while loud 0 %; crunch/whoosh in silence; gulps 8–12 dB under
the voice; no frozen frames or jumps. Limits: the two drinks overlap ~1 s of narration as
voice-over; word times inside a phrase are letter-interpolated (±0.2 s); Telugu visemes are approximate.

## Sample v5 (after the v4 review)

Same character, clothing, kitchen and style; narration still the supplied recording only (sample-identical,
no inserted silence, starts at 4.2 s). 22.0 s, 1080×1920, 30 fps, −14.2 LUFS, −1.7 dBTP.

- **Opening:** camera close-ups on the plate (pick), the large red chilli held up beside his face (towards
  the camera), and the face for the bite; the bitten chilli (bite mark) is shown while he chews, goes back
  to the plate bitten, then a visible swallow (throat moves) and the burn.
- **Gestures removed:** no finger for "the tip" (icon + label only), no milk-moustache wipe, no hop on the
  thumbs-up, no separate "show the milk" move. Remaining arm actions: pick, hold up, bite, grab, drink,
  forehead wipe (on "మంటను"), thumbs-up.
- **Drinks:** water = clear blue with rising bubbles, quick gulps, flames stay; milk = opaque white, slower
  with eyes closed, flames shrink while drinking, milk moustache stays.
- **Close-up placement:** the scene pans right while the tongue close-up is shown (upper left), so both are
  visible; it never touches the face (closest 84 px) or a label in any frame.
- **Effects:** crunch (bite), swallow, whoosh (burn), gulps. Glass set-down clinks and two late gulps were
  removed because they were masked by the voice in the final mix.
- **Checks** (`poc/checks/`): every frame is stepped in Chromium (glass rim 7–18 px from the mouth while
  drinking, levels only fall, arms move only inside planned actions); no overlapping tweens on the same
  property (a v5 draft had one that made a one-frame camera jump at 1.93 s); audio/sync report as before.

## Sample v6 (after the v5 review)

Same character, clothing, kitchen, palette and style; narration still only the supplied recording
(sample-identical, no inserted silence, no denoise needed: floor ≈ −71 dBFS). 24.15 s incl. a 2.5 s end card.

- **Pickup:** the hand slows as it reaches the plate, opens (fingers towards the chilli), closes on it
  (knuckle lines while holding), lifts it straight up, then brings it to the chest.
- **Bite:** lips and teeth are drawn in front of the chilli while it is in the mouth (tip hidden inside),
  the jaw closes on the chomp, the chilli is pulled away showing a pale jagged bite mark with seeds,
  held towards the camera while he chews, put back on the plate (bitten), then the swallow.
- **Drinks:** the hand travels on an arc; the level drops in sips that end on each swallow; a bulge runs
  down the throat on every swallow; tilt grows gradually; water/milk stay visually distinct.
- **Magnifier:** contents 1.32× larger, tags 34–40 px (was 28–30), bubble 6 % larger; still never
  touches the face (closest 72 px) or a label.
- **End card:** HKstories, chilli + milk icons, "కారం మంటకు — పాలు!", Subscribe pill (gentle pulse).
- **Effects:** crunch, swallow, whoosh, gulps (first water gulp, first milk gulp — later gulps were
  masked by the voice in the final mix and are silent; all gulps are still visible).
- `poc/checks/timing_report.py` writes one timeline (narration, subtitles, actions with timing source,
  effects, music) plus the audio facts (source hash, sample identity, loudness, measured ducking).

## Full video (after v6 approval)

`python3 poc/chilli_full_build.py [--plan-only]` builds all 16 lines (narration 94.03 s, clip 102.4 s) into
`<data root>/poc/chilli-full/` with the approved v6 rig. Cold open (bite) before the first word (T0 4.75 s); the user's
recording is the only voice, sample-identical, no inserted pauses. s14+s15 reuse the approved sample plan
(`chilli_sample_build.plan(opening=False, ending=False)`). New close-up panels in `presenter2d` (`panel` action):
thermometer + heat sensors (37→43 °C, alarm bell), capsaicin molecule, Nobel 2021 medal, world map with the route
America→Goa (Natural Earth, from the job's `maps/`), pepper→chilli, India map with Andhra Pradesh and a Guntur pin,
curd-rice question; X-ray brain on the head (fooled / burning); open-palm "stop"; timed source credits.
Effects: crunch, swallow, fire whoosh (cold open + reheat), alarm beeps (in the pause after "అలారం"), audible gulps.
Checks: `CHILLI_OUT=data/poc/chilli-full python3 poc/checks/audio_sync_report.py` / `timing_report.py`, plus
`frames.cjs` + `frame_report.py` and `tween_overlaps.cjs` with `data/poc/chilli-full/vars.json`.
