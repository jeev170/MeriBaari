# MeriBaari ("my turn")

Personalised speech recognition and **Hold My Turn** for students with dysarthria, including many with
cerebral palsy. GHCI 27 Hackathon, Problem Statement 2: Accessible Learning.

A student knows the answer but classmates cannot understand her speech, and by the time she is heard the
lesson has moved on. MeriBaari addresses both: it **learns her voice**, and it **asks the class to wait**.

## What it does
| Piece | Detail |
|---|---|
| Student app (`/`) | Sign in with a personal code. Record enrolment sentences. In class: hear the question, **Hold my turn**, speak, tap the candidate you meant, answer is read aloud. Large buttons, keyboard and screen-reader friendly. |
| Teacher dashboard (`/teacher`) | PIN sign-in. Live "X has something to say" alert, hold controls, confirmed answers, student management, lesson creation, one-click personal-model build, CSV export, **delete all of a student's data**. |
| Personal model | Whisper plus a small per-student LoRA adapter trained on that student's recordings (`app/trainer.py`). |
| Before / after | When a personal model exists, the student screen also shows what the *general* model heard. |
| GenAI lessons | A language model (Anthropic API, optional) writes practice sentences and questions from a chapter; rule-based fallback works offline. It never sees student audio or answers. |
| Evaluation | `training/` scripts compare general vs personalised Whisper on held-out TORGO sentences (word error rate, data-size curve). |

**Student words only.** The only way an answer is stored is the student tapping a candidate (`POST /api/confirm`).
Nothing is completed, corrected or improved by AI.

## Run it (demo mode, no GPU)
    pip install -r requirements.txt        # also needs ffmpeg
    MERIBAARI_TEACHER_PIN=123456 uvicorn app.main:app --port 8000
Windows: install ffmpeg (`winget install Gyan.FFmpeg`, then open a new terminal) so browser recordings can be decoded.
Open `/teacher`, sign in, add a student (consent required), give them the code, open `/` on another device.
**Demo mode returns scripted candidates. It is not recognition, and the UI says so.**

## Run it for real (GPU)
    pip install -r requirements-ml.txt
    MERIBAARI_ASR=whisper MERIBAARI_TEACHER_PIN=... uvicorn app.main:app --port 8000
Then: student records ~40 sentences -> teacher clicks **Build model** -> the student's answers use their own adapter.
Microphone access needs **https** (or localhost). See `docs/DEPLOYMENT.md`.

## Tests
    pip install -r requirements-dev.txt && python -m pytest -q      # 32 tests
End-to-end classroom flow (consent, login, enrol, two-way live Hold My Turn SSE, speak, confirm, deletion, accessibility, security) was verified in Chromium.

## Deploy (HTTPS required for microphones)
MeriBaari uses persistent SQLite storage, `ffmpeg`, and Server-Sent Events (`/events`), so deploy it as a Docker container rather than serverless functions:
- **Render (recommended, free HTTPS):** Push this repo to GitHub → Render Dashboard → **New → Blueprint** (reads `render.yaml`) and update `MERIBAARI_TEACHER_PIN`.
- **Docker Compose (local / VM):** `docker compose up -d --build` (works with or without `.env`; see `docs/DEPLOYMENT.md`).

## Honest status
- **Verified:** API, auth/rate-limiting, guardian consent, one-click erasure, `ffmpeg` 16 kHz audio conversion, Docker build + `/api/health`, enterprise Student & Teacher UI + two-way live SSE in Chromium, and real `openai/whisper-base` + PEFT LoRA training end-to-end on CPU (synthetic spoken English).
- **Not yet verified:** Real dysarthric speech WER evaluation on TORGO (`training/` / `MeriBaari_Colab.ipynb`) on a GPU machine; see `docs/EVALUATION.md`.
