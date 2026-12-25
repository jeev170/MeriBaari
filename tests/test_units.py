import io
import shutil
import wave
from pathlib import Path
import pytest
from app import audio, lessons
from app.config import Settings
from app.security import RateLimiter, Signer
from conftest import make_wav


def test_signer_roundtrip_and_tamper():
    s = Signer("k")
    t = s.sign("student", "abc")
    assert s.verify(t, "student") == "abc"
    assert s.verify(t, "teacher") is None
    assert s.verify(t[:-1] + ("0" if t[-1] != "0" else "1"), "student") is None
    assert Signer("other").verify(t, "student") is None
    assert s.verify(None, "student") is None and s.verify("a:b", "student") is None


def test_rate_limiter():
    r = RateLimiter(limit=3, window=60)
    assert [r.allow("ip") for _ in range(4)] == [True, True, True, False]
    assert r.allow("other")


def test_audio_quality():
    assert audio.check_quality(make_wav(1.0)) == pytest.approx(1.0, abs=0.01)
    with pytest.raises(audio.AudioError):
        audio.check_quality(make_wav(1.0, amp=0.0))
    with pytest.raises(audio.AudioError):
        audio.check_quality(make_wav(0.1))


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_to_wav16k_converts_with_ffmpeg():
    out = audio.to_wav16k(make_wav(0.6, rate=44100))
    secs, rms = audio.wav_stats(out)
    assert audio.is_wav(out) and secs == pytest.approx(0.6, abs=0.05) and rms > 0.01
    with wave.open(io.BytesIO(out)) as w:
        assert w.getframerate() == 16000
        assert w.getnchannels() == 1
        assert w.getsampwidth() == 2
    with pytest.raises(audio.AudioError):
        audio.to_wav16k(b"not audio at all")


def test_to_wav16k_without_ffmpeg_validates_format(monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda _: None)
    # 16 kHz mono 16-bit WAV is accepted
    ok_wav = make_wav(0.6, rate=16000)
    assert audio.to_wav16k(ok_wav) == ok_wav
    # 44.1 kHz WAV is rejected when ffmpeg is absent
    with pytest.raises(audio.AudioError, match="ffmpeg"):
        audio.to_wav16k(make_wav(0.6, rate=44100))
    # Non-WAV is rejected when ffmpeg is absent
    with pytest.raises(audio.AudioError, match="ffmpeg"):
        audio.to_wav16k(b"not audio at all")


def test_config_ensure_data_dir_clear_error(tmp_path, monkeypatch):
    cfg = Settings(
        data_dir=tmp_path / "blocked", teacher_pin="123456", pin_was_generated=False, asr_mode="demo",
        whisper_model="x", whisper_language="en", anthropic_key="", llm_model="x",
        cookie_secure=False, max_upload_mb=1, enrol_target=40,
    )
    def deny(*args, **kwargs):
        raise PermissionError("Permission denied")
    monkeypatch.setattr(Path, "mkdir", deny)
    with pytest.raises(SystemExit) as exc:
        cfg.ensure_data_dir()
    assert "MERIBAARI_DATA" in str(exc.value) and "Permission denied" in str(exc.value)


def test_extract_sentences():
    s = lessons.extract_sentences("Plants need light. Hi. Roots absorb water from the soil. Plants need light.")
    assert s == ["Plants need light.", "Roots absorb water from the soil."]


def test_build_lesson_without_key_is_rule_based():
    les = lessons.build_lesson("T", "Plants need light to grow well. Roots absorb water from the soil.", None, "", "m")
    assert les["generated_by"] == "rule-based" and len(les["sentences"]) == 2
