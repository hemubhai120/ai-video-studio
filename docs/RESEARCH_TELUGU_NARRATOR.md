# Research: free Telugu male narrator voices (report only — nothing approved, nothing in production)

Checked 2026-12-11 from public Hugging Face model/dataset cards (metadata and README text only) and
GitHub. Only Hugging Face/GitHub are reachable from the cloud session; dataset websites (IISc, IITM)
could not be checked. This is not legal advice. Budget: ₹0 (no paid APIs or subscriptions).

**Production rule:** HKstories narration = original human recordings (`docs/NARRATION.md`). No model below
is approved. A generated voice could only be used after (1) the licence chain is confirmed in writing,
(2) a listening test against the narrator brief, (3) your explicit approval, and it must then be
disclosed as AI-generated narration.

## SYSPIN Telugu Male VITS — **NOT APPROVED FOR PRODUCTION**

| Item | Finding |
|---|---|
| Model | `SYSPIN/tts_vits_coquiai_TeluguMale`, file `te_male_vits_30hrs.pt` (TorchScript, 333 MB), revision `7ec0a2bfa40c635a5961a069646913564032cc4f`, published 2023-09-29 |
| SHA-256 (downloaded copy) | `1204c5f1296cd606625cefe977409405e7201e2c87b9c7c50535b2966216cfe0` (in gitignored `data/models/syspin_te_male/`) |
| Publisher | SYSPIN project, SPIRE Lab, IISc Bengaluru (LIMMITS challenges; contact challenge.syspin@iisc.ac.in) |
| Licence | Repo metadata `cc-by-4.0` only. The card has no other text: no description, attribution wording, training-data licence, or speaker-consent statement (same for all ~50 SYSPIN repos) |
| Training data | "30 hrs" single male speaker (file name). A third-party conversion (`codebucketsolutions/bolo-syspin-telugu-male`) states the SYSPIN TTS corpus is CC-BY-4.0 — second-hand, not verified at the source |
| Commercial use | CC-BY-4.0 would allow it with attribution, but it is **not confirmed** for the weights + data chain |
| Attribution (if ever approved) | e.g. "Telugu male voice: SYSPIN project, SPIRE Lab, IISc Bengaluru (CC-BY-4.0)" — wording to be confirmed with SYSPIN |
| Dependencies | PyTorch (TorchScript), numpy, soundfile; `extra.py` = text tokenizer adapted from Coqui TTS (MPL-2.0 code) |
| Execution | **Not run.** Running the downloaded model was blocked twice by the session's automatic safety check; per your instruction it was not attempted any other way and the session permissions were not changed |
| Expected quality (not heard) | Single-speaker VITS, no emotion/style control; independent CER benchmark (indic-tiny-tts card) shows it intelligible. Likely clean but flat — unlikely to meet the cinematic, emotional brief |
| Status | **NOT APPROVED FOR PRODUCTION.** Research only |

## Other candidates found (none approved)

| Model | Licence (card) | Telugu male | Emotion | Why not now |
|---|---|---|---|---|
| `shankarpandala/chatterbox-telugu` (Chatterbox fine-tune, ~0.5B) | CC-BY-4.0; base `ResembleAI/chatterbox` MIT; data FLEURS + IndicVoices-R (CC-BY-4.0; SLR66 CC-BY-SA excluded) | **zero-shot clone from a 6–15 s reference** | expressiveness from reference | Most interesting for re-using ONE consented narrator voice; but a single-person fine-tune (0 downloads), licence claims unverified, IndicVoices-R is gated; outputs carry Resemble's PerTh watermark; needs download + execution (would hit the same safety check) |
| `ai4bharat/indic-parler-tts` (0.9B) | Apache-2.0 metadata; gated; data labels CC-BY-4.0 | stock speaker "Prakash" | text-described style | gate terms unreadable here; commercial use not stated (see `RESEARCH_VOICE_AND_GPU.md`) |
| `ai4bharat/IndicF5` (+ forks `hareeshbabu82/TeluguIndicF5`, `Noothi/...`) | MIT/Apache metadata; gated | voice clone | from reference | F5-TTS base weights are CC-BY-NC; lineage unconfirmed → unclear commercial rights |
| `kenpath/svara-tts-v1` (3B, Orpheus-style) | Apache-2.0 metadata | `Telugu (Male)` | tags `<happy> <sad> <anger> <fear>` | base `canopylabs/3b-hi-ft-research_release` is access-restricted ("research release", Llama-based); data includes IndicTTS (IITM database terms unknown) → unclear |
| `sulabhkatiyar/indic-tiny-tts-telugu` (22.5M) | CC-BY-4.0; data AI4Bharat Rasa (CC-BY-4.0, gated) | yes | none | flat delivery; tiny model |
| `venkycs/laya-telugu` | CC-BY-4.0 | yes | "no working emotion control" (card) | conversational style, not storytelling |
| `facebook/mms-tts-*`, `onecxi/mms-*`, `codebucketsolutions/bolo-mms-*`, `copycat1/svar-telugu-tts` | CC-BY-NC(-SA) | — | — | **non-commercial: excluded** |
| `multilingual-tts/*-OpenBible-Telugu` | CC-BY-SA-4.0 | — | — | share-alike + Bible-reading style; F5 variant 5.4 GB |
| `prasadvittaldev/orpheus-*`, `BNarayanaReddy/higgs-*` | "other" | — | — | licence unclear: excluded |
| Others without a licence tag | — | — | — | excluded |

## Assessment

* No free model meets **all** of: clear commercial rights, Telugu male, warm/expressive storytelling,
  consistent reusable voice. The only path that meets the brief today is an original human narrator.
* The most promising AI route for later is a **voice clone of one consenting narrator** (e.g. the
  Chatterbox Telugu fine-tune), because it would reproduce *your* approved narrator across episodes.
  It needs: licence confirmation from the authors, an approved way to run the model, a blind listening
  test against the real recordings, and AI-voice disclosure.
* Suggested emails (by you, free): SYSPIN (challenge.syspin@iisc.ac.in) — commercial use and attribution
  wording for the TTS corpus and VITS weights; AI4Bharat — IndicF5 weight lineage and Parler gate terms.
