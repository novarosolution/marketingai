"""Simple in-memory rate limiting middleware."""

from __future__ import annotations

import time
from collections import defaultdict
from threading import Lock

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.config import settings


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Per-IP sliding window rate limiter."""

    def __init__(self, app, *, default_limit: int = 120, auth_limit: int = 10):
        super().__init__(app)
        self.default_limit = default_limit
        self.auth_limit = auth_limit
        self._hits: dict[str, list[float]] = defaultdict(list)
        self._lock = Lock()

    def _client_ip(self, request: Request) -> str:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
        if request.client:
            return request.client.host
        return "unknown"

    def _allow(self, key: str, limit: int) -> bool:
        now = time.time()
        window_start = now - 60.0
        with self._lock:
            bucket = self._hits[key]
            self._hits[key] = [t for t in bucket if t > window_start]
            if len(self._hits[key]) >= limit:
                return False
            self._hits[key].append(now)
            return True

    async def dispatch(self, request: Request, call_next) -> Response:
        if not settings.rate_limit_enabled:
            return await call_next(request)

        path = request.url.path
        if path in ("/health", "/health/integrations", "/docs", "/openapi.json", "/redoc"):
            return await call_next(request)

        ip = self._client_ip(request)
        if settings.env == "dev" and ip in {"127.0.0.1", "::1", "localhost", "unknown"}:
            return await call_next(request)

        is_auth = path.startswith("/api/auth/") and (
            path.endswith("/login")
            or path.endswith("/register")
            or path.endswith("/refresh")
        )
        limit = self.auth_limit if is_auth else self.default_limit
        key = f"{ip}:{'auth' if is_auth else 'api'}"

        if not self._allow(key, limit):
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Try again in a minute."},
            )

        return await call_next(request)
