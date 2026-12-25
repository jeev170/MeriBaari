"""Audio handling: browser recordings -> 16 kHz mono WAV, plus a basic quality check."""
from __future__ import annotations

import array
import io
import os
import shutil
import subprocess
import tempfile
import wave


class AudioError(Exception):
    """Message is safe to show to the student."""


def is_wav(b: bytes) -> bool:
    return b[:4] == b"RIFF" and b[8:12] == b"WAVE"


def to_wav16k(data: bytes) -> bytes:
    """Convert any browser recording (webm/ogg/mp4/wav) to 16 kHz mono 16-bit WAV."""
    if not data:
        raise AudioError("No audio was received. Please try again.")
    if shutil.which("ffmpeg"):
        # Write to a real file (not a pipe) so the WAV header carries the true length.
        with tempfile.TemporaryDirectory() as d:
            src, dst = os.path.join(d, "in"), os.path.join(d, "out.wav")
            with open(src, "wb") as f:
                f.write(data)
            p = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-ac", "1", "-ar", "16000",
                                "-map_metadata", "-1", "-c:a", "pcm_s16le", dst], capture_output=True, timeout=60)
            if p.returncode == 0 and os.path.exists(dst):
                out = open(dst, "rb").read()
                if is_wav(out):
                    return out
        raise AudioError("That recording could not be read. Please try again.")
    if is_wav(data):  # no ffmpeg: accept 16 kHz mono 16-bit WAV only
        try:
            with wave.open(io.BytesIO(data)) as w:
                if w.getframerate() == 16000 and w.getnchannels() == 1 and w.getsampwidth() == 2:
                    return data
        except (wave.Error, EOFError):
            pass
    raise AudioError("The server needs ffmpeg to read this recording.")


def wav_stats(wav: bytes) -> tuple[float, float]:
    """Return (duration_seconds, rms_level 0..1)."""
    with wave.open(io.BytesIO(wav)) as w:
        frames, rate, width = w.getnframes(), w.getframerate(), w.getsampwidth()
        raw = w.readframes(frames)
    if width != 2 or frames == 0:
        return frames / max(rate, 1), 0.0
    samples = array.array("h")
    samples.frombytes(raw)
    rms = (sum(s * s for s in samples) / len(samples)) ** 0.5 / 32768.0
    return frames / rate, rms


def check_quality(wav: bytes, min_seconds: float = 0.4, min_rms: float = 0.002) -> float:
    """Reject empty or silent recordings with a friendly message. Returns duration."""
    secs, rms = wav_stats(wav)
    if secs < min_seconds:
        raise AudioError("That was very short. Tap Speak, say your answer, then tap again.")
    if rms < min_rms:
        raise AudioError("I could not hear anything. Please check the microphone and try again.")
    return secs
