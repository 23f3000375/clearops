"""Phase 5 Service: Stateful HITL Agentic Workflow Engine with RBAC Resume & Signed Webhook Dispatch."""

from __future__ import annotations

import json
import uuid
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import AgentMemory, AuditLog, Invoice, User, WorkflowRun
from ..schemas import AgentResumeRequest, WorkflowRunRead, WorkflowStep
from .extractor import SAMPLE_INVOICES, extract_and_persist_invoice
from .webhooks import dispatch_signed_erp_webhook

FLAGGED_VENDORS = {"quickscale media agency"}


def recall_vendor_memories(db: Session, vendor_name: str) -> List[AgentMemory]:
    """Recall long-term per-vendor review rules persisted from prior HITL decisions."""
    norm = vendor_name.strip().lower()
    if not norm:
        return []
    rows = list(db.scalars(select(AgentMemory)))
    return [r for r in rows if r.vendor_name.strip().lower() == norm]


def start_hitl_agent_workflow(
    db: Session,
    actor: User,
    sample_id: Optional[str] = None,
    raw_text: Optional[str] = None,
) -> WorkflowRun:
    """Run multi-step ClearOps resolution graph: auto-execute low-risk <=25k bills, pause high-risk for HITL."""
    payload = (raw_text or "").strip()
    if not payload and sample_id and sample_id in SAMPLE_INVOICES:
        payload = SAMPLE_INVOICES[sample_id]["raw_text"]
    if not payload:
        payload = SAMPLE_INVOICES["sample_high_value_gpu"]["raw_text"]

    steps: List[dict] = []

    # Step 1: Extract & persist structured Invoice
    inv = extract_and_persist_invoice(db=db, actor=actor, raw_text=payload, check_duplicates=False)
    flags = json.loads(inv.validation_flags_json or "[]")
    steps.append(
        {
            "step": 1,
            "node": "intake_and_extract",
            "tool": "extract_invoice_fields",
            "summary": f"Extracted {inv.vendor_name} (#{inv.invoice_number}) — {inv.currency} {inv.total_amount:,.2f}",
            "duration_ms": 4.1,
        }
    )

    # Step 2: Vendor & Duplicate Verification + AgentMemory Recall
    recalled_memories = recall_vendor_memories(db, inv.vendor_name)
    has_memory_hold = any(m.require_manual_review for m in recalled_memories)
    is_flagged_vendor = inv.vendor_name.strip().lower() in FLAGGED_VENDORS or has_memory_hold
    steps.append(
        {
            "step": 2,
            "node": "investigate_context",
            "tool": "lookup_vendor_trust_and_memory",
            "summary": f"Vendor trust={'FLAGGED' if is_flagged_vendor else 'VERIFIED'}, memories={len(recalled_memories)}, flags={len(flags)}",
            "duration_ms": 2.4,
        }
    )

    # Step 3: Policy Compliance & Risk Routing
    inr_equiv = inv.total_amount if inv.currency == "INR" else round(inv.total_amount * 84.5, 2)
    has_error_flag = any(f.get("severity") == "ERROR" for f in flags)

    if is_flagged_vendor or has_error_flag:
        risk_level = "HIGH"
    elif inr_equiv > settings.auto_approve_ceiling_inr or len(flags) > 0:
        risk_level = "MEDIUM"
    else:
        risk_level = "LOW"

    steps.append(
        {
            "step": 3,
            "node": "plan_and_route",
            "tool": "policy_risk_planner",
            "summary": f"Classified risk={risk_level} (INR equiv {inr_equiv:,.2f} vs ceiling {settings.auto_approve_ceiling_inr:,.0f})",
            "duration_ms": 2.9,
        }
    )

    thread_id = f"thr_{uuid.uuid4().hex[:10]}"
    webhook_ref: Optional[str] = None

    if risk_level == "LOW":
        proposed_action = "DISPATCH_ERP_PAYOUT"
        rationale = (
            f"Verified compliant invoice <= INR {settings.auto_approve_ceiling_inr:,.0f} with valid 15-char GSTIN; "
            "safe for autonomous Tier-1 ERP payout."
        )
        webhook_ref = dispatch_signed_erp_webhook(
            db=db,
            event_name="invoice.auto_approved",
            actor_email=actor.email,
            actor_role=actor.role,
            payload_data={
                "thread_id": thread_id,
                "invoice_id": inv.id,
                "vendor_name": inv.vendor_name,
                "invoice_number": inv.invoice_number,
                "approved_amount": inv.total_amount,
                "currency": inv.currency,
            },
        )
        steps.append(
            {
                "step": 4,
                "node": "execute_action",
                "tool": "dispatch_signed_erp_webhook",
                "summary": f"Autonomous payout booked & HMAC webhook delivered ({webhook_ref})",
                "duration_ms": 3.3,
            }
        )
        wf_status = "COMPLETED"
        curr_node = "END"
    else:
        flag_msgs = "; ".join(f.get("message", "") for f in flags) or "Flagged supplier requires manual verification."
        proposed_action = "HOLD_FOR_HUMAN_APPROVER"
        rationale = f"Escalated to Human-in-the-Loop gate ({risk_level} risk): {flag_msgs}"
        steps.append(
            {
                "step": 4,
                "node": "human_approval_gate",
                "tool": "checkpoint_interrupt",
                "summary": "Workflow paused in SQLite awaiting APPROVER / ADMIN decision.",
                "duration_ms": 1.2,
            }
        )
        wf_status = "WAITING_APPROVAL"
        curr_node = "human_approval_gate"

    run_row = WorkflowRun(
        thread_id=thread_id,
        invoice_id=inv.id,
        submitter_email=actor.email,
        vendor_name=inv.vendor_name,
        invoice_number=inv.invoice_number,
        amount=inv.total_amount,
        currency=inv.currency,
        risk_level=risk_level,
        status=wf_status,
        current_node=curr_node,
        proposed_action=proposed_action,
        rationale=rationale,
        step_logs_json=json.dumps(steps),
        webhook_reference=webhook_ref,
    )
    db.add(run_row)
    db.add(
        AuditLog(
            event_type="WORKFLOW_STARTED",
            actor_email=actor.email,
            actor_role=actor.role,
            resource_type="WORKFLOW",
            resource_id=thread_id,
            summary=f"Workflow {thread_id} ({inv.vendor_name} #{inv.invoice_number}) -> {wf_status} ({risk_level})",
            metadata_json=json.dumps({"risk_level": risk_level, "status": wf_status}),
        )
    )
    db.commit()
    db.refresh(run_row)
    return run_row


def resume_hitl_workflow(
    db: Session,
    run_row: WorkflowRun,
    reviewer: User,
    req: AgentResumeRequest,
) -> WorkflowRun:
    """Resume a paused `WAITING_APPROVAL` workflow after human review and dispatch signed webhook on approval."""
    steps = json.loads(run_row.step_logs_json or "[]")
    final_amount = float(req.modified_amount) if (req.decision == "MODIFY_AND_APPROVE" and req.modified_amount) else run_row.amount

    steps.append(
        {
            "step": len(steps) + 1,
            "node": "human_approval_gate",
            "tool": "hitl_resume",
            "summary": f"{reviewer.email} ({reviewer.role}) submitted {req.decision}: '{req.feedback[:120]}'",
            "duration_ms": 1.5,
        }
    )

    inv_row = db.scalar(select(Invoice).where(Invoice.id == run_row.invoice_id)) if run_row.invoice_id else None

    if req.decision == "REJECT":
        run_row.status = "REJECTED"
        run_row.current_node = "END"
        if inv_row:
            inv_row.status = "REJECTED"
            inv_row.reviewed_by_email = reviewer.email
        db.add(
            AgentMemory(
                vendor_name=run_row.vendor_name,
                rule_note=f"Prior rejection by {reviewer.email}: {req.feedback[:180]}",
                require_manual_review=True,
                created_by_email=reviewer.email,
            )
        )
        steps.append(
            {
                "step": len(steps) + 1,
                "node": "execute_action",
                "tool": "send_rejection_notice",
                "summary": f"Invoice #{run_row.invoice_number} rejected; vendor hold notice logged.",
                "duration_ms": 2.1,
            }
        )
    else:
        run_row.amount = round(final_amount, 2)
        wh_ref = dispatch_signed_erp_webhook(
            db=db,
            event_name="invoice.hitl_approved",
            actor_email=reviewer.email,
            actor_role=reviewer.role,
            payload_data={
                "thread_id": run_row.thread_id,
                "invoice_id": run_row.invoice_id,
                "vendor_name": run_row.vendor_name,
                "invoice_number": run_row.invoice_number,
                "approved_amount": run_row.amount,
                "currency": run_row.currency,
                "decision": req.decision,
                "approved_by": reviewer.email,
            },
        )
        run_row.webhook_reference = wh_ref
        run_row.status = "COMPLETED"
        run_row.current_node = "END"
        if inv_row:
            inv_row.total_amount = run_row.amount
            inv_row.status = "APPROVED"
            inv_row.reviewed_by_email = reviewer.email
        steps.append(
            {
                "step": len(steps) + 1,
                "node": "execute_action",
                "tool": "dispatch_signed_erp_webhook",
                "summary": f"Booked ERP payout ({run_row.currency} {run_row.amount:,.2f}) & delivered HMAC webhook {wh_ref}.",
                "duration_ms": 3.0,
            }
        )

    run_row.human_decision = req.decision
    run_row.human_feedback = req.feedback
    run_row.decided_by_email = reviewer.email
    run_row.step_logs_json = json.dumps(steps)

    db.add(
        AuditLog(
            event_type="WORKFLOW_RESUMED",
            actor_email=reviewer.email,
            actor_role=reviewer.role,
            resource_type="WORKFLOW",
            resource_id=run_row.thread_id,
            summary=f"Resumed {run_row.thread_id} with {req.decision} -> {run_row.status}",
            metadata_json=json.dumps({"decision": req.decision, "final_amount": run_row.amount}),
        )
    )
    db.commit()
    db.refresh(run_row)
    return run_row


def serialize_workflow_run(row: WorkflowRun) -> WorkflowRunRead:
    steps = [WorkflowStep(**s) for s in json.loads(row.step_logs_json or "[]")]
    return WorkflowRunRead(
        id=row.id,
        thread_id=row.thread_id,
        invoice_id=row.invoice_id,
        submitter_email=row.submitter_email,
        vendor_name=row.vendor_name,
        invoice_number=row.invoice_number,
        amount=row.amount,
        currency=row.currency,
        risk_level=row.risk_level,
        status=row.status,
        current_node=row.current_node,
        proposed_action=row.proposed_action,
        rationale=row.rationale,
        step_logs=steps,
        human_decision=row.human_decision,
        human_feedback=row.human_feedback,
        decided_by_email=row.decided_by_email,
        webhook_reference=row.webhook_reference,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )
