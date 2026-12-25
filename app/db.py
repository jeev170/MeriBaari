"""SQLite storage. One small file, no server to run."""
from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS students(
  id TEXT PRIMARY KEY, name TEXT NOT NULL, code TEXT UNIQUE NOT NULL,
  guardian_name TEXT NOT NULL, consent_at REAL NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS recordings(
  id TEXT PRIMARY KEY, student_id TEXT NOT NULL, prompt TEXT NOT NULL,
  path TEXT NOT NULL, seconds REAL, created REAL NOT NULL);
CREATE INDEX IF NOT EXISTS rec_student ON recordings(student_id);
CREATE TABLE IF NOT EXISTS lessons(
  id TEXT PRIMARY KEY, title TEXT NOT NULL, text TEXT NOT NULL,
  sentences TEXT NOT NULL, questions TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS holds(
  id TEXT PRIMARY KEY, student_id TEXT NOT NULL, question TEXT,
  status TEXT NOT NULL, created REAL NOT NULL, updated REAL NOT NULL);
CREATE TABLE IF NOT EXISTS answers(
  id TEXT PRIMARY KEY, student_id TEXT NOT NULL, question TEXT, text TEXT NOT NULL,
  attempts INTEGER NOT NULL, seconds REAL, personalised INTEGER NOT NULL DEFAULT 0,
  created REAL NOT NULL);
CREATE INDEX IF NOT EXISTS ans_student ON answers(student_id);
"""


class Database:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self._c = sqlite3.connect(str(path), check_same_thread=False)
        self._c.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        with self._lock:
            self._c.executescript(SCHEMA)
            self._c.commit()

    def run(self, sql: str, args: tuple = ()) -> None:
        with self._lock:
            self._c.execute(sql, args)
            self._c.commit()

    def all(self, sql: str, args: tuple = ()) -> list[dict]:
        with self._lock:
            return [dict(r) for r in self._c.execute(sql, args).fetchall()]

    def one(self, sql: str, args: tuple = ()) -> dict | None:
        with self._lock:
            r = self._c.execute(sql, args).fetchone()
            return dict(r) if r else None

    @staticmethod
    def now() -> float:
        return time.time()
