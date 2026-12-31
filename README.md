# MeriBaari ("my turn")

Personalised speech recognition and **Hold My Turn** for students with dysarthria, including many with
cerebral palsy. GHCI 27 Hackathon, Problem Statement 2: Accessible Learning.

A student knows the answer but classmates cannot understand her speech, and by the time she is heard the
lesson has moved on. MeriBaari addresses both: it **learns her voice**, and it **asks the class to wait**.

## What it does
| Piece | Detail |
|---|---|
| Live sandbox (`/demo`) | 1-click side-by-side Student + Teacher sandbox with scoped demo-only permissions (cannot read, export, train, or delete real student records; both `GET /demo` and `POST /api/demo/bootstrap` return `403` when `MERIBAARI_ASR=whisper`). |
| Student app (`/`) | Sign in with a personal code. Record enrolment sentences. In class: hear the question, **Hold my turn** (two-way live SSE), speak, tap the candidate you meant, answer is read aloud. Large 88px buttons, keyboard and screen-reader friendly. |
| Teacher dashboard (`/teacher`) | PIN sign-in. Live "X has something to say" alert, hold controls, confirmed answers, student management, lesson creation, one-click validation-gated personal-model build, CSV export, **delete all of a student's data** (disk + DB + RAM). |
| Personal model | `openai/whisper-base.en` plus a small per-student LoRA adapter (`r=8, alpha=16`) trained with early stopping & validation loss and decoded WER/CER checks (`app/trainer.py`), hot-swapped via bounded LRU cache (`app/asr.py`). |
| Before / after | When a personal model exists, the student screen also shows what the *general* model heard. |
| GenAI lessons | A language model (Anthropic API, optional) writes practice sentences and questions from a chapter; rule-based fallback works offline. It never sees student audio or answers. |
| Evaluation | `training/` scripts compare general vs personalised Whisper on held-out TORGO sentences (word error rate, data-size curve). |

**Student words only (enforced server-side).** `POST /api/transcribe` issues a one-time `recognition_id`, and `POST /api/confirm` verifies that the submitted text matches a server-generated candidate for that recording (and derives `personalised` and `attempts` server-side). Nothing is completed, corrected or improved by AI.

## Run it (demo mode, no GPU)
    pip install -r requirements.txt        # also needs ffmpeg
    MERIBAARI_TEACHER_PIN=123456 uvicorn app.main:app --port 8000
Windows: install ffmpeg (`winget install Gyan.FFmpeg`, then open a new terminal) so browser recordings can be decoded.
Open `/demo` for an instant 1-click side-by-side Student + Teacher walkthrough, or open `/teacher`, sign in, add a student (consent required), give them the code, and open `/` on another device.
**Demo mode returns scripted candidates. It is not recognition, and the UI says so.**

## Run it for real (GPU)
    pip install -r requirements-ml.txt
    MERIBAARI_ASR=whisper MERIBAARI_TEACHER_PIN=... uvicorn app.main:app --port 8000
Then: student records ~40 sentences -> teacher clicks **Build model** -> the app activates the adapter only if it passes validation.
Microphone access needs **https** (or localhost). See `docs/DEPLOYMENT.md`.

## Tests
    pip install -r requirements-dev.txt && python -m pytest -q      # 61 tests
Includes 54 web-app/API/security/audio/Whisper-guard/isolation/cancellation/TORGO-hygiene tests plus 7 deterministic split & early-stopping unit tests (`tests/test_splits.py`, `tests/test_early_stopping.py`). End-to-end classroom flow (consent, login, enrol, two-way live Hold My Turn SSE, speak, confirm, deletion, accessibility, security) was verified in Chromium.

## Historical TORGO benchmark results

The 75-clip result below measures the research pipeline. The app's 40-clip evaluation is pending. See [evaluation instructions](docs/EVALUATION.md).
Evaluated across **all 8 dysarthric TORGO speakers** (`F01, F03, F04, M01–M05`, 2,880 valid head-mic utterances, 172 min of audio) with **52 independently trained LoRA adapters** on `openai/whisper-base.en` (`r=8`, `alpha=16`, **294,912 trainable parameters = 0.4046%** of base model, deterministic prompt-grouped 80/10/10 split, seed 42, RTX 4050 6 GB laptop GPU). See `docs/EVALUATION.md`, `MeriBaari_FM_EarlyStopping.ipynb`, and `results/`.

![8-Speaker Macro WER and CER Learning Curve](results/graphs/macro_wer_cer_curve.png)

| Training utterances (`n`) | Speakers | Macro WER (%) | Macro CER (%) | WER Improved | CER Improved |
|---:|---:|---:|---:|---:|---:|
| 0 (General `whisper-base.en`) | 8 | 97.19% | 63.39% | — | — |
| 10 | 8 | 69.34% | 54.81% | 6 / 8 | 6 / 8 |
| 25 | 8 | 57.31% | 49.60% | 6 / 8 | 6 / 8 |
| 50 | 8 | 50.87% | 33.84% | 7 / 8 | 6 / 8 |
| **75 (common balanced size)** | **8** | **48.66%** | **32.39%** | **6 / 8** | **7 / 8** |

- **Relative reduction at `n = 75`:** **−49.93% macro WER** (`97.19% → 48.66%`) and **−48.90% macro CER** (`63.39% → 32.39%`); **median WER** dropped **`92.15% → 51.30%`**; excluding outlier `M01`, 7-speaker macro WER still dropped **`72.29% → 45.62%`** (**−36.90% relative**). Across all 52 adapters, **44 / 52** improved WER.
- **At each speaker's largest tested subset (`75–400` utterances):** **8 / 8 speakers improved WER** (macro WER **45.04%**), including `M01` (`271.43% → 67.14%` at `n=200`; best `64.29%` at `n=150`), `M05` (`109.23% → 33.85%` at `n=200`), and `F01` (`94.74% → 47.37%` at `n=75`).
- **Honest failure cases:** Strong baseline speaker `M03` (`8.53%` general WER) degraded sharply at `n=10` (`89.92%`), `F03` needed ≥100 clips to beat baseline, and `F04` exhibited CER spikes at `n=100/150` despite lower WER — reinforcing why MeriBaari uses **Her Words Only (`POST /api/confirm`)** and retains a general-model fallback.

## Deploy (HTTPS required for microphones)
MeriBaari uses persistent SQLite storage, `ffmpeg`, and Server-Sent Events (`/events`), so deploy it as a Docker container rather than serverless functions:
- **Render (recommended, free HTTPS):** Push this repo to GitHub → Render Dashboard → **New → Blueprint** (reads `render.yaml`) and update `MERIBAARI_TEACHER_PIN`.
- **Docker Compose (local / VM):** `docker compose up -d --build` (works with or without `.env`; see `docs/DEPLOYMENT.md`).

## Honest status
- **Verified:** Full web app & API, auth/rate-limiting, guardian consent, one-click erasure, `ffmpeg` 16 kHz audio conversion, Docker build + `/api/health`, enterprise Student & Teacher UI + two-way live SSE in Chromium, real Whisper + PEFT LoRA app inference/training, and the full 8-speaker (52-adapter) TORGO dysarthria benchmark (`results/`).
- **Limitations / Next steps:** TORGO measures English head-mic read speech across 8 speakers (single seed, small held-out test sets of 12–56 clips); classroom usefulness of Hold My Turn and Indian-English / multilingual dysarthric speech require a consented school pilot.

## Updating an existing installation

Stop the previous server and back up the data directory before upgrading. Start one application worker. SQLite adds a workspace column to existing students and lessons, assigning existing rows to the PIN-protected classroom. Review any older demonstration records there. Each new demo gets its own workspace. Sessions expire after 12 hours or a server restart. Sign in again after upgrading.
