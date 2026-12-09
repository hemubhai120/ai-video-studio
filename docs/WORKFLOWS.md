# Production workflows

Every workflow is `new_project.py` → add media → edit `project.json` →
`produce.py`. The genre presets differ in pacing, transitions, cards and
subtitle styling.

## Telugu AI story video (`--type telugu-story`)
1. Write the story in scenes (one paragraph per scene). Generate one image per
   scene with any image tool you have rights to use (1920×1080 or larger; 3:2
   images leave room for Ken Burns moves).
2. Record or generate Telugu narration **per scene** (`audio/scene_01.wav` …).
   Each scene then automatically lasts as long as its narration — this is the
   simplest way to keep audio and pictures in sync.
3. Put character names in `subtitles.prompt` so Whisper spells them correctly,
   or set `mode: "captions"` with the exact text per scene.
4. `produce.py`, then review `<slug>.te.srt`; fix mistakes and re-run with
   `mode: "srt"` if needed.

## Mahabharata animated episode (`--type mahabharata-episode`)
- 5–15 scenes; `fadeblack` between chapters, `dissolve`/`fadewhite` for visions.
- Intro `title-card` with kicker `మహాభారతం · ఎపిసోడ్ N`, serif title.
- Use `chapter` on scenes for YouTube chapters (each chapter ≥ 10 s, first at 0:00
  — the report adds "0:00 Intro" automatically).
- For "animation" from stills: `zoom: 1.2`, alternate `motion`, and add short video
  clips as scenes (`"video": "videos/arrows.mp4"`) where available.
- Music `volume` 0.2 with ducking; war drums / conch as `sfx`.

## Hindu devotional video (`--type devotional`)
- Opens with the `shloka-card` (lines separated by `|`, Telugu/Sanskrit both work).
- Long `dissolve` transitions (1.5 s), gentle zoom (1.08).
- A bhajan or narration as the top-level `narration` (`extend-video` keeps the
  pictures running until the song ends). Temple bells as `sfx`.
- Render the shloka card alone for WhatsApp/Shorts:
  `node scripts/hf_render.mjs shloka-card --format shorts --duration 15 --vars my_shloka.json -o out.mp4`

## Cinematic storytelling (`--type cinematic-story`)
- Mix stills and video clips; slow pans, 1.2 s fades, a single narration track
  delayed 1 s, score at 0.22 with ducking. Subtitles as separate `.srt`
  (`burn: false`) for YouTube CC.

## YouTube Shorts (`--type youtube-short` or `--format shorts`)
- 1080×1920, under 60 s, 2–4 s per scene, `slideup` transitions, big burned
  captions (`style: shorts` sits above the Shorts UI).
- Converting an existing 16:9 video: `render_final.py in.mp4 --format shorts --fit blur -o short.mp4`.

## YouTube video (16:9)
- Default format. Upload `<slug>.<lang>.srt` as closed captions; copy title,
  description (with chapters) and tags from `<slug>_report.md`; upload
  `<slug>_thumbnail.jpg`. Add the `end-screen` outro (≥ 5 s) for YouTube end screens.

## Voice-over integration and A/V sync
- Per-scene narration (auto-fit) or one track with `narration_fit`.
- Recorded a voice separately from a camera take? `sync_av.py replace` finds the
  offset by cross-correlation and swaps in the clean audio.
- Need a scene to exactly match a line? `sync_av.py fit --to audio`.

## Music and sound effects
- `add_music.py`: loops the track, fades in/out, ducks under speech
  (`sidechaincompress`), places SFX at exact times; output limited to avoid clipping.
- Use only music you have rights to (your own, royalty-free with licence, CC).

## Thumbnails
- `make_thumbnail.py` from any image or a video frame; Telugu + English mixed
  titles render correctly. Keep titles ≤ 5 words; bright `--color` on dark images.
