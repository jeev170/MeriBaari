"""Signed session tokens and a small login rate limiter."""
from __future__ import annotations

import hashlib
import hmac
import time


class Signer:
    def __init__(self, secret: str):
        self._k = secret.encode()

    def sign(self, kind: str, ident: str) -> str:
        msg = f"{kind}:{ident}"
        mac = hmac.new(self._k, msg.encode(), hashlib.sha256).hexdigest()[:40]
        return f"{msg}:{mac}"

    def verify(self, token: str | None, kind: str) -> str | None:
        if not token:
            return None
        parts = token.split(":")
        if len(parts) != 3 or parts[0] != kind:
            return None
        good = hmac.new(self._k, f"{parts[0]}:{parts[1]}".encode(), hashlib.sha256).hexdigest()[:40]
        return parts[1] if hmac.compare_digest(good, parts[2]) else None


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
