# Architecture

    Browser (student)  --\                      /-- Whisper (general)
    Browser (teacher)  ---> FastAPI (app/main.py) --- Whisper + per-student LoRA adapter (data/adapters/<id>)
                          |   |                  \-- Trainer thread (app/trainer.py)
                          |   +-- SQLite (data/meribaari.db): students, recordings, lessons, holds, answers
                          +------ data/recordings/<student>/*.wav (16 kHz mono)
    Two-way live view: Server-Sent Events (`/events` for teacher, `/api/student/events` for student)
    Judge sandbox (demo mode only): `/demo` (`POST /api/demo/bootstrap`, returns 403 in real Whisper mode)

- **asr.py**: `DemoASR` (scripted) or `WhisperASR` (`openai/whisper-base.en` default, `no_repeat_ngram_size=3`). One base model in memory; per-student PEFT LoRA adapters are hot-swapped under a thread lock with a bounded LRU cache (`max_loaded_adapters=16`) and evicted from RAM immediately on student deletion or retrain. "General" decoding disables the adapter.
- **trainer.py**: LoRA (`r=8, alpha=16, dropout=0.05`, `q_proj`/`v_proj`) on a student's enrolment recordings with deterministic 85/15 train/val split, patience-3 early stopping, and validation-loss gating (keeps general Whisper if the adapter does not beat baseline validation loss); saves atomically; refuses in demo mode.
- **lessons.py**: sentence extraction, and optional language-model generation of practice sentences/questions.
- **audio.py**: ffmpeg conversion to 16 kHz mono WAV, silence/length checks with student-friendly messages.
- **security.py**: HMAC-signed httpOnly cookies, login rate limiting. Teacher routes need a teacher cookie.
- Scaling: SQLite + one process suits a classroom or school. For many schools, move to Postgres, object storage and a GPU worker queue.
