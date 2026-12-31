"""MeriBaari API and web app.

Run:   uvicorn app.main:app --host 0.0.0.0 --port 8000
Teacher: /teacher (PIN)     Students: / (personal code)
"""
import asyncio
import csv
import io
import json
import logging
import re
import secrets
import shutil
import time
import uuid
from pathlib import Path
from urllib.parse import quote

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import audio, lessons as L
from .asr import adapter_dir, has_adapter, make_asr
from .config import Settings
from .db import Database
from .security import RateLimiter, Signer
from .trainer import Trainer, _norm_prompt

STATIC = Path(__file__).parent / "static"
CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"  # no 0/O/1/I confusion


def create_app(settings: Settings | None = None, asr=None) -> FastAPI:
    cfg = settings or Settings.from_env()
    cfg.ensure_data_dir()
    if not shutil.which("ffmpeg"):
        logging.getLogger("uvicorn.error").warning(
            "ffmpeg is not on PATH; browser audio recordings require ffmpeg to be converted."
        )
    db = Database(cfg.data_dir / "meribaari.db")
    signer = Signer(cfg.secret_key())
    limiter = RateLimiter()
    engine = asr or make_asr(cfg.asr_mode, cfg.whisper_model, cfg.whisper_language)
    trainer = Trainer(cfg.data_dir, cfg.whisper_model, cfg.whisper_language, engine)

    app = FastAPI(title="MeriBaari", version="1.0.0")

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        resp = await call_next(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        return resp

    subscribers: set[asyncio.Queue] = set()
    student_subscribers: dict[str, set[asyncio.Queue]] = {}
    pending_recognitions: dict[str, dict] = {}  # recognition_id -> {student_id, candidates, personalised, attempts}
    student_attempts: dict[str, int] = {}

    # ---------- helpers ----------
    async def publish(event: str, data: dict) -> None:
        msg = f"event: {event}\ndata: {json.dumps(data)}\n\n"
        for q in list(subscribers):
            q.put_nowait(msg)

    async def publish_student(sid: str, event: str, data: dict) -> None:
        msg = f"event: {event}\ndata: {json.dumps(data)}\n\n"
        for q in list(student_subscribers.get(sid, ())):
            q.put_nowait(msg)

    def new_code() -> str:
        while True:
            c = "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
            if not db.one("SELECT 1 FROM students WHERE code=?", (c,)):
                return c

    DEMO_GUARDIAN_SUFFIX = "(Demo Consent)"
    RECOGNITION_TTL_SECS = 300.0

    def teacher(request: Request) -> str:
        role = signer.verify(request.cookies.get("mb_teacher"), "teacher")
        if role not in ("t", "demo"):
            raise HTTPException(401, "Teacher sign-in required.")
        return role

    def is_demo_student(row: dict | None) -> bool:
        return bool(row and str(row.get("guardian_name") or "").endswith(DEMO_GUARDIAN_SUFFIX))

    def require_student_access(sid: str, role: str) -> dict:
        s = db.one("SELECT * FROM students WHERE id=?", (sid,))
        if not s:
            raise HTTPException(404, "Student not found.")
        if role == "demo" and not is_demo_student(s):
            raise HTTPException(403, "Demo sessions cannot access real student records.")
        return s

    def student(request: Request) -> dict:
        sid = signer.verify(request.cookies.get("mb_student"), "student")
        s = db.one("SELECT * FROM students WHERE id=?", (sid,)) if sid else None
        if not s:
            raise HTTPException(401, "Please sign in with your code.")
        return s

    def set_cookie(resp: Response, name: str, value: str) -> None:
        resp.set_cookie(name, value, httponly=True, samesite="lax", secure=cfg.cookie_secure, max_age=60 * 60 * 12)

    def pub_student(s: dict) -> dict:
        n = db.one("SELECT COUNT(*) c FROM recordings WHERE student_id=?", (s["id"],))["c"]
        return {"id": s["id"], "name": s["name"], "recordings": n, "target": cfg.enrol_target,
                "personalised": has_adapter(cfg.data_dir, s["id"]), "training": trainer.status(s["id"])}

    def hold_row(h: dict) -> dict:
        s = db.one("SELECT name FROM students WHERE id=?", (h["student_id"],))
        return {**h, "student": s["name"] if s else "Student"}

    # ---------- public ----------
    @app.get("/api/health")
    def health():
        return {"status": "ok", "asr": engine.name, "demo": engine.is_demo, "version": app.version}

    @app.get("/api/config")
    def public_config():
        return {"asr": engine.name, "demo": engine.is_demo, "enrol_target": cfg.enrol_target,
                "core_phrases": L.CORE_PHRASES, "ai_lessons": bool(cfg.anthropic_key)}

    # ---------- teacher auth ----------
    class PinReq(BaseModel):
        pin: str

    @app.post("/api/teacher/login")
    def teacher_login(req: PinReq, request: Request):
        ip = request.client.host if request.client else "?"
        if not limiter.allow("t:" + ip):
            raise HTTPException(429, "Too many attempts. Wait a minute and try again.")
        if not secrets.compare_digest(req.pin.strip(), cfg.teacher_pin):
            raise HTTPException(401, "That PIN is not correct.")
        resp = JSONResponse({"ok": True})
        set_cookie(resp, "mb_teacher", signer.sign("teacher", "t"))
        return resp

    @app.post("/api/logout")
    def logout():
        resp = JSONResponse({"ok": True})
        resp.delete_cookie("mb_teacher")
        resp.delete_cookie("mb_student")
        return resp

    # ---------- teacher: students ----------
    class NewStudent(BaseModel):
        name: str = Field(min_length=1, max_length=60)
        guardian_name: str = Field(min_length=1, max_length=80)
        consent: bool

    @app.post("/api/students")
    def create_student(req: NewStudent, role: str = Depends(teacher)):
        if not req.consent:
            raise HTTPException(400, "Consent from the student or guardian is required before recording voice.")
        sid, code, now = uuid.uuid4().hex[:10], new_code(), db.now()
        guardian = req.guardian_name.strip()
        if role == "demo" and not guardian.endswith(DEMO_GUARDIAN_SUFFIX):
            guardian = f"{guardian} {DEMO_GUARDIAN_SUFFIX}"
        db.run("INSERT INTO students VALUES(?,?,?,?,?,?)",
               (sid, req.name.strip(), code, guardian, now, now))
        return {"id": sid, "name": req.name.strip(), "code": code}

    @app.get("/api/students")
    def list_students(role: str = Depends(teacher)):
        rows = db.all("SELECT * FROM students ORDER BY created")
        out = []
        for s in rows:
            if role == "demo" and not is_demo_student(s):
                continue
            p = pub_student(s)
            a = db.one("SELECT COUNT(*) n, AVG(attempts) at, AVG(seconds) sec FROM answers WHERE student_id=?", (s["id"],))
            out.append({**p, "code": s["code"], "guardian_name": s["guardian_name"], "consent_at": s["consent_at"],
                        "answers": a["n"], "avg_attempts": round(a["at"], 2) if a["at"] else None,
                        "avg_seconds": round(a["sec"], 1) if a["sec"] else None})
        return out

    @app.delete("/api/students/{sid}")
    async def delete_student(sid: str, role: str = Depends(teacher)):
        """Delete everything held about a student: recordings, answers, personal model."""
        require_student_access(sid, role)
        open_holds = [hold_row(h) for h in db.all("SELECT * FROM holds WHERE student_id=? AND status!='done'", (sid,))]
        # Cancel any active training thread first and verify termination before erasing files.
        if not trainer.cancel_and_cleanup(sid):
            raise HTTPException(409, "Training is still stopping; please retry deletion in a moment.")
        engine.evict_adapter(sid)
        for rid, rec in list(pending_recognitions.items()):
            if rec.get("student_id") == sid:
                pending_recognitions.pop(rid, None)
        student_attempts.pop(sid, None)
        for r in db.all("SELECT path FROM recordings WHERE student_id=?", (sid,)):
            Path(r["path"]).unlink(missing_ok=True)
        rec_dir = cfg.data_dir / "recordings" / sid
        adir = adapter_dir(cfg.data_dir, sid)
        tmp_dir = adir.with_name(adir.name + ".tmp")
        for p in (rec_dir, adir, tmp_dir):
            if p.exists():
                shutil.rmtree(p)
        if rec_dir.exists() or adir.exists() or tmp_dir.exists():
            raise HTTPException(500, "Could not verify complete erasure of student files.")
        for t in ("recordings", "answers", "holds"):
            db.run(f"DELETE FROM {t} WHERE student_id=?", (sid,))
        db.run("DELETE FROM students WHERE id=?", (sid,))
        for h in open_holds:
            done_h = {**h, "status": "done"}
            await publish("hold", done_h)
            await publish_student(sid, "hold", done_h)
        await publish("student_deleted", {"id": sid})
        await publish_student(sid, "session_ended", {"id": sid})
        return {"deleted": True}

    @app.post("/api/students/{sid}/train")
    def train_student(sid: str, role: str = Depends(teacher)):
        require_student_access(sid, role)
        recs = db.all("SELECT * FROM recordings WHERE student_id=?", (sid,))
        if len(recs) < 10:
            raise HTTPException(400, "At least 10 recordings are needed to build a personal model.")
        distinct_prompts = {_norm_prompt(r["prompt"]) for r in recs if _norm_prompt(r["prompt"])}
        if len(distinct_prompts) < 4:
            raise HTTPException(400, "At least 4 distinct sentences are needed so the model can be validated before deployment.")
        job = trainer.start(sid, recs)
        return {"state": job.state, "message": job.message}

    @app.get("/api/students/{sid}/export")
    def export_student(sid: str, role: str = Depends(teacher)):
        s = require_student_access(sid, role)
        def safe_csv_cell(val) -> str:
            sval = str(val)
            return ("'" + sval) if sval and sval[0] in ("=", "+", "-", "@", "\t", "\r") else sval

        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["time", "question", "confirmed_answer", "attempts", "seconds", "personalised_model"])
        for a in db.all("SELECT * FROM answers WHERE student_id=? ORDER BY created", (sid,)):
            w.writerow([time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(a["created"])),
                        safe_csv_cell(a["question"]), safe_csv_cell(a["text"]),
                        a["attempts"], a["seconds"], bool(a["personalised"])])
        safe = re.sub(r"[^A-Za-z0-9_-]+", "_", s["name"]).strip("_") or "student"
        utf8_name = quote(f"{s['name']}_answers.csv", safe="")
        disp = f'attachment; filename="{safe}_answers.csv"; filename*=UTF-8\'\'{utf8_name}'
        return Response(buf.getvalue(), media_type="text/csv",
                        headers={"Content-Disposition": disp})

    # ---------- teacher: lessons ----------
    class NewLesson(BaseModel):
        title: str = Field(min_length=1, max_length=120)
        text: str = Field(min_length=20, max_length=20000)
        questions: list[dict] | None = None

    @app.post("/api/lessons", dependencies=[Depends(teacher)])
    def create_lesson(req: NewLesson):
        les = L.build_lesson(req.title, req.text, req.questions, cfg.anthropic_key, cfg.llm_model)
        db.run("INSERT INTO lessons VALUES(?,?,?,?,?,?)",
               (les["id"], les["title"], les["text"], json.dumps(les["sentences"]), json.dumps(les["questions"]), db.now()))
        return les

    def builtin_lesson() -> dict:
        b = L.BUILTIN
        return {"id": "builtin", "title": b["title"], "text": b["text"],
                "sentences": L.extract_sentences(b["text"]), "questions": b["questions"], "is_sample": True}

    def lesson_out(r: dict) -> dict:
        return {"id": r["id"], "title": r["title"], "text": r["text"],
                "sentences": json.loads(r["sentences"]), "questions": json.loads(r["questions"]), "is_sample": False}

    @app.get("/api/lessons")
    def list_lessons(request: Request):
        # teachers and signed-in students may read lessons
        if not signer.verify(request.cookies.get("mb_teacher"), "teacher"):
            student(request)
        rows = [lesson_out(r) for r in db.all("SELECT * FROM lessons ORDER BY created")]
        rows.append(builtin_lesson())
        return rows

    @app.delete("/api/lessons/{lid}", dependencies=[Depends(teacher)])
    def delete_lesson(lid: str):
        db.run("DELETE FROM lessons WHERE id=?", (lid,))
        return {"deleted": True}

    # ---------- teacher: live class ----------
    @app.get("/api/holds")
    def list_holds(role: str = Depends(teacher)):
        out = []
        for h in db.all("SELECT * FROM holds WHERE status!='done' ORDER BY created"):
            if role == "demo":
                s = db.one("SELECT * FROM students WHERE id=?", (h["student_id"],))
                if not is_demo_student(s):
                    continue
            out.append(hold_row(h))
        return out

    class HoldStatus(BaseModel):
        status: str

    @app.post("/api/holds/{hid}/status")
    async def set_hold(hid: str, req: HoldStatus, role: str = Depends(teacher)):
        if req.status not in ("waiting", "holding", "done"):
            raise HTTPException(400, "Unknown status.")
        h0 = db.one("SELECT * FROM holds WHERE id=?", (hid,))
        if not h0:
            raise HTTPException(404, "Not found.")
        require_student_access(h0["student_id"], role)
        db.run("UPDATE holds SET status=?, updated=? WHERE id=?", (req.status, db.now(), hid))
        h = db.one("SELECT * FROM holds WHERE id=?", (hid,))
        hr = hold_row(h)
        await publish("hold", hr)
        await publish_student(h["student_id"], "hold", hr)
        return hr

    @app.get("/api/answers")
    def recent_answers(limit: int = 30, role: str = Depends(teacher)):
        out = []
        for a in db.all("SELECT * FROM answers ORDER BY created DESC LIMIT ?", (min(limit, 200),)):
            s = db.one("SELECT * FROM students WHERE id=?", (a["student_id"],))
            if role == "demo" and not is_demo_student(s):
                continue
            out.append({**a, "student": s["name"] if s else "Student"})
        return out

    @app.get("/events", dependencies=[Depends(teacher)])
    async def events():
        q: asyncio.Queue = asyncio.Queue()
        subscribers.add(q)

        async def gen():
            try:
                yield "retry: 3000\n\n"
                while True:
                    try:
                        yield await asyncio.wait_for(q.get(), timeout=15)
                    except asyncio.TimeoutError:
                        yield ": keepalive\n\n"
            finally:
                subscribers.discard(q)

        return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})

    # ---------- student ----------
    class CodeReq(BaseModel):
        code: str

    @app.post("/api/student/login")
    def student_login(req: CodeReq, request: Request):
        ip = request.client.host if request.client else "?"
        if not limiter.allow("s:" + ip):
            raise HTTPException(429, "Too many attempts. Wait a minute and try again.")
        s = db.one("SELECT * FROM students WHERE code=?", (req.code.strip().upper(),))
        if not s:
            raise HTTPException(401, "That code was not found. Ask your teacher.")
        resp = JSONResponse(pub_student(s))
        set_cookie(resp, "mb_student", signer.sign("student", s["id"]))
        return resp

    @app.get("/api/student/me")
    def student_me(s: dict = Depends(student)):
        return pub_student(s)

    @app.get("/api/enrol/prompts")
    def enrol_prompts(s: dict = Depends(student)):
        """Next sentences to record: core classroom phrases first, then lesson sentences."""
        done = {r["prompt"] for r in db.all("SELECT prompt FROM recordings WHERE student_id=?", (s["id"],))}
        pool = list(L.CORE_PHRASES)
        for les in list_lessons_for_student():
            pool += les["sentences"]
        seen, todo = set(), []
        for p in pool:
            if p not in done and p not in seen:
                seen.add(p)
                todo.append(p)
        return {"prompts": todo[:12], "recorded": len(done), "target": cfg.enrol_target}

    def list_lessons_for_student() -> list[dict]:
        rows = [lesson_out(r) for r in db.all("SELECT * FROM lessons ORDER BY created")]
        rows.append(builtin_lesson())
        return rows

    async def read_audio(upload: UploadFile) -> bytes:
        data = await upload.read()
        if len(data) > cfg.max_upload_mb * 1024 * 1024:
            raise HTTPException(413, "That recording is too large.")
        try:
            return audio.to_wav16k(data)
        except audio.AudioError as e:
            raise HTTPException(400, str(e))

    @app.post("/api/enrol/record")
    async def enrol_record(prompt: str = Form(...), file: UploadFile = File(...), s: dict = Depends(student)):
        wav = await read_audio(file)
        try:
            secs = audio.check_quality(wav)
        except audio.AudioError as e:
            raise HTTPException(400, str(e))
        rid = uuid.uuid4().hex[:12]
        folder = cfg.data_dir / "recordings" / s["id"]
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{rid}.wav"
        path.write_bytes(wav)
        db.run("INSERT INTO recordings VALUES(?,?,?,?,?,?)", (rid, s["id"], prompt.strip(), str(path), secs, db.now()))
        return pub_student(s) | {"saved": True}

    @app.post("/api/transcribe")
    async def transcribe(file: UploadFile = File(...), hint: str = Form(""), compare: bool = Form(False),
                         question: str | None = Form(None), s: dict = Depends(student)):
        wav = await read_audio(file)
        try:
            audio.check_quality(wav)
        except audio.AudioError as e:
            raise HTTPException(400, str(e))
        adir = adapter_dir(cfg.data_dir, s["id"])
        personal = has_adapter(cfg.data_dir, s["id"])
        try:
            cands = await asyncio.to_thread(engine.transcribe, wav, s["id"], adir, hint, True)
            general = await asyncio.to_thread(engine.transcribe, wav, s["id"], adir, hint, False) if (compare and personal) else None
        except Exception as e:
            raise HTTPException(500, f"Recognition failed: {e}")
        now = time.time()
        for k, v in list(pending_recognitions.items()):
            if now - v.get("created", 0) > RECOGNITION_TTL_SECS:
                pending_recognitions.pop(k, None)
        rec_id = uuid.uuid4().hex[:12]
        q_norm = (question or "").strip() or None
        prev_q, prev_n = student_attempts.get(s["id"], (None, 0))
        att = (prev_n + 1) if prev_q == q_norm else 1
        student_attempts[s["id"]] = (q_norm, att)
        pending_recognitions[rec_id] = {
            "student_id": s["id"],
            "question": q_norm,
            "candidates": {c["text"].strip() for c in cands if c.get("text")},
            "personalised": bool(personal),
            "attempts": att,
            "created": now,
        }
        while len(pending_recognitions) > 512:
            pending_recognitions.pop(next(iter(pending_recognitions)))
        return {"recognition_id": rec_id, "candidates": cands, "personalised": personal, "general": general, "demo": engine.is_demo}

    class HoldReq(BaseModel):
        question: str | None = None

    @app.post("/api/hold")
    async def hold(req: HoldReq, s: dict = Depends(student)):
        cur = db.one("SELECT * FROM holds WHERE student_id=? AND status!='done'", (s["id"],))
        if cur:
            return hold_row(cur)
        hid, now = uuid.uuid4().hex[:10], db.now()
        db.run("INSERT INTO holds VALUES(?,?,?,?,?,?)", (hid, s["id"], req.question, "waiting", now, now))
        h = hold_row(db.one("SELECT * FROM holds WHERE id=?", (hid,)))
        await publish("hold", h)
        return h

    @app.get("/api/hold/mine")
    def my_hold(s: dict = Depends(student)):
        h = db.one("SELECT * FROM holds WHERE student_id=? AND status!='done'", (s["id"],))
        return hold_row(h) if h else {"status": "none"}

    @app.get("/api/student/events")
    async def student_events(s: dict = Depends(student)):
        sid = s["id"]
        q: asyncio.Queue = asyncio.Queue()
        student_subscribers.setdefault(sid, set()).add(q)

        async def gen():
            try:
                yield "retry: 3000\n\n"
                while True:
                    try:
                        yield await asyncio.wait_for(q.get(), timeout=15)
                    except asyncio.TimeoutError:
                        yield ": keepalive\n\n"
            finally:
                bucket = student_subscribers.get(sid)
                if bucket is not None:
                    bucket.discard(q)
                    if not bucket:
                        student_subscribers.pop(sid, None)

        return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})

    class Confirm(BaseModel):
        recognition_id: str = Field(min_length=1, max_length=64)
        text: str = Field(min_length=1, max_length=500)
        question: str | None = None
        attempts: int = Field(1, ge=1, le=50)
        seconds: float | None = None
        personalised: bool = False

    @app.post("/api/confirm")
    async def confirm(req: Confirm, s: dict = Depends(student)):
        """The only path by which an answer is stored: a server-verified candidate the student chose."""
        rec = pending_recognitions.get(req.recognition_id)
        if not rec or rec["student_id"] != s["id"] or (time.time() - rec.get("created", 0) > RECOGNITION_TTL_SECS):
            pending_recognitions.pop(req.recognition_id, None)
            raise HTTPException(400, "Recognition session expired or invalid. Please speak again.")
        req_q = (req.question or "").strip() or None
        if rec.get("question") is not None and req_q != rec["question"]:
            raise HTTPException(400, "This recording belongs to a different question. Please speak again.")
        chosen = req.text.strip()
        if chosen not in rec["candidates"]:
            raise HTTPException(400, "Only a candidate produced from your recording can be confirmed.")
        for k, v in list(pending_recognitions.items()):
            if v.get("student_id") == s["id"]:
                pending_recognitions.pop(k, None)
        attempts = rec["attempts"]
        personalised = rec["personalised"]
        student_attempts.pop(s["id"], None)
        aid, now = uuid.uuid4().hex[:10], db.now()
        db.run("INSERT INTO answers VALUES(?,?,?,?,?,?,?,?)",
               (aid, s["id"], req_q, chosen, attempts, req.seconds, int(personalised), now))
        for h in db.all("SELECT id FROM holds WHERE student_id=? AND status!='done'", (s["id"],)):
            db.run("UPDATE holds SET status='done', updated=? WHERE id=?", (now, h["id"]))
            hr = hold_row(db.one("SELECT * FROM holds WHERE id=?", (h["id"],)))
            await publish("hold", hr)
            await publish_student(s["id"], "hold", hr)
        await publish("answer", {"id": aid, "student": s["name"], "question": req_q, "text": chosen,
                                 "attempts": attempts, "seconds": req.seconds, "created": now})
        return {"id": aid}

    @app.post("/api/demo/bootstrap")
    def demo_bootstrap():
        """One-click isolated demo session for judges (demo mode only; disabled in real Whisper mode)."""
        if not engine.is_demo:
            raise HTTPException(403, "Interactive demo sandbox is only available in demo mode.")
        s = db.one("SELECT * FROM students WHERE name=? AND guardian_name LIKE ?", ("Asha", f"%{DEMO_GUARDIAN_SUFFIX}"))
        if not s:
            sid, code, now = uuid.uuid4().hex[:10], new_code(), db.now()
            db.run("INSERT INTO students VALUES(?,?,?,?,?,?)", (sid, "Asha", code, f"Kavita {DEMO_GUARDIAN_SUFFIX}", now, now))
            s = db.one("SELECT * FROM students WHERE id=?", (sid,))
        resp = JSONResponse({"ok": True, "student": pub_student(s), "code": s["code"]})
        # Scoped 'demo' teacher cookie: cannot view, export, train, or delete real student records.
        set_cookie(resp, "mb_teacher", signer.sign("teacher", "demo"))
        set_cookie(resp, "mb_student", signer.sign("student", s["id"]))
        return resp

    # ---------- pages ----------
    @app.get("/")
    def student_page():
        return FileResponse(STATIC / "student.html")

    @app.get("/teacher")
    def teacher_page():
        return FileResponse(STATIC / "teacher.html")

    @app.get("/demo")
    def demo_page():
        if not engine.is_demo:
            raise HTTPException(403, "Interactive demo sandbox is only available in demo mode.")
        return FileResponse(STATIC / "demo.html")

    @app.get("/favicon.ico", status_code=204)
    def favicon():
        return Response(status_code=204)

    graphs_dir = Path(__file__).resolve().parent.parent / "results" / "graphs"
    if graphs_dir.is_dir():
        app.mount("/results/graphs", StaticFiles(directory=graphs_dir), name="graphs")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    app.state.cfg, app.state.db, app.state.engine, app.state.trainer = cfg, db, engine, trainer
    return app


app = create_app()
