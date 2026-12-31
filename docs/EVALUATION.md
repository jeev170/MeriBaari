# Evaluation Results & Protocol (TORGO Dysarthric Speech)

## 1. Completed Benchmark Summary
Evaluated in [MeriBaari.ipynb](../MeriBaari.ipynb) using the modular scripts in `training/` (`prepare_torgo.py`, `prepare_splits.py`, `finetune_whisper_lora.py`, `evaluate.py`). Full metrics live in `results/aggregate_metrics.csv`, `results/metrics/*_metrics.json`, and `results/graphs/*_learning_curve.png`.

- **Dataset:** TORGO head-microphone recordings across all **8 dysarthric speakers** (`F01, F03, F04, M01, M02, M03, M04, M05`), **2,818 cleaned valid utterances** (excluding `"xxx"` unintelligible placeholders, `.jpg`/`.png` picture prompt filenames, invalid/short/missing recordings, and control speakers `FC*`/`MC*`).
- **Leak-free split protocol (`seed=42`):** Case/punctuation-normalised exact prompt groups assigned wholly to deterministic **80/10/10 train/validation/test** splits, verified by 7 unit tests (`tests/test_splits.py`, `tests/test_early_stopping.py`). Nested prefixes (`10, 25, 50, 75, 100, 150, 200, 400`) trained from fresh base weights; fixed held-out test IDs verified via SHA-256 manifest digest.
- **Model & training:** `openai/whisper-base.en` (72.9M params) + LoRA (`r=8, alpha=16, dropout=0.05` on `q_proj`/`v_proj`, **294,912 trainable params = 0.4046%**), AdamW (`lr=1e-4`, `wd=0.01`), batch 1 × grad accum 8, FP16 AMP + gradient checkpointing, patience=8 early stopping on validation loss, RTX 4050 laptop GPU (6 GB).

## 2. Balanced 8-Speaker Macro Results (`n = 0..75`)

| Train `n` | Speakers | Macro WER (%) | Macro CER (%) | WER Improved | CER Improved |
|---:|---:|---:|---:|---:|---:|
| 0 (General) | 8 | 77.69% | 49.13% | — | — |
| 10 | 8 | 54.81% | 34.71% | 7 / 8 | 7 / 8 |
| 25 | 8 | 50.61% | 32.12% | 7 / 8 | 6 / 8 |
| 50 | 8 | 47.82% | 30.25% | 7 / 8 | 6 / 8 |
| **75** | **8** | **48.15%** | **29.27%** | **7 / 8** | **7 / 8** |

- At common size **`n = 75`**, speaker-macro WER fell by **29.55 pp (−38.02% relative)** and CER fell by **19.86 pp (−40.42% relative)**. Median speaker WER dropped **`90.88% → 50.25%`**.
- Across all **52 independently trained adapters**, WER improved in **47 runs** and worsened in **5**; CER improved in **44**, tied in **1**, and worsened in **7**.
- At each speaker's largest tested subset (`75–400` utterances), **all 8 / 8 speakers improved WER** (macro WER **45.89%**).

## 3. Per-Speaker Results (General vs. `n = 75` & Largest Subset)

| Speaker | Test Clips | General WER % | `n=75` WER % | Largest `n` | Largest `n` WER % | General CER % | `n=75` CER % |
|---|---:|---:|---:|---:|---:|---:|---:|
| F01 | 12 | 100.00% | 58.33% | 75 | 58.33% | 80.00% | 38.00% |
| F03 | 54 | 41.73% | 33.86% | 400 | 29.92% | 21.95% | 16.77% |
| F04 | 25 | 53.33% | 44.44% | 150 | 44.44% | 29.78% | 25.78% |
| M01 | 37 | 92.42% | 56.06% | 200 | 62.12% | 62.30% | 31.15% |
| M02 | 41 | 89.33% | 64.00% | 200 | 56.00% | 59.94% | 42.77% |
| M03 | 41 | 10.00% | 10.77% | 200 | 9.23% | 5.32% | 6.13% |
| M04 | 28 | 94.34% | 75.47% | 200 | 69.81% | 63.36% | 47.71% |
| M05 | 48 | 140.37% | 42.24% | 200 | 37.27% | 70.43% | 25.89% |

*(Note: `M01` reached `48.48%` WER at `n=100`; per-speaker test minima are retrospective observations, not pre-selected operating points.)*

## 4. Real Held-Out Transcripts & Root-Cause Failure Analysis

### Real Before / After Examples (`results/inference/M05_200_predictions.json`, unseen test prompts)
| Utterance ID | Spoken Target | General `whisper-base.en` | Personalised LoRA (`n=200`) | WER |
|---|---|---|---|---|
| `M05_Session2_0130` | *"I looked up and noticed two old men."* | *"I licked up and looked at the old men."* | ***"I looked up and noticed two old men."*** | `0.38 → 0.00` |
| `M05_Session2_0152` | *"The box contained three sweaters."* | *"The box contains three few letters"* | ***"The box contained three sweaters."*** | `0.60 → 0.00` |
| `M05_Session2_0213` | *"I have had my bell rung."* | *"I have had my best ooong"* | ***"I have had my bell rung."*** | `0.33 → 0.00` |
| `M05_Session2_0005` | *"explore"* | *"Egg Glower"* | ***"explore"*** | `2.00 → 0.00` |

### Data Hygiene Discovery & Honest Edge Cases
- **Eliminating the `F04` CER spike via data hygiene:** In an earlier unfiltered run (2,880 utterances), `F04` showed a `395.00%` CER spike at `n=100` (`results/inference/F04_100_predictions.json`), which we traced to **4 invalid `"xxx"` placeholder labels** (two triggering 130-token greedy repetition loops; excluding them dropped CER to `12.72%`). Filtering `\bxxx\b` and `.jpg`/`.png` prompt filenames in `training/prepare_torgo.py` and retraining all 52 adapters on the cleaned 2,818-utterance manifest eliminated the `F04` spike completely (`29.78% → 25.78%` CER at `n=75`, `26.67%` at `n=100`, `26.22%` at `n=150`).
- **Strong-baseline edge case (`M03`):** Strong baseline speaker `M03` (`10.00%` general WER) showed slight regression at `n=75` (`10.77%`) before improving to `9.23%` at `n=200`. Deployment therefore gates personal adapters on validation checks and retains a general-model fallback.
- **Scope:** Eight speakers, single seed (`42`), small held-out test sets (`12–54` clips), English head-mic read speech — not classroom conversation or clinical validation. **Hold My Turn** is a working feature whose classroom impact remains to be tested with learners.

## Speaker variation at 75 examples

Mean WER decrease 29.55 percentage points, median 22.10, 95% bootstrap interval for the mean [12.28, 51.98]. This descriptive interval uses 20,000 paired resamples of the eight speakers, with seed 42. A single training seed and eight speakers limit generalisation. Run `python -m training.summarize75` to reproduce it. The median paired change differs from subtracting the two marginal medians. Pooled WER requires word counts or aligned predictions for every speaker.

## Application evaluation with 40 enrolment clips

The 52 historical runs do not measure the app's 40-clip workflow. With the ML dependencies, ffmpeg, Whisper weights and a cleaned TORGO manifest made with `--exclude-xxx`, run from the project root, once per speaker.

    python -m training.evaluate_app40 --manifest cleaned.csv --speaker F04 --out results/app40/F04.json

This selects 40 distinct training prompts that pass the app's quality checks. The app reserves validation prompts from those 40 and decides whether to deploy the adapter. The held-out test set stays separate. Quality-rejected test clips count as empty predictions. The report includes the decision and the general and deployed top-choice error rates. TORGO head-mic recordings cannot establish classroom microphone performance. No 40-clip result is claimed in this release.
