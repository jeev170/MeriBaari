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


def test_whisper_adapter_lru_and_eviction(monkeypatch, tmp_path):
    """Verify bounded LRU adapter hot-swapping and thread-safe RAM eviction without loading PyTorch."""
    import sys
    import threading
    import types
    from collections import OrderedDict
    from app.asr import DemoASR, WhisperASR

    assert DemoASR().evict_adapter("s1") is False

    class FakePeft:
        def __init__(self, base, first_id):
            self.base = base
            self.peft_config = {first_id: {}}
            self.active = first_id

        @classmethod
        def from_pretrained(cls, base, path, adapter_name):
            return cls(base, adapter_name)

        def eval(self):
            return self

        def load_adapter(self, path, adapter_name):
            self.peft_config[adapter_name] = {}

        def set_adapter(self, adapter_name):
            assert adapter_name in self.peft_config
            self.active = adapter_name

        def delete_adapter(self, adapter_name):
            self.peft_config.pop(adapter_name, None)

        def unload(self):
            self.peft_config.clear()
            return self.base

    fake_peft_mod = types.SimpleNamespace(PeftModel=FakePeft)
    monkeypatch.setitem(sys.modules, "peft", fake_peft_mod)

    asr = object.__new__(WhisperASR)
    asr.base = "base-model"
    asr.peft = None
    asr.max_loaded_adapters = 2
    asr._adapter_lru = OrderedDict()
    asr.lock = threading.Lock()

    # Load s1, s2 -> both fit in cap=2; touch s1 so s2 becomes LRU; load s3 -> s2 is evicted
    asr._adapter_model("s1", tmp_path / "s1")
    asr._adapter_model("s2", tmp_path / "s2")
    asr._adapter_model("s1", tmp_path / "s1")
    asr._adapter_model("s3", tmp_path / "s3")
    assert set(asr.peft.peft_config.keys()) == {"s1", "s3"}
    assert asr.peft.active == "s3"

    # Explicit eviction on student deletion clears RAM; evicting last adapter unloads cleanly
    assert asr.evict_adapter("s1") is True
    assert set(asr.peft.peft_config.keys()) == {"s3"}
    assert asr.evict_adapter("missing") is False
    assert asr.evict_adapter("s3") is True
    assert asr.peft is None and asr.base == "base-model"


def test_whisper_decode_skips_language_for_english_only_model():
    """English-only .en Whisper models raise ValueError if language/task are passed to generate()."""
    import contextlib
    import types
    from app.asr import WhisperASR

    calls = []

    class FakeModel:
        def __init__(self, is_multilingual):
            self.generation_config = types.SimpleNamespace(is_multilingual=is_multilingual)

        def generate(self, **kwargs):
            calls.append(kwargs)
            return types.SimpleNamespace(sequences=[[1, 2]], sequences_scores=None)

    class FakeProc:
        def batch_decode(self, seqs, skip_special_tokens=True):
            return ["hello world"]

    fake_torch = types.SimpleNamespace(no_grad=contextlib.nullcontext)

    for model_id, is_multi in [("openai/whisper-base.en", False), ("openai/whisper-base", True)]:
        asr = object.__new__(WhisperASR)
        asr.torch = fake_torch
        asr.language = "en"
        asr.model_id = model_id
        asr.processor = FakeProc()
        asr.base = FakeModel(is_multi)
        res = asr._decode(asr.base, feats="feats")
        assert res == [{"text": "hello world", "confidence": 0.0}]

    assert "language" not in calls[0] and "task" not in calls[0]
    assert calls[0]["no_repeat_ngram_size"] == 3
    assert calls[1]["language"] == "en" and calls[1]["task"] == "transcribe"


def test_prepare_torgo_clean_transcript_filters_xxx():
    """Historical v1 keeps 'xxx' for exact benchmark reproduction; v2 (exclude_xxx=True) filters them."""
    from training.prepare_torgo import clean_transcript

    # Historical v1 protocol
    assert clean_transcript("xxx", exclude_xxx=False) == "xxx"
    # Cleaned v2 protocol
    for bad in ("xxx", "XXX", "  xxx  ", "[sigh] xxx", "[click]", "", "   "):
        assert clean_transcript(bad, exclude_xxx=True) is None
    assert clean_transcript("The box contained three sweaters.", exclude_xxx=True) == "The box contained three sweaters."
    assert clean_transcript("[read] explore", exclude_xxx=True) == "explore"


def test_trainer_prompt_grouped_split_zero_leakage():
    """Repeated prompts must stay together in either train or val (zero prompt overlap)."""
    from app.trainer import _norm_prompt, prompt_grouped_split

    items = [
        {"prompt": "Plants need light."},
        {"prompt": "plants need light!"},
        {"prompt": "Roots absorb water."},
        {"prompt": "Roots absorb water"},
        {"prompt": "Leaves make food."},
        {"prompt": "Stems carry water."},
        {"prompt": "Flowers make seeds."},
        {"prompt": "Sunlight gives energy."},
    ]
    tr, va = prompt_grouped_split(items, val_ratio=0.25, seed=42)
    assert tr and va and len(tr) + len(va) == len(items)
    tr_keys = {_norm_prompt(x["prompt"]) for x in tr}
    va_keys = {_norm_prompt(x["prompt"]) for x in va}
    assert tr_keys.isdisjoint(va_keys)


def test_trainer_cancel_and_cleanup_stops_active_job_and_wipes_tmp(tmp_path):
    """Deleting a student mid-training must cancel the job and erase both adapter and .tmp dirs."""
    import threading
    from app.asr import DemoASR, adapter_dir
    from app.trainer import Trainer, TrainJob

    tr = Trainer(tmp_path, "openai/whisper-base.en", "en", DemoASR())
    sid = "stu123"
    adir = adapter_dir(tmp_path, sid)
    tdir = adir.with_name(adir.name + ".tmp")
    adir.mkdir(parents=True)
    (tdir / "ckpt").mkdir(parents=True)
    (adir / "adapter_config.json").write_text("{}")
    (tdir / "ckpt" / "weights.bin").write_bytes(b"123")

    stopped = threading.Event()
    job = TrainJob(sid, state="running", n_recordings=10)

    def fake_train():
        job.cancelled.wait(timeout=2.0)
        stopped.set()

    t = threading.Thread(target=fake_train, daemon=True)
    job.thread = t
    tr.jobs[sid] = job
    t.start()

    assert tr.cancel_and_cleanup(sid, timeout=2.0) is True
    assert job.cancelled.is_set() and stopped.is_set()
    assert sid not in tr.jobs
    assert not adir.exists() and not tdir.exists()


def test_trainer_cancel_returns_false_if_thread_does_not_stop(tmp_path):
    """cancel_and_cleanup must return False if a stuck thread refuses to stop within timeout."""
    import threading
    from app.asr import DemoASR
    from app.trainer import Trainer, TrainJob

    tr = Trainer(tmp_path, "openai/whisper-base.en", "en", DemoASR())
    release = threading.Event()
    job = TrainJob("stuck", state="running", n_recordings=10)
    t = threading.Thread(target=lambda: release.wait(timeout=2.0), daemon=True)
    job.thread = t
    tr.jobs["stuck"] = job
    t.start()
    try:
        assert tr.cancel_and_cleanup("stuck", timeout=0.05) is False
    finally:
        release.set()
        t.join(timeout=1.0)
