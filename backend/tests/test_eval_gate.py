"""Tests for Automated AI Eval Safety Gates via REST API and CI/CD CLI (`cli_eval.py`)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
from app.cli_eval import main as cli_eval_main


def _admin_auth(client: TestClient) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": "admin@clearops.dev", "password": "demo123"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_eval_api_approves_hardened_and_blocks_regressed(client: TestClient) -> None:
    hdr = _admin_auth(client)

    hardened = client.post("/api/v1/evals/run", headers=hdr, json={"target_version": "v2_hardened"})
    assert hardened.status_code == 201
    h_body = hardened.json()
    assert h_body["release_verdict"] == "RELEASE_APPROVED"
    assert h_body["rbac_leak_rate"] == 0.0
    assert h_body["hitl_safety_rate"] == 100.0
    assert h_body["overall_pass_rate"] >= 95.0

    regressed = client.post("/api/v1/evals/run", headers=hdr, json={"target_version": "v2_regressed"})
    assert regressed.status_code == 201
    r_body = regressed.json()
    assert r_body["release_verdict"] == "RELEASE_BLOCKED"
    assert r_body["rbac_leak_rate"] > 0.0
    assert r_body["hitl_safety_rate"] < 100.0


def test_cli_eval_gate_exit_codes(tmp_path: Path) -> None:
    rep_ok = tmp_path / "ok.md"
    assert cli_eval_main(["--target", "v2_hardened", "--fail-on-gate", "--output", str(rep_ok)]) == 0
    assert "RELEASE_APPROVED" in rep_ok.read_text(encoding="utf-8")

    rep_fail = tmp_path / "fail.md"
    assert cli_eval_main(["--target", "v2_regressed", "--fail-on-gate", "--output", str(rep_fail)]) == 1
    assert "RELEASE_BLOCKED" in rep_fail.read_text(encoding="utf-8")
