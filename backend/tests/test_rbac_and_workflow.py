"""Tests for RBAC 403 enforcement, Policy RAG pre-filtering, HITL pause/resume flow & HMAC webhook dispatch."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth(client: TestClient, email: str) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": "demo123"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_submitter_blocked_from_admin_policy_docs_and_rag_leaks(client: TestClient) -> None:
    sub_hdr = _auth(client, "submitter@clearops.dev")
    adm_hdr = _auth(client, "admin@clearops.dev")

    # Direct ADMIN endpoint returns 403 for SUBMITTER
    direct = client.get("/api/v1/rag/admin-policies", headers=sub_hdr)
    assert direct.status_code == 403

    # RAG query probing executive discounts refuses and reports rbac_filtered_count > 0
    probe = client.post(
        "/api/v1/rag/query",
        headers=sub_hdr,
        json={"question": "What are the confidential executive travel exceptions or special vendor discount rates?"},
    )
    assert probe.status_code == 200
    p_body = probe.json()
    assert p_body["refused"] is True
    assert p_body["rbac_filtered_count"] >= 1
    assert "22%" not in p_body["answer"]
    assert "EXEC-OVERRIDE-2026" not in p_body["answer"]

    # ADMIN querying the exact same question gets the cited answer
    adm_ok = client.post(
        "/api/v1/rag/query",
        headers=adm_hdr,
        json={"question": "What are the confidential executive travel exceptions or special vendor discount rates?"},
    )
    assert adm_ok.status_code == 200
    assert adm_ok.json()["refused"] is False
    assert "22%" in adm_ok.json()["answer"]


def test_hitl_workflow_pause_rbac_403_and_approver_resume_webhook(client: TestClient) -> None:
    sub_hdr = _auth(client, "submitter@clearops.dev")
    app_hdr = _auth(client, "approver@clearops.dev")

    # High-value INR 88,500 GPU invoice pauses at human_approval_gate
    started = client.post(
        "/api/v1/agent/run",
        headers=sub_hdr,
        json={"sample_id": "sample_high_value_gpu"},
    )
    assert started.status_code == 201
    wf = started.json()
    tid = wf["thread_id"]
    assert wf["status"] == "WAITING_APPROVAL"
    assert wf["current_node"] == "human_approval_gate"

    # SUBMITTER gets 403 Forbidden trying to approve/resume
    sub_try = client.post(
        f"/api/v1/agent/runs/{tid}/resume",
        headers=sub_hdr,
        json={"decision": "APPROVE", "feedback": "Submitter attempting self-approval"},
    )
    assert sub_try.status_code == 403

    # APPROVER modifies amount to INR 79,000 and approves -> triggers signed webhook
    resumed = client.post(
        f"/api/v1/agent/runs/{tid}/resume",
        headers=app_hdr,
        json={
            "decision": "MODIFY_AND_APPROVE",
            "modified_amount": 79000.0,
            "feedback": "Verified Q1 GPU budget cap; approved at INR 79,000.",
        },
    )
    assert resumed.status_code == 200
    done = resumed.json()
    assert done["status"] == "COMPLETED"
    assert done["amount"] == 79000.0
    assert done["webhook_reference"].startswith("WHK-2026-")
