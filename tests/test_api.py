import json
from conftest import make_wav


def wavfile(secs=1.0, amp=0.3):
    return {"file": ("a.wav", make_wav(secs, amp=amp), "audio/wav")}


def test_health_reports_demo(client):
    h = client.get("/api/health").json()
    assert h["status"] == "ok" and h["demo"] is True


def test_teacher_endpoints_require_login(client):
    for path in ["/api/students", "/api/holds", "/api/answers"]:
        assert client.get(path).status_code == 401


def test_teacher_wrong_pin_and_rate_limit(client):
    assert client.post("/api/teacher/login", json={"pin": "000000"}).status_code == 401
    codes = [client.post("/api/teacher/login", json={"pin": "bad"}).status_code for _ in range(12)]
    assert 429 in codes


def test_consent_required(teacher):
    r = teacher.post("/api/students", json={"name": "A", "guardian_name": "G", "consent": False})
    assert r.status_code == 400


def test_student_login_and_bad_code(teacher, client):
    s = teacher.post("/api/students", json={"name": "Ravi", "guardian_name": "G", "consent": True}).json()
    assert len(s["code"]) == 6
    from fastapi.testclient import TestClient
    c = TestClient(teacher.app)
    assert c.post("/api/student/login", json={"code": "ZZZZZZ"}).status_code == 401
    assert c.get("/api/student/me").status_code == 401
    assert c.post("/api/student/login", json={"code": s["code"].lower()}).status_code == 200
    assert c.get("/api/student/me").json()["name"] == "Ravi"


def test_student_cannot_use_teacher_endpoints(student_client):
    c, _ = student_client
    assert c.get("/api/students").status_code == 401
    assert c.delete("/api/students/abc").status_code == 401


def test_forged_cookie_rejected(client):
    client.cookies.set("mb_student", "student:abc:deadbeef")
    assert client.get("/api/student/me").status_code == 401


def test_enrol_flow_saves_recording(student_client):
    c, _ = student_client
    p = c.get("/api/enrol/prompts").json()
    assert p["prompts"][0] == "I know the answer."
    r = c.post("/api/enrol/record", data={"prompt": p["prompts"][0]}, files=wavfile())
    assert r.status_code == 200 and r.json()["recordings"] == 1
    assert c.get("/api/enrol/prompts").json()["prompts"][0] != p["prompts"][0]


def test_silent_and_short_audio_rejected(student_client):
    c, _ = student_client
    assert c.post("/api/enrol/record", data={"prompt": "x"}, files=wavfile(1.0, amp=0.0)).status_code == 400
    assert c.post("/api/enrol/record", data={"prompt": "x"}, files=wavfile(0.1)).status_code == 400
    assert c.post("/api/enrol/record", data={"prompt": "x"}, files={"file": ("a.wav", b"", "audio/wav")}).status_code == 400


def test_oversize_upload_rejected(student_client):
    c, _ = student_client
    big = {"file": ("a.wav", make_wav(40.0), "audio/wav")}
    assert c.post("/api/enrol/record", data={"prompt": "x"}, files=big).status_code == 413


def test_transcribe_returns_candidates_and_flags_demo(student_client):
    c, _ = student_client
    r = c.post("/api/transcribe", data={"hint": "The roots absorb water."}, files=wavfile()).json()
    assert r["demo"] is True and r["personalised"] is False and len(r["candidates"]) >= 2


def _speak_and_confirm(c, hint, question=None, seconds=1.0):
    tr = c.post("/api/transcribe", data={"hint": hint, "question": question or ""}, files=wavfile()).json()
    chosen = tr["candidates"][0]["text"]
    return c.post("/api/confirm", json={
        "recognition_id": tr["recognition_id"],
        "text": chosen,
        "question": question,
        "seconds": seconds,
    })


def test_hold_flow_and_confirm_only_stores_chosen_text(student_client, teacher):
    c, _ = student_client
    h = c.post("/api/hold", json={"question": "Q?"}).json()
    assert h["status"] == "waiting" and h["student"] == "Asha"
    assert c.post("/api/hold", json={}).json()["id"] == h["id"]          # one active hold
    assert [x["id"] for x in teacher.get("/api/holds").json()] == [h["id"]]
    assert teacher.post(f"/api/holds/{h['id']}/status", json={"status": "holding"}).json()["status"] == "holding"
    assert _speak_and_confirm(c, "Roots absorb water", question="Q?", seconds=9.5).status_code == 200
    assert teacher.get("/api/holds").json() == []                         # hold closed by confirming
    ans = teacher.get("/api/answers").json()
    assert ans[0]["text"] == "Roots absorb water" and ans[0]["student"] == "Asha"


def test_confirm_validation_and_server_side_enforcement(student_client, teacher):
    c, _ = student_client
    assert c.post("/api/confirm", json={"recognition_id": "abc", "text": ""}).status_code == 422
    assert c.post("/api/confirm", json={"recognition_id": "abc", "text": "x", "attempts": 0}).status_code == 422
    # Forged / non-existent recognition_id rejected
    assert c.post("/api/confirm", json={"recognition_id": "forged123", "text": "arbitrary"}).status_code == 400
    # Real transcribe -> forged text not in candidates rejected; valid candidate succeeds once; replay rejected
    tr = c.post("/api/transcribe", data={"hint": "Plants need light"}, files=wavfile()).json()
    rid = tr["recognition_id"]
    assert c.post("/api/confirm", json={"recognition_id": rid, "text": "AI invented answer"}).status_code == 400
    # Even if client lies about personalised=True, server stores actual personalised=False
    assert c.post("/api/confirm", json={"recognition_id": rid, "text": tr["candidates"][0]["text"], "personalised": True}).status_code == 200
    assert teacher.get("/api/answers").json()[0]["personalised"] == 0
    # One-time recognition_id cannot be replayed
    assert c.post("/api/confirm", json={"recognition_id": rid, "text": tr["candidates"][0]["text"]}).status_code == 400


def test_train_needs_recordings_and_demo_refuses(student_client, teacher):
    c, s = student_client
    assert teacher.post(f"/api/students/{s['id']}/train").status_code == 400
    for i in range(10):
        assert c.post("/api/enrol/record", data={"prompt": f"p{i}"}, files=wavfile()).status_code == 200
    r = teacher.post(f"/api/students/{s['id']}/train").json()
    assert r["state"] == "failed" and "real recognition" in r["message"]


def test_delete_student_removes_everything(student_client, teacher, cfg):
    c, s = student_client
    c.post("/api/enrol/record", data={"prompt": "p"}, files=wavfile())
    assert _speak_and_confirm(c, "hello").status_code == 200
    folder = cfg.data_dir / "recordings" / s["id"]
    assert folder.exists() and any(folder.iterdir())
    assert teacher.delete(f"/api/students/{s['id']}").json()["deleted"] is True
    assert not folder.exists()
    assert teacher.get("/api/students").json() == []
    assert teacher.get("/api/answers").json() == []
    assert c.get("/api/student/me").status_code == 401


def test_export_csv(student_client, teacher):
    c, s = student_client
    assert _speak_and_confirm(c, "my answer").status_code == 200
    r = teacher.get(f"/api/students/{s['id']}/export")
    assert r.status_code == 200 and "my answer" in r.text and r.headers["content-type"].startswith("text/csv")


def test_lessons_builtin_create_and_delete(teacher, student_client):
    assert teacher.get("/api/lessons").json()[0]["id"] == "builtin"
    les = teacher.post("/api/lessons", json={"title": "Water cycle", "text": "Water evaporates from the sea. It rises and forms clouds. Rain falls and fills rivers again."}).json()
    assert les["sentences"] and les["generated_by"] == "rule-based"
    c, _ = student_client
    assert any(l["id"] == les["id"] for l in c.get("/api/lessons").json())
    teacher.delete(f"/api/lessons/{les['id']}")
    assert teacher.get("/api/lessons").json()[0]["id"] == "builtin"


def test_pages_served(client):
    for p in ["/", "/teacher", "/static/student.js", "/static/teacher.js", "/static/common.js", "/static/style.css"]:
        assert client.get(p).status_code == 200


def test_favicon_returns_204(client):
    assert client.get("/favicon.ico").status_code == 204


def test_student_events_requires_student_auth(client):
    assert client.get("/api/student/events").status_code == 401


def test_demo_bootstrap_works_in_demo_and_blocked_in_real_mode(client, cfg):
    assert client.get("/demo").status_code == 200
    r = client.post("/api/demo/bootstrap")
    assert r.status_code == 200 and r.json()["ok"] is True
    assert client.get("/api/student/me").status_code == 200
    assert client.get("/api/students").status_code == 200
    # In non-demo mode, bootstrap must be refused with 403
    from fastapi.testclient import TestClient
    from app.main import create_app
    class FakeRealASR:
        name = "real"
        is_demo = False
    real_client = TestClient(create_app(cfg, asr=FakeRealASR()))
    assert real_client.get("/demo").status_code == 403
    assert real_client.post("/api/demo/bootstrap").status_code == 403


def test_delete_student_clears_open_holds_and_answers(student_client, teacher):
    c, s = student_client
    assert _speak_and_confirm(c, "Chlorophyll").status_code == 200
    assert c.post("/api/hold", json={"question": "Next?"}).status_code == 200
    assert len(teacher.get("/api/holds").json()) == 1
    assert len(teacher.get("/api/answers").json()) == 1
    assert teacher.delete(f"/api/students/{s['id']}").json()["deleted"] is True
    assert teacher.get("/api/holds").json() == []
    assert teacher.get("/api/answers").json() == []


def test_train_unknown_student_returns_404(teacher):
    r = teacher.post("/api/students/unknown123/train")
    assert r.status_code == 404 and "Student not found" in r.json()["detail"]


def test_export_csv_sanitises_filename(teacher):
    s = teacher.post("/api/students", json={"name": 'Asha "Test"; /bad', "guardian_name": "G", "consent": True}).json()
    r = teacher.get(f"/api/students/{s['id']}/export")
    assert r.status_code == 200
    disp = r.headers["content-disposition"]
    assert 'filename="Asha_Test_bad_answers.csv"' in disp
    assert "filename*=UTF-8''" in disp
    assert "%22" in disp and "%3B" in disp and "%2F" in disp


def test_custom_lesson_keeps_builtin_and_preserves_questions(teacher, student_client):
    qs = [{"text": "Which planet is red?", "expected": "Mars is the red planet."}]
    les = teacher.post("/api/lessons", json={
        "title": "Solar System",
        "text": "The Sun is a bright star. Eight planets orbit the Sun. Mars is known as the red planet.",
        "questions": qs,
    }).json()
    assert les["questions"] == qs
    c, _ = student_client
    lessons = c.get("/api/lessons").json()
    assert len(lessons) == 2
    assert lessons[0]["id"] == les["id"] and lessons[0]["questions"] == qs and lessons[0]["is_sample"] is False
    assert lessons[-1]["id"] == "builtin" and lessons[-1]["is_sample"] is True


def test_security_headers_and_csv_formula_guard(teacher, student_client):
    c, s = student_client
    h = teacher.get("/api/health")
    assert h.headers.get("x-content-type-options") == "nosniff"
    assert h.headers.get("x-frame-options") == "SAMEORIGIN"
    assert h.headers.get("referrer-policy") == "no-referrer"

    assert _speak_and_confirm(c, "=CMD|'/C calc'!A0", question="+Q").status_code == 200
    csv_text = teacher.get(f"/api/students/{s['id']}/export").text
    assert "'+Q" in csv_text and "'=CMD|'/C calc'!A0" in csv_text


def test_demo_session_is_isolated_from_real_students(teacher, cfg):
    """A demo-bootstrapped teacher session must never view, export, train, or delete real students."""
    real_s = teacher.post("/api/students", json={"name": "RealLearner", "guardian_name": "Parent", "consent": True}).json()
    from fastapi.testclient import TestClient
    demo_c = TestClient(teacher.app)
    assert demo_c.post("/api/demo/bootstrap").status_code == 200
    names = [x["name"] for x in demo_c.get("/api/students").json()]
    assert "RealLearner" not in names and "Asha" in names
    assert demo_c.get(f"/api/students/{real_s['id']}/export").status_code == 403
    assert demo_c.post(f"/api/students/{real_s['id']}/train").status_code == 403
    assert demo_c.delete(f"/api/students/{real_s['id']}").status_code == 403
    # Real teacher still owns RealLearner untouched
    assert any(x["id"] == real_s["id"] for x in teacher.get("/api/students").json())


def test_train_rejects_fewer_than_4_distinct_prompts(student_client, teacher):
    """Recording the same sentence 10 times must not bypass validation-gated training."""
    c, s = student_client
    for _ in range(10):
        assert c.post("/api/enrol/record", data={"prompt": "Same sentence repeated."}, files=wavfile()).status_code == 200
    r = teacher.post(f"/api/students/{s['id']}/train")
    assert r.status_code == 400 and "distinct sentences" in r.json()["detail"]


def test_recognition_question_binding_and_invalidation(student_client):
    """Recognitions are bound to their question, and confirming one invalidates older pending attempts."""
    c, _ = student_client
    r1 = c.post("/api/transcribe", data={"hint": "Answer one", "question": "Q1"}, files=wavfile()).json()
    r2 = c.post("/api/transcribe", data={"hint": "Answer two", "question": "Q1"}, files=wavfile()).json()
    # Wrong question rejected
    assert c.post("/api/confirm", json={
        "recognition_id": r2["recognition_id"], "text": r2["candidates"][0]["text"], "question": "Q2"
    }).status_code == 400
    # Correct question succeeds
    assert c.post("/api/confirm", json={
        "recognition_id": r2["recognition_id"], "text": r2["candidates"][0]["text"], "question": "Q1"
    }).status_code == 200
    # Older r1 is now invalidated too
    assert c.post("/api/confirm", json={
        "recognition_id": r1["recognition_id"], "text": r1["candidates"][0]["text"], "question": "Q1"
    }).status_code == 400
