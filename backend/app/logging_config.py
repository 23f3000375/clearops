"""Structured JSON logger and X-Request-ID correlation middleware for production observability."""

from __future__ import annotations

import contextvars
import json
import logging
import sys
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

request_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="system-boot")


def get_request_id() -> str:
    return request_id_ctx.get()


class StructuredJsonFormatter(logging.Formatter):
    """Formats every log record as single-line structured JSON for cloud log aggregators."""

    def format(self, record: logging.LogRecord) -> str:
        payload: Dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "request_id": get_request_id(),
            "logger": record.name,
            "message": record.getMessage(),
        }
        for extra_key in ("method", "path", "status_code", "duration_ms", "client_ip"):
            if hasattr(record, extra_key):
                payload[extra_key] = getattr(record, extra_key)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload)


def configure_structured_logging(level: int = logging.INFO) -> logging.Logger:
    logger = logging.getLogger("clearops")
    logger.setLevel(level)
    if not any(isinstance(h.formatter, StructuredJsonFormatter) for h in logger.handlers):
        logger.handlers.clear()
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(StructuredJsonFormatter())
        logger.addHandler(handler)
    logger.propagate = False
    return logger


logger = configure_structured_logging()


class RequestIdLoggingMiddleware(BaseHTTPMiddleware):
    """Assigns or propagates `X-Request-ID` and emits structured JSON HTTP access telemetry."""

    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[no-untyped-def]
        incoming_req_id = request.headers.get("X-Request-ID", "").strip()
        req_id = incoming_req_id if incoming_req_id else f"req_{uuid.uuid4().hex[:12]}"
        token = request_id_ctx.set(req_id)
        t0 = time.perf_counter()
        status_code = 500
        try:
            response: Response = await call_next(request)
            status_code = response.status_code
            response.headers["X-Request-ID"] = req_id
            return response
        finally:
            duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            client_ip = request.client.host if request.client else "unknown"
            logger.info(
                f"{request.method} {request.url.path} -> {status_code} ({duration_ms} ms)",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": status_code,
                    "duration_ms": duration_ms,
                    "client_ip": client_ip,
                },
            )
            request_id_ctx.reset(token)
