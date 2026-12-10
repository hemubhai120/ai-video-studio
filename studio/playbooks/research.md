# Research & verification playbook

## 1. Brief (`brief.json`)
mode "B"; input_type: `topic` | `full-script` | `partial-script`; category; language
"te"; format `shorts` (≤ 120 s) or `youtube` (default 300–360 s, custom allowed);
target_duration_s; audience; tone. For a user script, store it as `input_script.md`.

## 2. Sources
- Use web search/fetch in the session. **Claude's memory is never a source.**
- Prefer: peer-reviewed papers, agencies (NASA, ESA, WHO, NIH, NOAA), university and
  museum pages, archaeological survey pages, encyclopaedias, reputable science
  journalism quoting researchers. For scripture: critical editions / named
  translations (e.g. Vyasa Mahabharata Critical Edition; Valmiki Ramayana by
  kanda/sarga), and name regional works explicitly (e.g. Andhra Mahabharatamu by
  the Kavitrayam, Molla Ramayanam, a temple's sthala purana).
- Record title, publisher, URL for each source.

## 3. Claims register (`claims.json`)
Every factual statement that will be narrated becomes a claim:

| field | values |
|---|---|
| `type` | scientific-fact · historical-fact · scriptural-account · regional-variation · traditional-belief · interpretation · hypothesis · popular-claim |
| `status` | verified (≥ 2 independent reliable sources, or 1 authoritative primary) · single-source · disputed · simplification · unsupported |
| `sources` | ≥ 1, with URL |
| `note` | how it must be phrased |

Rules (enforced by `studio check`):
- `unsupported` claims are never narrated; list them under `excluded` with the reason.
- hypothesis / disputed / simplification / popular-claim / scripture / regional /
  belief / interpretation must be narrated with an attribution or hedge phrase
  (see `studio/mode_b/checks.py` HEDGES), e.g. "వ్యాస మహాభారతం ప్రకారం…",
  "సంప్రదాయ విశ్వాసం ప్రకారం…", "కొన్ని ప్రాంతీయ కథనాల్లో…", "ఒక వ్యాఖ్యానం ప్రకారం…",
  "ఒక పరికల్పన ప్రకారం…".
- Never present an interpretation (e.g. "scientific" readings of epics, exact dates
  of mythological events) as established fact.
- List ≥ 5 surprising-but-verified details for the angles step.

## 4. User-supplied scripts
- Full script: extract every factual sentence → claims; keep the user's wording unless
  a claim is unsupported (then propose a fix, don't silently change meaning).
- Partial script: research the gaps; mark added sentences in the storyboard
  (`"added": true`) so the user can review them.
