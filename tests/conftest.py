import io, math, struct, wave
import pytest
from fastapi.testclient import TestClient
from app.config import Settings
from app.main import create_app


def make_wav(seconds=1.0, freq=440, amp=0.3, rate=16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        n = int(seconds * rate)
        w.writeframes(b"".join(struct.pack("<h", int(amp * 32767 * math.sin(2 * math.pi * freq * i / rate))) for i in range(n)))
    return buf.getvalue()


@pytest.fixture()
def cfg(tmp_path):
    return Settings(data_dir=tmp_path, teacher_pin="123456", pin_was_generated=False, asr_mode="demo",
                    whisper_model="x", whisper_language="en", anthropic_key="", llm_model="x",
                    cookie_secure=False, max_upload_mb=1, enrol_target=40)


@pytest.fixture()
def client(cfg):
    return TestClient(create_app(cfg))


@pytest.fixture()
def teacher(client):
    assert client.post("/api/teacher/login", json={"pin": "123456"}).status_code == 200
    return client


@pytest.fixture()
def student_client(cfg, teacher):
    s = teacher.post("/api/students", json={"name": "Asha", "guardian_name": "Parent", "consent": True}).json()
    c = TestClient(teacher.app)
    assert c.post("/api/student/login", json={"code": s["code"]}).status_code == 200
    return c, s
