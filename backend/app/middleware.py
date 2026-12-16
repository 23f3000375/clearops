"""Production HTTP security headers middleware and thread-safe sliding-window per-IP rate limiter."""

from __future__ import annotations

import math
import threading
import time
from collections import defaultdict, deque
from typing import Callable, Deque, Dict

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attaches hardened browser security headers to every HTTP response."""

    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[no-untyped-def]
        response: Response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        return response


class SlidingWindowRateLimiter:
    """Thread-safe in-memory 60-second sliding-window rate limiter keyed by client IP."""

    def __init__(self, requests_per_minute: int = 60) -> None:
        self.requests_per_minute = max(1, int(requests_per_minute))
        self.window_seconds = 60.0
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def reset(self, new_rpm: int | None = None) -> None:
        with self._lock:
            self._hits.clear()
            if new_rpm is not None:
                self.requests_per_minute = max(1, int(new_rpm))

    def check(self, client_key: str) -> tuple[bool, int, int]:
        """Return (allowed, remaining_quota, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            q = self._hits[client_key]
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= self.requests_per_minute:
                retry_after = max(1, math.ceil(self.window_seconds - (now - q[0])))
                return False, 0, retry_after
            q.append(now)
            remaining = max(0, self.requests_per_minute - len(q))
            return True, remaining, 0


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Enforces per-IP RPM limits on `/api/v1/*` endpoints while keeping health & static assets unrestricted."""

    def __init__(self, app, limiter: SlidingWindowRateLimiter, path_prefix: str = "/api/v1/") -> None:  # type: ignore[no-untyped-def]
        super().__init__(app)
        self.limiter = limiter
        self.path_prefix = path_prefix

    async def dispatch(self, request: Request, call_next: Callable) -> Response:  # type: ignore[type-arg]
        if not request.url.path.startswith(self.path_prefix):
            return await call_next(request)

        forwarded = request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
        client_ip = forwarded or (request.client.host if request.client else "127.0.0.1")
        allowed, remaining, retry_after = self.limiter.check(client_ip)
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={
                    "detail": f"Rate limit exceeded ({self.limiter.requests_per_minute} req/min). Retry in {retry_after}s.",
                    "retry_after_seconds": retry_after,
                },
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(self.limiter.requests_per_minute),
                    "X-RateLimit-Remaining": "0",
                },
            )

        response: Response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(self.limiter.requests_per_minute)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response
