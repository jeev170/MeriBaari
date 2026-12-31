import asyncio
import sqlite3

import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request

from app.security import Signer
from app.trainer import passes_gate
from conftest import make_wav


def sandbox(app):
    client = TestClient(app)
    assert client.post("/api/demo/bootstrap").status_code == 200
    return client


def test_independent_visitors(teacher):
    a, b = sandbox(teacher.app), sandbox(teacher.app)
    sid = a.get("/api/student/me").json()["id"]
    assert b.get("/api/student/me").json()["id"] != sid
    assert b.delete("/api/students/" + sid).status_code == 403
    assert teacher.get("/api/students").json() == []


def test_lesson_boundaries(teacher):
    demo = sandbox(teacher.app)
    data = {"title": "Classroom", "text": "Water evaporates as it gets warmer."}
    lesson = teacher.post("/api/lessons", json=data).json()
    assert lesson["id"] not in {r["id"] for r in demo.get("/api/lessons").json()}
    assert demo.delete("/api/lessons/" + lesson["id"]).status_code == 404
    assert lesson["id"] in {r["id"] for r in teacher.get("/api/lessons").json()}
    assert data["text"] not in demo.get("/api/enrol/prompts").json()["prompts"]


def test_live_events_scoped(student_client, teacher):
    student, _ = student_client
    demo = sandbox(teacher.app)
    routes = {r.path: r.endpoint for r in teacher.app.routes if hasattr(r, "endpoint")}

    async def stream(c, path):
        cookie = "; ".join(f"{k}={v}" for k, v in c.cookies.items())
        request = Request({"type": "http", "headers": [(b"cookie", cookie.encode())]})
        route = next(r for r in teacher.app.routes if r.path == path)
        identity = route.dependant.dependencies[-1].call(request)
        result = await routes[path](request, identity)
        iterator = result.body_iterator
        assert "retry" in await anext(iterator)
        return iterator

    async def run():
        staff = await stream(teacher, "/events")
        visitor = await stream(demo, "/events")
        pupil = await stream(student, "/api/student/events")
        h = student.post("/api/hold", json={"question": "Classroom"}).json()
        demo.post("/api/hold", json={"question": "Sandbox"})
        assert "Classroom" in await asyncio.wait_for(anext(staff), 1)
        assert "Sandbox" in await asyncio.wait_for(anext(visitor), 1)
        teacher.post("/api/holds/" + h["id"] + "/status", json={"status": "holding"})
        assert "holding" in await asyncio.wait_for(anext(pupil), 1)
        for it in (staff, visitor, pupil):
            await it.aclose()

    asyncio.run(run())


def record(c, **data):
    r = c.post("/api/transcribe", data=data, files={"file": ("a.wav", make_wav(), "audio/wav")})
    r.raise_for_status()
    obj = r.json()
    return {"recognition_id": obj["recognition_id"], "text": obj["candidates"][0]["text"]}


def test_cannot_attach_missing_question(student_client):
    c, _ = student_client
    answer = record(c)
    assert c.post("/api/confirm", json=dict(answer, question="Other")).status_code == 400


def test_cannot_close_next_turn(student_client, teacher):
    c, _ = student_client
    h = c.post("/api/hold", json={"question": "Same"}).json()
    answer = record(c, question="Same")
    teacher.post("/api/holds/" + h["id"] + "/status", json={"status": "done"})
    newer = c.post("/api/hold", json={"question": "Same"}).json()
    assert c.post("/api/confirm", json=dict(answer, question="Same")).status_code == 400
    assert c.get("/api/hold/mine").json()["id"] == newer["id"]


def test_session_expiry(monkeypatch):
    signer = Signer("test")
    token = signer.sign("teacher", "t")
    import time
    later = time.monotonic() + 43201
    monkeypatch.setattr(time, "monotonic", lambda: later)
    assert signer.verify(token, "teacher") is None


def test_logout_revokes_cookie(teacher):
    old = teacher.cookies["mb_teacher"]
    teacher.post("/api/logout")
    teacher.cookies.set("mb_teacher", old)
    assert teacher.get("/api/students").status_code == 401


def test_shutdown_closes_db(client):
    with client:
        assert client.get("/api/health").status_code == 200
        db = client.app.state.db
    with pytest.raises(sqlite3.ProgrammingError):
        db.all("SELECT 1")


def test_gate_requires_improvement_over_both_models():
    baselines = [(.6, .4, 1), (.4, .3, 0)]
    assert passes_gate(.8, 1, (.3, .25, 0), baselines)
    for worse in [(.5, .2, 0), (.2, .5, 0), (.2, .2, 1)]:
        assert not passes_gate(.8, 1, worse, baselines)
    assert not passes_gate(float("nan"), 1, (.1, .1, 0), baselines)

def test_expired_demo_cleanup(teacher):
    visitor = sandbox(teacher.app)
    db = teacher.app.state.db
    sid = visitor.get("/api/student/me").json()["id"]
    db.run("UPDATE demo_expiry SET expires=0")
    assert visitor.get("/api/students").status_code == 401
    assert visitor.get("/api/student/me").status_code == 401
    with TestClient(teacher.app):
        import time
        for _ in range(100):
            if not db.one("SELECT 1 FROM students WHERE id=?", (sid,)):
                break
            time.sleep(.01)
        assert not db.one("SELECT 1 FROM students WHERE id=?", (sid,))


def test_write_waiting_on_deletion_rechecks_student(student_client, teacher):
    from fastapi import HTTPException
    _, student = student_client
    routes = {r.path: r for r in teacher.app.routes}
    dependency = routes["/api/enrol/record"].dependant.dependencies[0].call
    db = teacher.app.state.db
    stale = db.one("SELECT * FROM students WHERE id=?", (student["id"],))
    assert teacher.delete("/api/students/" + student["id"]).status_code == 200
    with pytest.raises(HTTPException) as err:
        asyncio.run(anext(dependency(stale)))
    assert err.value.status_code == 404
