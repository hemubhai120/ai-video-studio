# Research: IndicF5, Indic Parler-TTS, free Kaggle GPU (report only — nothing integrated)

Checked 2026-12-10 from the public model and dataset pages. The Hugging Face access-condition
texts are behind a login and were **not** readable from here; the gate terms must be read
while logged in before any decision. This is not legal advice.

## Summary

| | IndicF5 | Indic Parler-TTS |
|---|---|---|
| What it does | Clones a voice from a short reference clip + its transcript | Fixed set of named speakers, style set by a text description |
| Your own voice | **Yes** (needs a clean 5–15 s reference of you) | **No** — Telugu speakers are Prakash, Lalitha, Kiran (recommended: Prakash, Lalitha) |
| Telugu | Supported (one of 11 languages); no Telugu-specific score published | Supported; Native Speaker Score 88.5 % (fine-tuned) / 89.8 % (pretrained); card: "smooth and natural tonal quality for Telugu" |
| Size | 0.4 B parameters, F32 | 0.9 B parameters, F32 |
| Model licence (card metadata) | MIT (HF metadata only; no LICENSE file found — the GitHub LICENSE link returned 404) | Apache-2.0 (card text: "permissively licensed under the Apache 2.0 license"); parler-tts library Apache-2.0 |
| Training data | 1,417 h from Rasa, IndicTTS, LIMMITS, IndicVoices-R (no licences on the card) | GLOBE ("CC V1"), IndicTTS, LIMMITS, Rasa, IndicVoices(-R) — labelled CC BY 4.0 on the card |
| Gated | Yes (accept conditions on HF; text not visible) | Yes (same) |
| Usage terms visible | "only clone voices for which you have explicit permission" | none beyond Apache-2.0 |
| Commercial use stated? | **No statement** | **No explicit statement**; licence labels are permissive |
| Open question | Built on F5-TTS. F5-TTS's own *pretrained* models are CC-BY-NC (Emilia data). The IndicF5 pages do not say whether IndicF5 started from those weights. A third-party fine-tune (Dhee-Indic-F5) claims its lineage is non-commercial. | GLOBE "CC V1" not explained; IndicVoices-R hours differ between cards (4,067 h vs 1,704 h on the dataset card) |
| Hardware | No figures published. Our earlier CPU trial plan: slow on CPU; GPU preferred | No figures published; sample code uses CUDA if present, else CPU |
| Free resources | Kaggle T4 (16 GB) is enough for 0.4 B; on the 8 GB laptop CPU it would be slow and memory-tight | Kaggle T4 enough; CPU possible but slow |
| Successor | Both cards now recommend **Indic-Speak** (22 languages) — not yet checked |

## Assessment

- **Commercial-use risk.** Indic Parler-TTS is the clearer of the two on paper (Apache-2.0 model,
  CC BY 4.0 data labels; CC BY requires attribution of the datasets). IndicF5's MIT label is
  undermined by the unresolved F5-TTS/Emilia (CC-BY-NC) question. Neither should be used for a
  monetised channel until the gate terms are read and, for IndicF5, AI4Bharat confirms the
  weight lineage.
- **Fit for HKstories.** Your requirement is *your own voice*. Only IndicF5 can do that; Parler
  gives a stock voice (Prakash/Lalitha), which is a different product decision.
- **Quality.** No independent Telugu evaluation of IndicF5 was found; Parler's NSS ~89 % is the
  authors' own number. Both need a blind listening test on our own Telugu scripts (numbers,
  English loan words, names) before any use.
- **Running it for ₹0.** Both fit on a free Kaggle T4; neither is advisable on the 8 GB laptop.

## Suggested next step (only if you approve)

1. You log in to Hugging Face, open both gate forms, and paste the condition texts to me.
2. One Kaggle notebook (no secrets in it) generates 3 of our Octopus lines with each model
   (IndicF5 from a 10 s clip of your voice) for a blind listening test against your recording.
3. Decide after listening + licence answers. Until then: own recordings only.

## Free Kaggle GPU workflow for future images (investigation)

- Kaggle does not publish a fixed quota; reports range 15–41 GPU-h/week, commonly ~30 h,
  shown in your account settings. Sessions end after 12 h. GPU: 2× T4 16 GB (P100 reportedly
  retired 15 Sep 2026 — unconfirmed). Phone verification is needed for GPU. Out of quota =
  no GPU until reset, no billing.
- Repeatable workflow (design, not built):
  1. `studio images --export-kaggle <storyboard>` writes a small job bundle (prompts, seeds,
     model id, expected file names, SHA list) — no tokens inside.
  2. You upload the bundle as a private Kaggle dataset, run the pinned notebook
     (`kaggle/` folder; SSD-1B, Apache-2.0), download the output zip.
  3. `studio images --import <zip>` verifies names/sizes, places them in the job and records
     model + seed per image (provenance).
  Images for one Short (12–16) should take well under 1 GPU-hour. Nothing in the pipeline
  assumes Kaggle is available: missing images simply block the `images` step with a clear message.
- Not done: no Kaggle account or notebook was run from here (Kaggle is not reachable from this
  environment and needs your login).

## Sources

- [IndicF5 model card](https://huggingface.co/ai4bharat/IndicF5), [IndicF5 GitHub](https://github.com/AI4Bharat/IndicF5),
  [IndicF5 on AIKosh](https://aikosh.indiaai.gov.in/home/models/details/aibharat_indicf5.html),
  [HF discussion on commercial use](https://huggingface.co/ai4bharat/IndicF5/discussions/3),
  [Dhee-Indic-F5 (third-party lineage claim)](https://huggingface.co/dheeyantra/dhee-indic-f5)
- [F5-TTS licence section](https://github.com/SWivid/F5-TTS)
- [Indic Parler-TTS](https://huggingface.co/ai4bharat/indic-parler-tts), [pretrained](https://huggingface.co/ai4bharat/indic-parler-tts-pretrained),
  [parler-tts library](https://github.com/huggingface/parler-tts), [IndicVoices-R dataset](https://huggingface.co/datasets/ai4bharat/indicvoices_r)
- Kaggle quota reports: [gpuperhour.com](https://gpuperhour.com/blog/free-cloud-gpus-and-credits),
  [aicreditmart.com](https://aicreditmart.com/ai-credits-providers/kaggle-free-gpu-tpu-30-hours-week-access-guide-2026/),
  [aimultiple.com](https://aimultiple.com/free-cloud-gpu)
