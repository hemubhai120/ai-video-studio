# Storytelling & retention playbook

## 1. Angles and hooks (`angles.json`)
Three angles (premise, emotional driver, structure, zero-cost visual feasibility,
risk), ≥ 5 hooks, a recommended angle with reasons. Hooks must be backed by
claims — never promise what the video does not deliver.

## 2. Structure
Hook (Shorts 0–5 s, long 0–15 s) → context → escalating sections, each opening a
curiosity loop that is closed later → re-hook every ~45–60 s (long-form) →
payoff → conclusion → one engagement question.

## 3. Telugu narration
- Spoken Telugu, not bookish; short sentences; one idea per sentence.
- One concrete example/analogy per concept.
- Consistent spellings (keep a glossary per project; it doubles as a Whisper prompt).
- Length budget (estimate, calibrate on your voice): ~95–135 words/min.
  Shorts ≤ 120 s ≈ 170–200 words; 5–6 min long-form ≈ 550–700 words.
- Avoid: repetition, clickbait ("షాక్ అవుతారు", "నమ్మలేరు"…), superlatives
  without a claim, fake urgency. `studio check` enforces the banned list.

## 4. Storyboard (`storyboard.json`)
One scene per sentence (or short sentence pair). Per scene: `narration`, `claims`,
`emphasis` (words highlighted in subtitles), `visual`, `transition`, `sfx`.
Visual sources, in order of preference: your footage/library → licensed/public
domain → `card` (HyperFrames fact-card for numbers/definitions) → `generated`
(open image model, prompt uses the character bible for consistency).
**Never use an unrelated visual to fill time** — leave the scene `missing` and ask.
Realistic AI images of real people/places must be labelled as illustrative.
