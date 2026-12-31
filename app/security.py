"""Signed session tokens and a small login rate limiter."""
from __future__ import annotations

import secrets
import threading
import hashlib
import hmac
import time


class Signer:
    def __init__(self, secret: str):
        self._k = secret.encode()

        self._sessions = {}
        self._lock = threading.Lock()

    def sign(self, kind: str, ident: str) -> str:
        nonce = secrets.token_hex(24)
        token = hmac.new(self._k, nonce.encode(), hashlib.sha256).hexdigest()
        now = time.monotonic()
        with self._lock:
            self._sessions = {k: v for k, v in self._sessions.items() if v[2] > now}
            self._sessions[token] = (kind, ident, now + 43200)
        return token

    def revoke(self, token):
        with self._lock:
            self._sessions.pop(token, None)

    def verify(self, token: str | None, kind: str) -> str | None:
        with self._lock:
            entry = self._sessions.get(token)
            if entry and entry[0] == kind and entry[2] > time.monotonic():
                return entry[1]
        return None


class RateLimiter:
    """Max `limit` attempts per `window` seconds per key (e.g. client IP)."""

    def __init__(self, limit: int = 8, window: int = 60):
        self.limit, self.window, self._hits = limit, window, {}

    def allow(self, key: str) -> bool:
        now = time.time()
        hits = [t for t in self._hits.get(key, []) if now - t < self.window]
        if len(hits) >= self.limit:
            self._hits[key] = hits
            return False
        hits.append(now)
        self._hits[key] = hits
        return True
