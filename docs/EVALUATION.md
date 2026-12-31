# Evaluation Results & Protocol (TORGO Dysarthric Speech)

## 1. Completed Benchmark Summary
Evaluated in [MeriBaari_FM_EarlyStopping.ipynb](../MeriBaari_FM_EarlyStopping.ipynb) using the modular scripts in `training/` (`prepare_torgo.py`, `prepare_splits.py`, `finetune_whisper_lora.py`, `evaluate.py`). Full metrics live in `results/aggregate_metrics.csv`, `results/metrics/*_metrics.json`, and `results/graphs/*_learning_curve.png`.

- **Dataset:** TORGO head-microphone recordings across all **8 dysarthric speakers** (`F01, F03, F04, M01, M02, M03, M04, M05`), **2,880 valid utterances** (`172.16 min` audio; 118 invalid/short/missing recordings excluded; control speakers `FC*`/`MC*` excluded).
- **Leak-free split protocol (`seed=42`):** Case/punctuation-normalised exact prompt groups assigned wholly to deterministic **80/10/10 train/validation/test** splits, verified by 7 unit tests (`tests/test_splits.py`, `tests/test_early_stopping.py`). Nested prefixes (`10, 25, 50, 75, 100, 150, 200, 400`) trained from fresh base weights; fixed held-out test IDs verified via SHA-256 manifest digest.
- **Model & training:** `openai/whisper-base.en` (72.9M params) + LoRA (`r=8, alpha=16, dropout=0.05` on `q_proj`/`v_proj`, **294,912 trainable params = 0.4046%**), AdamW (`lr=1e-4`, `wd=0.01`), batch 1 × grad accum 8, FP16 AMP + gradient checkpointing, patience=8 early stopping on validation loss, RTX 4050 laptop GPU (6 GB).

## 2. Balanced 8-Speaker Macro Results (`n = 0..75`)

| Train `n` | Speakers | Macro WER (%) | Macro CER (%) | WER Improved | CER Improved |
|---:|---:|---:|---:|---:|---:|
| 0 (General) | 8 | 97.19% | 63.39% | — | — |
| 10 | 8 | 69.34% | 54.81% | 6 / 8 | 6 / 8 |
| 25 | 8 | 57.31% | 49.60% | 6 / 8 | 6 / 8 |
| 50 | 8 | 50.87% | 33.84% | 7 / 8 | 6 / 8 |
| **75** | **8** | **48.66%** | **32.39%** | **6 / 8** | **7 / 8** |

- At common size **`n = 75`**, speaker-macro WER fell by **48.52 pp (−49.93% relative)** and CER fell by **30.99 pp (−48.90% relative)**. **Sensitivity check:** median speaker WER dropped **`92.15% → 51.30%`**, and excluding high-insertion speaker `M01` (`271.43% → 70.00%`), the remaining 7 speakers still improved from **`72.29% → 45.62%`** (**−36.90% relative**).
- Across all **52 independently trained adapters**, WER improved in **44 runs**, tied in **2**, and worsened in **6**.
- At each speaker's largest tested subset (`75–400` utterances), **all 8 / 8 speakers improved WER** (macro WER **45.04%**).

## 3. Per-Speaker Results (General vs. `n = 75` & Largest Subset)

| Speaker | Valid Clips | Test Clips | General WER % | `n=75` WER % | Largest `n` | Largest `n` WER % | General CER % | `n=75` CER % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F01 | 121 | 12 | 94.74% | 47.37% | 75 | 47.37% | 70.45% | 31.82% |
| F03 | 563 | 56 | 55.88% | 59.80% | 400 | 49.02% | 40.09% | 39.87% |
| F04 | 249 | 25 | 50.98% | 33.33% | 150 | 43.14% | 32.92% | 26.67% |
| M01 | 374 | 37 | 271.43% | 70.00% | 200 | 67.14% | 174.61% | 44.58% |
| M02 | 397 | 40 | 89.55% | 55.22% | 200 | 47.76% | 62.62% | 36.39% |
| M03 | 410 | 41 | 8.53% | 8.53% | 200 | 7.75% | 4.05% | 4.69% |
| M04 | 286 | 29 | 97.14% | 74.29% | 200 | 64.29% | 62.68% | 51.28% |
| M05 | 480 | 48 | 109.23% | 40.77% | 200 | 33.85% | 59.68% | 23.84% |

*(Note: `M01` reached its lowest observed WER of `64.29%` at `n=150` and `F04` reached `31.37%` at `n=50`; per-speaker test minima are retrospective observations, not pre-selected operating points.)*

## 4. Real Held-Out Transcripts & Root-Cause Failure Analysis

### Real Before / After Examples (`results/inference/M05_200_predictions.json`, unseen test prompts)
| Utterance ID | Spoken Target | General `whisper-base.en` | Personalised LoRA (`n=200`) | WER |
|---|---|---|---|---|
| `M05_Session2_0130` | *"I looked up and noticed two old men."* | *"I licked up and looked at the old men."* | ***"I looked up and noticed two old men."*** | `0.38 → 0.00` |
| `M05_Session2_0152` | *"The box contained three sweaters."* | *"The box contains three few letters"* | ***"The box contained three sweaters."*** | `0.60 → 0.00` |
| `M05_Session2_0213` | *"I have had my bell rung."* | *"I have had my best ooong"* | ***"I have had my bell rung."*** | `0.33 → 0.00` |
| `M05_Session2_0005` | *"explore"* | *"Egg Glower"* | ***"explore"*** | `2.00 → 0.00` |

### Honest Failure Cases & Diagnosed Root Causes
- **Root cause of `F04` CER spike (`results/inference/F04_100_predictions.json`):** Inspecting per-utterance predictions confirmed the `395.00%` CER spike at `n=100` was caused by **4 invalid `"xxx"` placeholder reference transcripts** (`F04_Session2_0012`, `_0025`, `_0068`, `_0161`), two of which (`_0068` and `_0025`) triggered **130-token greedy repetition loops** (`"singsingsing..."`, 509 chars; `"saysaysay..."`, 382 chars) hitting `max_new_tokens=128`. Post-hoc diagnostic on the 21 valid speech clips of the exact same `F04` (`n=100`) model drops normalised CER from **`395.00%` → `12.72%`** (beating general Whisper's `16.67%`) and WER from `43.14%` → `29.79%` (vs. general `36.17%`). *(Reproducibility note: `training/prepare_torgo.py` defaults to the exact historical v1 protocol to reproduce the historical transcript filtering used for these 52 runs. GPU training may vary across environments; pass `--exclude-xxx` for the cleaned v2 protocol. `M05_200_predictions.json` has 0 `"xxx"` clips; `F04` at `n=150` shares the exact same 4 `"xxx"` test IDs and still awaits separate per-utterance prediction logging.)* This directly motivates `no_repeat_ngram_size=3` and MeriBaari's **"Her words only" (`POST /api/confirm`)** tap-to-confirm UI.
- **Small-data regression (`M03`, `F03`):** Strong baseline speaker `M03` (`8.53%` general WER) deteriorated to `89.92%` at `n=10`, and `F03` needed ≥100 clips to beat general Whisper. Deployment should gate personal adapters on validation WER/CER and keep a general-model fallback.
- **Scope:** Eight speakers, single seed (`42`), small held-out test sets (`12–56` clips), English head-mic read speech — not classroom conversation or clinical validation. **Hold My Turn** is a working feature whose classroom impact remains to be tested with learners.

## Speaker variation at 75 examples

Mean WER decrease 48.52 percentage points, median 28.59, 95% bootstrap interval for the mean [14.46, 96.97]. This descriptive interval uses 20,000 paired resamples of the eight speakers, with seed 42. M01 has a large influence. A single training seed and eight speakers limit generalisation. Run `python -m training.summarize75` to reproduce it. The median paired change differs from subtracting the two marginal medians. Pooled WER requires word counts or aligned predictions for every speaker.

## Application evaluation with 40 enrolment clips

The 52 historical runs do not measure the app's 40-clip workflow. With the ML dependencies, ffmpeg, Whisper weights and a cleaned TORGO manifest made with `--exclude-xxx`, run from the project root, once per speaker.

    python -m training.evaluate_app40 --manifest cleaned.csv --speaker F04 --out results/app40/F04.json

This selects 40 distinct training prompts that pass the app's quality checks. The app reserves validation prompts from those 40 and decides whether to deploy the adapter. The held-out test set stays separate. Quality-rejected test clips count as empty predictions. The report includes the decision and the general and deployed top-choice error rates. TORGO head-mic recordings cannot establish classroom microphone performance. No 40-clip result is claimed in this release.
