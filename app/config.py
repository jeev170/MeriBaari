"""Runtime configuration, read from environment variables (see .env.example)."""
from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Settings:
    data_dir: Path
    teacher_pin: str
    pin_was_generated: bool
    asr_mode: str  # "demo" (scripted, NOT real recognition) or "whisper"
    whisper_model: str
    whisper_language: str
    anthropic_key: str
    llm_model: str
    cookie_secure: bool
    max_upload_mb: int
    enrol_target: int  # recordings wanted per student for a first adapter

    @classmethod
    def from_env(cls) -> "Settings":
        pin = os.environ.get("MERIBAARI_TEACHER_PIN", "").strip()
        generated = False
        if not pin:
            pin, generated = f"{secrets.randbelow(10**6):06d}", True
        return cls(
            data_dir=Path(os.environ.get("MERIBAARI_DATA", "data")).resolve(),
            teacher_pin=pin,
            pin_was_generated=generated,
            asr_mode=os.environ.get("MERIBAARI_ASR", "demo").lower(),
            whisper_model=os.environ.get("MERIBAARI_WHISPER_MODEL", "openai/whisper-base.en"),
            whisper_language=os.environ.get("MERIBAARI_LANGUAGE", "en"),
            anthropic_key=os.environ.get("ANTHROPIC_API_KEY", "").strip(),
            llm_model=os.environ.get("MERIBAARI_LLM_MODEL", "claude-sonnet-4-5"),
            cookie_secure=os.environ.get("MERIBAARI_COOKIE_SECURE", "0") == "1",
            max_upload_mb=int(os.environ.get("MERIBAARI_MAX_UPLOAD_MB", "25")),
            enrol_target=int(os.environ.get("MERIBAARI_ENROL_TARGET", "40")),
        )

    def ensure_data_dir(self) -> Path:
        """Create the data directory or fail with a clear, actionable message."""
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            raise SystemExit(
                f"Cannot create data directory '{self.data_dir}': {e}. "
                "Check MERIBAARI_DATA (leave it unset in Docker so /data is used) and directory permissions."
            ) from None
        return self.data_dir

    def secret_key(self) -> str:
        """Signing key persisted in the data dir so sessions survive restarts."""
        p = self.data_dir / "secret.key"
        if not p.exists():
            self.ensure_data_dir()
            p.write_text(secrets.token_hex(32))
            try:
                p.chmod(0o600)
            except OSError:
                pass
        return p.read_text().strip()
