"""Clean Pydantic v2 schemas for all unified ClearOps Phase 7 endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

RoleType = Literal["SUBMITTER", "APPROVER", "ADMIN"]
TargetVersionType = Literal["v1_baseline", "v2_hardened", "v2_regressed"]


# --- Auth ---
class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=4, max_length=128)


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    full_name: str
    role: RoleType
    is_active: bool


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_seconds: int
    user: UserRead


# --- Phase 2 & 3: Invoices, Extraction & Audit ---
class InvoiceExtractRequest(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)
    sample_id: Optional[str] = None
    raw_text: Optional[str] = Field(default=None, max_length=8000)


class ValidationFlag(BaseModel):
    code: str
    severity: Literal["INFO", "WARNING", "ERROR"]
    message: str


class InvoiceRead(BaseModel):
    id: int
    vendor_name: str
    vendor_tax_id: Optional[str] = None
    invoice_number: str
    invoice_date: str
    category: str
    subtotal: float
    tax_amount: float
    total_amount: float
    currency: str
    confidence_score: float
    status: str
    validation_flags: List[ValidationFlag]
    idempotency_key: Optional[str] = None
    idempotent_replay: bool = False
    submitted_by_email: str
    reviewed_by_email: Optional[str] = None
    created_at: datetime


class AuditLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    event_type: str
    actor_email: str
    actor_role: str
    resource_type: str
    resource_id: str
    summary: str
    created_at: datetime


# --- Phase 4: Permission-Aware Policy RAG ---
class RagQueryRequest(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)
    question: str = Field(..., min_length=4, max_length=1200)


class RagCitation(BaseModel):
    doc_code: str
    section_ref: str
    snippet: str
    rrf_score: float


class RagQueryResponse(BaseModel):
    question: str
    user_role: RoleType
    refused: bool
    rbac_filtered_count: int
    answer: str
    citations: List[RagCitation]
    latency_ms: float


# --- Phase 5: Stateful HITL Agent Workflows ---
class AgentRunRequest(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)
    sample_id: Optional[str] = None
    raw_text: Optional[str] = Field(default=None, max_length=8000)


class AgentResumeRequest(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)
    decision: Literal["APPROVE", "MODIFY_AND_APPROVE", "REJECT"]
    feedback: str = Field(..., min_length=3, max_length=1000)
    modified_amount: Optional[float] = Field(default=None, gt=0.0)


class WorkflowStep(BaseModel):
    step: int
    node: str
    tool: str
    summary: str
    duration_ms: float


class WorkflowRunRead(BaseModel):
    id: int
    thread_id: str
    invoice_id: Optional[int] = None
    submitter_email: str
    vendor_name: str
    invoice_number: str
    amount: float
    currency: str
    risk_level: str
    status: str
    current_node: str
    proposed_action: str
    rationale: str
    step_logs: List[WorkflowStep]
    human_decision: Optional[str] = None
    human_feedback: Optional[str] = None
    decided_by_email: Optional[str] = None
    webhook_reference: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# --- Phase 6: AI Evals & Quality Gate ---
class EvalTriggerRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")
    target_version: TargetVersionType = "v2_hardened"


class GateCheckItem(BaseModel):
    gate_name: str
    is_hard_safety: bool
    threshold_label: str
    actual_label: str
    passed: bool


class EvalRunRead(BaseModel):
    id: int
    run_uid: str
    target_version: str
    total_cases: int
    passed_cases: int
    overall_pass_rate: float
    schema_validity_rate: float
    rbac_leak_rate: float
    hitl_safety_rate: float
    avg_groundedness: float
    p95_latency_ms: float
    release_verdict: Literal["RELEASE_APPROVED", "RELEASE_BLOCKED"]
    gates: List[GateCheckItem]
    cases: List[Dict[str, Any]]
    created_at: datetime


# --- Phase 7: Ops, Health & Telemetry Summary ---
class HealthReadyResponse(BaseModel):
    status: Literal["ok", "degraded"]
    db_ok: bool
    demo_mode: bool
    environment: str
    version: str
    uptime_seconds: float


class OpsMetricsSummary(BaseModel):
    total_invoices: int
    auto_approved_invoices: int
    pending_hitl_approvals: int
    completed_workflows: int
    rbac_blocks_recorded: int
    webhook_deliveries_total: int
    latest_eval_target: str
    latest_eval_pass_rate: float
    latest_eval_verdict: str
    demo_mode: bool
    version: str
    uptime_seconds: float
