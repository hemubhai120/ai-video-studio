# project.json reference

Used by `scripts/produce.py`. Paths are resolved relative to the project folder
first, then the repository root. Keys starting with `_` are comments.

## Top level

| Key | Default | Meaning |
|---|---|---|
| `title` | — | Video title (used for cards, thumbnail, metadata) |
| `slug` | folder name | Output name: `output/<slug>/<slug>.mp4` |
| `format` | `youtube` | `youtube` (1920×1080), `shorts` (1080×1920), `square` |
| `language` | — | `te`, `hi`, `en`… used for Whisper + file names |
| `style` | `youtube` | Subtitle style: `youtube`, `shorts`, `cinematic`, `devotional` |
| `fit` | `cover` | How sources fill the frame: `cover` (crop), `contain` (bars), `blur` (blurred fill) |
| `zoom` | `1.15` | Max Ken Burns zoom |
| `default_duration` | `4` | Seconds per scene when a scene has no duration/narration |
| `transition` | `fade` | Default transition between scenes (any FFmpeg `xfade` name or `none`) |
| `transition_duration` | `0.8` | Seconds |
| `scenes` | — | List of scenes (below) |
| `narration` | — | One narration file for the whole body (don't combine with per-scene narration) |
| `narration_delay` | `0` | Seconds before the narration starts |
| `narration_fit` | `extend-video` | `extend-video`, `trim`, `video`, `loop-video`, `stretch-video` |
| `narration_tail` | `0.8` | Picture kept after the narration ends (extend-video) |
| `scene_padding` | `0.6` | Extra seconds added after each per-scene narration |
| `intro` / `outro` | — | HyperFrames card: `{template, duration, vars, enabled, quality}` |
| `card_transition` / `card_transition_duration` | `fade` / `0.8` | Between intro/body/outro |
| `subtitles` | `{mode: none}` | See below |
| `music` | — | `{file, volume (0.18), duck (true), fade_in (1.5), fade_out (2.5), start (0)}` |
| `sfx` | `[]` | `"file@seconds[:volume]"` — times on the **final** timeline (intro included) |
| `logo` / `logo_pos` / `logo_width` | — / `br` / `0.12` | Watermark image, position `tl tr bl br`, width as a fraction of the video width |
| `fade` | `0.5` | Fade from/to black at start/end |
| `thumbnail` | — | `{title, subtitle, image | at (seconds), color, position (bottom/top)}` |
| `youtube` | — | `{title, description, tags}` → report with chapters appended |
| `output_dir` | `output/<slug>` | |

## Scene

| Key | Meaning |
|---|---|
| `image` / `video` / `color` | Source (one of them). Videos: `start` = in-point (s) |
| `duration` | Seconds on screen (auto-extended to fit `narration`) |
| `narration` | Audio for this scene; the scene lasts as long as the voice + padding |
| `narration_delay` | Default 0.3 s into the scene |
| `motion` | `zoom-in`, `zoom-out`, `pan-left`, `pan-right`, `pan-up`, `pan-down`, `none`, `auto` |
| `transition` | Transition **into the next** scene, overrides the default |
| `transition_duration` | Overrides the default |
| `fit` | Per-scene `cover` / `contain` / `blur` |
| `caption` | On-screen text for `subtitles.mode: captions` |
| `chapter` | YouTube chapter title starting at this scene |

## Subtitles

```json
"subtitles": {
  "mode": "whisper",          // whisper | captions | srt | none
  "model": "small",           // tiny | base | small | medium | large-v3 | turbo
  "language": "te",
  "task": "transcribe",       // or "translate" (→ English)
  "prompt": "అర్జునుడు, కృష్ణుడు",  // spelling hints for names
  "srt": "subs/fixed.te.srt", // for mode srt
  "burn": true,               // burn into the video (false = only .srt/.vtt files)
  "style": "cinematic",
  "max_chars": 42,
  "font": "Noto Sans Telugu"
}
```

Timing: total length = sum of scene durations (transitions overlap inside the
scenes) + intro + outro − card transitions.
