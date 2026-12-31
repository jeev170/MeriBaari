# Deployment

1. **Pick a host.** Demo mode runs on any small VM. Real recognition needs a GPU (a 6 GB GPU or T4 is enough for `openai/whisper-base.en`).
2. **Configure.** `cp .env.example .env`; set `MERIBAARI_TEACHER_PIN`, `MERIBAARI_COOKIE_SECURE=1`, and `MERIBAARI_ASR=whisper` for real use.
3. **Run.** `docker compose up -d --build` (use `--build-arg ML=1` for the ML image; GPU containers need the NVIDIA container toolkit),
   or `uvicorn app.main:app --host 0.0.0.0 --port 8000` behind a reverse proxy.
4. **HTTPS is required** for microphones on non-localhost origins. Put Caddy or nginx in front, or use a tunnel for a classroom trial.
5. **Persist** the `/data` volume (database, recordings, adapters, signing key). Back it up.
6. **Health check:** `GET /api/health` reports version and whether demo mode is active.
7. **Cloud one-click Docker deploy (automatic HTTPS):**
   - **Render:** Push to GitHub → **New → Blueprint** using `render.yaml`, then change `MERIBAARI_TEACHER_PIN` in Environment.
   - **Railway / Fly.io:** Point to the repo's `Dockerfile` (automatically binds `${PORT:-8000}`), set `MERIBAARI_TEACHER_PIN` and `MERIBAARI_COOKIE_SECURE=1`, and mount a persistent volume at `/data`.
   - **Hugging Face Spaces (Docker):** Create a Docker Space, push the repo, set `app_port: 8000` in Space metadata (or let HF pass `PORT=7860`), and add `MERIBAARI_TEACHER_PIN` as a Space secret. Use a T4 GPU Space + `ML=1` build arg + `MERIBAARI_ASR=whisper` for real recognition.
