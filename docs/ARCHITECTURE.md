# Architecture

    Browser (student)  --\                      /-- Whisper (general)
    Browser (teacher)  ---> FastAPI (app/main.py) --- Whisper + per-student LoRA adapter (data/adapters/<id>)
                          |   |                  \-- Trainer thread (app/trainer.py)
                          |   +-- SQLite (data/meribaari.db): students, recordings, lessons, holds, answers
                          +------ data/recordings/<student>/*.wav (16 kHz mono)
    Teacher live view: Server-Sent Events (/events)

- **asr.py**: `DemoASR` (scripted) or `WhisperASR`. One base model in memory; adapters are loaded per student
  with PEFT and switched with a lock. "General" decoding disables the adapter.
- **trainer.py**: LoRA (r=16, q/v projections) on a student's enrolment recordings; saves atomically; refuses in demo mode.
- **lessons.py**: sentence extraction, and optional language-model generation of practice sentences/questions.
- **audio.py**: ffmpeg conversion to 16 kHz mono WAV, silence/length checks with student-friendly messages.
- **security.py**: HMAC-signed httpOnly cookies, login rate limiting. Teacher routes need a teacher cookie.
- Scaling: SQLite + one process suits a classroom or school. For many schools, move to Postgres, object storage and a GPU worker queue.
