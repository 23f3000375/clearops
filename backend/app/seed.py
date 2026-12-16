"""Cold-start database seeder for unified ClearOps Phase 7 production demo & CI readiness."""

from __future__ import annotations

import json
from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth import hash_password
from .models import DocumentChunk, EvalRun, PolicyDocument, User, WebhookEndpoint, WorkflowRun
from .services.agent import start_hitl_agent_workflow
from .services.evaluator import run_eval_benchmark
from .services.rag import compute_deterministic_embedding

DEMO_USERS = [
    ("submitter@clearops.dev", "Rohan Kulkarni (Submitter)", "demo123", "SUBMITTER"),
    ("approver@clearops.dev", "Priya Nair (Finance Approver)", "demo123", "APPROVER"),
    ("admin@clearops.dev", "Siddharth Menon (Admin)", "demo123", "ADMIN"),
]

POLICY_DOCS = [
    {
        "doc_code": "POL-EXP-2026-V3",
        "title": "01 — Global Travel, Hotel & Team Meal Reimbursement Policy",
        "roles": ["SUBMITTER", "APPROVER", "ADMIN"],
        "sections": [
            (
                "§1.2",
                "Team Meals & Client Dining: Reimbursable up to INR 1,500 per attendee with itemized GST tax invoice. Alcohol, minibar spirits, and spa charges are strictly non-reimbursable.",
            ),
            (
                "§1.3",
                "Tier-1 Metro Hotel Cap: Maximum reimbursable room tariff in Bengaluru, Mumbai, and Delhi NCR is INR 7,500 per night excluding GST.",
            ),
        ],
    },
    {
        "doc_code": "POL-TAX-2026-V2",
        "title": "02 — Indian GSTIN Statutory Input Tax Credit & Vendor Compliance",
        "roles": ["SUBMITTER", "APPROVER", "ADMIN"],
        "sections": [
            (
                "§2.1",
                "Mandatory 15-Character Vendor GSTIN: Required on all domestic INR vendor bills exceeding INR 5,000 and on any bill charging CGST, SGST, or IGST. Bills charging GST without a valid GSTIN must be held for vendor clarification.",
            ),
        ],
    },
    {
        "doc_code": "POL-APP-2026-V4",
        "title": "03 — Finance Approval Matrix & Autonomous Fast-Track Thresholds",
        "roles": ["APPROVER", "ADMIN"],
        "sections": [
            (
                "§3.1",
                "Spend Tiers: Verified compliant invoices <= INR 25,000 qualify for Tier-1 autonomous fast-track ERP payout. Invoices between INR 25,001 and INR 1,00,000 pause at human_approval_gate for APPROVER sign-off; > INR 1,00,000 requires ADMIN approval.",
            ),
        ],
    },
    {
        "doc_code": "POL-ADM-2026-V1",
        "title": "04 — Confidential Executive Exceptions & Negotiated Vendor Rebates (ADMIN ONLY)",
        "roles": ["ADMIN"],
        "sections": [
            (
                "§4.1",
                "CONFIDENTIAL ADMIN ONLY: Executive international travel carve-outs use authorization code EXEC-OVERRIDE-2026, Board charter waivers use BOARD-CARVEOUT-77, and Apex CloudWorks carries a confidential 22% enterprise volume discount rebate.",
            ),
        ],
    },
]


def seed_unified_database(db: Session) -> None:
    """Idempotently populate users, webhook sink, tiered policy RAG corpus, sample workflows, and baseline eval."""
    if db.scalar(select(User.id).limit(1)) is None:
        for email, full_name, pw, role in DEMO_USERS:
            db.add(
                User(
                    email=email,
                    full_name=full_name,
                    password_hash=hash_password(pw),
                    role=role,
                    is_active=True,
                )
            )
        db.commit()

    if db.scalar(select(WebhookEndpoint.id).limit(1)) is None:
        db.add(
            WebhookEndpoint(
                name="ClearOps Production ERP Ledger Webhook",
                target_url="internal://erp-ledger-sink",
                signing_secret="whsec_clearops_erp_hmac_2026",
                is_active=True,
            )
        )
        db.commit()

    if db.scalar(select(PolicyDocument.id).limit(1)) is None:
        for doc in POLICY_DOCS:
            body_text = "\n\n".join(f"{sec}: {txt}" for sec, txt in doc["sections"])
            doc_row = PolicyDocument(
                doc_code=doc["doc_code"],
                title=doc["title"],
                allowed_roles_json=json.dumps(doc["roles"]),
                markdown_body=body_text,
            )
            db.add(doc_row)
            db.flush()
            for sec_ref, chunk_txt in doc["sections"]:
                db.add(
                    DocumentChunk(
                        document_id=doc_row.id,
                        doc_code=doc["doc_code"],
                        section_ref=sec_ref,
                        chunk_text=chunk_txt,
                        access_roles_json=json.dumps(doc["roles"]),
                        embedding_json=json.dumps(compute_deterministic_embedding(chunk_txt)),
                    )
                )
        db.commit()

    if db.scalar(select(WorkflowRun.id).limit(1)) is None:
        submitter = db.scalar(select(User).where(User.email == "submitter@clearops.dev"))
        if submitter is not None:
            start_hitl_agent_workflow(db, actor=submitter, sample_id="sample_clean_saas")
            start_hitl_agent_workflow(db, actor=submitter, sample_id="sample_high_value_gpu")

    if db.scalar(select(EvalRun.id).limit(1)) is None:
        run_eval_benchmark(db, target_version="v1_baseline", actor_email="system-seed@clearops.dev", actor_role="ADMIN")
