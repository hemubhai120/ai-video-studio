# Publishing metadata playbook (`publish.json`)

Fields: title (Telugu first; ≤ 70 chars shown), primary_keyword, description
(first 150 chars carry the keyword; include sources "మూలాలు / Sources" and the
engagement question; AI-visuals note), tags (5–15, ≤ 500 chars), hashtags (3–5;
#Shorts for Shorts), thumbnail_text (≤ 4 words), thumbnail_concept,
instagram_caption, instagram_hashtags, ai_disclosure_answer + ai_disclosure.

`python3 -m studio pack` builds the upload folder and an **internal** SEO
hygiene score (not a YouTube metric). Upload manually; approval is recorded with
`--approve NAME` (hash-locked to the exact files). API publishing is a later,
optional phase.
