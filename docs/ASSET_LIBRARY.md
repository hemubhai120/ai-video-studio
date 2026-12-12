# Sound library — free music and SFX with a licence record for every file

Code: `studio/assets.py` (`python -m studio assets …`). Root: `assets/` (env `HKSTORIES_ASSETS`
to move it, e.g. to the data drive).

```
assets/music/              music beds — violin, flute, veena, orchestral, ambient
assets/sfx/ambience/       loopable nature / room beds (forest, lake, wind, mystic drone)
assets/sfx/actions/        one-shots tied to a visual action (fall, splash, arrows, footsteps…)
assets/sfx/transitions/    whoosh, riser, soft impact
assets/library.json        the index (committed)
<file>.source.json         licence record next to each audio file (committed)
```

Audio files are **gitignored** (the repository is public); records and the index are
committed. A fresh clone therefore shows records whose audio is missing: copy your library
back, or regenerate the placeholders.

## Record fields

`id, kind, title, style, moods, tags, licence, licence_name, licence_note, source_url,
creator, attribution_required, attribution_text, content_id (yes|no|unknown), downloaded
(date), imported, original_name, file, sha256, duration_s, placeholder, notes`.

## Allowed licences (anything else is refused)

| licence id | attribution | notes |
|---|---|---|
| `youtube-audio-library` | per track (must be stated) | you download it in YouTube Studio → Audio Library (not reachable from the cloud); copy the exact attribution text when required; use outside YouTube must be checked per track |
| `pixabay-content-license` | no | free commercial use; some music is in Content ID — record `--content-id yes` and keep the licence certificate |
| `cc0`, `public-domain` | no | for public domain, the *recording* must be PD, not only the composition |
| `cc-by-4.0`, `cc-by-3.0` | yes (text required) | credit goes into the video description (`studio assets credits`) |
| `generated-local` | no | made on this machine (placeholders) |

Refused: CC-BY-SA (share-alike would bind the whole video), any NC / ND licence, unknown
or "free for YouTube" claims, film/TV/label music. Every non-generated import needs
`--i-checked-licence`, a source URL, the creator and the download date.

## Commands

```bash
python -m studio assets import ~/Downloads/peaceful_veena.mp3 --kind music --style veena \
    --moods peaceful,devotional --licence pixabay-content-license \
    --source-url https://pixabay.com/music/... --creator "Artist name" --content-id unknown \
    --downloaded 2026-12-12 --i-checked-licence
python -m studio assets import thunder.wav --kind action --tags thunder,storm --licence cc0 \
    --source-url https://... --creator "..." --i-checked-licence
python -m studio assets placeholders [--force]   # 25 generated-local placeholders (~45 s)
python -m studio assets check                    # records, SHA-256, licences, orphan files
python -m studio assets list | search --kind music --style violin --mood sad
python -m studio assets credits                  # attribution lines for the description
```

Selection: a cue asks for `{style, mood}` (or an exact `asset` id, or `tag:<tag>` for SFX);
real recordings are always preferred over placeholders.

## Placeholder set (licence `generated-local`, `placeholder: true`)

Music (48 s loops): `ph_violin_peaceful`, `ph_violin_sad`, `ph_flute_peaceful`,
`ph_veena_mystical`, `ph_veena_peaceful`, `ph_orchestral_tense`, `ph_orchestral_heroic`,
`ph_orchestral_sad`, `ph_ambient_peaceful`. Ambience (30 s loops): forest, lake, wind,
mystic. Actions: footsteps-grass, water-scoop, water-splash, body-fall, bow-twang, arrows,
thunder, divine-shimmer, voice-echo-boom. Transitions: whoosh, riser, soft-impact.

They are simple synthesis (additive bowed tone, breathy flute, Karplus-Strong veena over a
tanpura-like drone, string/horn pads with timpani) — good enough to test timing and levels,
**not** final quality. Audio QC warns whenever one is used.
