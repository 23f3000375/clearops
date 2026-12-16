"""Shared pytest TestClient fixture backed by an isolated temporary SQLite database."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

_TMP_DIR = tempfile.mkdtemp(prefix="clearops_p7_pytest_")
os.environ["ENVIRONMENT"] = "test"
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMP_DIR) / 'test_unified.db'}"
os.environ["DEMO_MODE"] = "true"
os.environ["RATE_LIMIT_RPM"] = "120"

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app, rate_limiter  # noqa: E402


@pytest.fixture(scope="session")
def client() -> TestClient:
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def reset_rate_limiter_between_tests() -> None:
    rate_limiter.reset(new_rpm=120)
