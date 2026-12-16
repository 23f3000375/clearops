"""Tests for liveness/readiness probes, security headers, X-Request-ID correlation, rate limiting & JWT auth."""

from __future__ import annotations

from fastapi.testclient import TestClient
from app.main import rate_limiter


def test_liveness_readiness_and_security_headers(client: TestClient) -> None:
    live = client.get("/health/live")
    assert live.status_code == 200
    assert live.json()["status"] == "alive"
    assert "X-Request-ID" in live.headers
    assert live.headers["X-Content-Type-Options"] == "nosniff"
    assert live.headers["X-Frame-Options"] == "DENY"
    assert live.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"

    ready = client.get("/health/ready")
    assert ready.status_code == 200
    body = ready.json()
    assert body["status"] == "ok"
    assert body["db_ok"] is True
    assert body["version"] == "7.0.0"

    metrics = client.get("/metrics/summary")
    assert metrics.status_code == 200
    assert metrics.json()["total_invoices"] >= 2


def test_jwt_login_and_invalid_credentials(client: TestClient) -> None:
    bad = client.post("/api/v1/auth/login", json={"email": "submitter@clearops.dev", "password": "wrongpassword"})
    assert bad.status_code == 401

    ok = client.post("/api/v1/auth/login", json={"email": "approver@clearops.dev", "password": "demo123"})
    assert ok.status_code == 200
    token = ok.json()["access_token"]
    assert ok.json()["user"]["role"] == "APPROVER"

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "approver@clearops.dev"


def test_sliding_window_rate_limiter_returns_429(client: TestClient) -> None:
    rate_limiter.reset(new_rpm=3)
    for _ in range(3):
        r = client.post("/api/v1/auth/login", json={"email": "submitter@clearops.dev", "password": "demo123"})
        assert r.status_code == 200
    blocked = client.post("/api/v1/auth/login", json={"email": "submitter@clearops.dev", "password": "demo123"})
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers
