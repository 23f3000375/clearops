"""Unified ClearOps Phase 7 Production FastAPI Application.

Exposes:
  - Liveness & Readiness Probes: `/health/live`, `/health/ready`
  - System Telemetry Summary:    `/metrics/summary`
  - Unified REST API:            `/api/v1/auth/*`, `/api/v1/invoices/*`, `/api/v1/rag/*`, `/api/v1/agent/*`, `/api/v1/evals/*`, `/api/v1/audit`
  - Single-Container Static UI:  Serves `frontend/` directly at `/` (`index.html`, `styles.css`, `app.js`)
"""

from __future__ import annotations

import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncGenerator, List, Optional

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, Response, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from .auth import create_access_token, get_current_user, require_roles, verify_password
from .config import settings
from .database import SessionLocal, check_db_readiness, get_db, init_db_tables
from .logging_config import RequestIdLoggingMiddleware, logger
from .middleware import RateLimitMiddleware, SecurityHeadersMiddleware, SlidingWindowRateLimiter
from .models import AuditLog, EvalRun, Invoice, User, WebhookEndpoint, WorkflowRun
from .schemas import (
    AgentResumeRequest,
    AgentRunRequest,
    AuditLogRead,
    EvalRunRead,
    EvalTriggerRequest,
    HealthReadyResponse,
    InvoiceExtractRequest,
    InvoiceRead,
    LoginRequest,
    OpsMetricsSummary,
    RagQueryRequest,
    RagQueryResponse,
    TokenResponse,
    UserRead,
    WorkflowRunRead,
)
from .seed import seed_unified_database
from .services.agent import resume_hitl_workflow, serialize_workflow_run, start_hitl_agent_workflow
from .services.evaluator import run_eval_benchmark, serialize_eval_run
from .services.extractor import SAMPLE_INVOICES, extract_and_persist_invoice, serialize_invoice
from .services.llm import has_configured_llm_keys
from .services.rag import answer_policy_question
from .services.webhooks import verify_hmac_signature

BOOT_MONOTONIC = time.monotonic()
FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
rate_limiter = SlidingWindowRateLimiter(requests_per_minute=settings.rate_limit_rpm)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    init_db_tables()
    db = SessionLocal()
    try:
        seed_unified_database(db)
    finally:
        db.close()
    logger.info(f"ClearOps Phase 7 v{settings.version} booted (env={settings.environment}, demo_mode={settings.demo_mode})")
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.version,
    description="Unified Production Enterprise AI Platform: Extraction, RBAC Policy RAG, HITL Agent, Webhooks & AI Eval Gates.",
    lifespan=lifespan,
)

allow_creds = settings.cors_origin_list != ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=allow_creds,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RateLimitMiddleware, limiter=rate_limiter, path_prefix="/api/v1/")
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestIdLoggingMiddleware)


# ---------------------------------------------------------------------------
# Kubernetes / Docker / Render Health & Readiness Probes
# ---------------------------------------------------------------------------
@app.get("/health/live", tags=["Health & Ops"])
def health_live() -> dict:
    return {"status": "alive", "version": settings.version}


@app.get("/health/ready", response_model=HealthReadyResponse, tags=["Health & Ops"])
def health_ready(response: Response) -> HealthReadyResponse:
    db_ok = check_db_readiness()
    uptime = round(time.monotonic() - BOOT_MONOTONIC, 2)
    if not db_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthReadyResponse(
        status="ok" if db_ok else "degraded",
        db_ok=db_ok,
        demo_mode=settings.demo_mode or not has_configured_llm_keys(),
        environment=settings.environment,
        version=settings.version,
        uptime_seconds=uptime,
    )


@app.get("/metrics/summary", response_model=OpsMetricsSummary, tags=["Health & Ops"])
def metrics_summary(db: Session = Depends(get_db)) -> OpsMetricsSummary:
    total_inv = int(db.scalar(select(func.count(Invoice.id))) or 0)
    auto_inv = int(db.scalar(select(func.count(Invoice.id)).where(Invoice.status == "AUTO_APPROVED")) or 0)
    pending_hitl = int(
        db.scalar(select(func.count(WorkflowRun.id)).where(WorkflowRun.status == "WAITING_APPROVAL")) or 0
    )
    completed_wf = int(
        db.scalar(select(func.count(WorkflowRun.id)).where(WorkflowRun.status == "COMPLETED")) or 0
    )
    rbac_blocks = int(
        db.scalar(select(func.count(AuditLog.id)).where(AuditLog.event_type == "RBAC_POLICY_BLOCK")) or 0
    )
    wh_total = int(db.scalar(select(func.coalesce(func.sum(WebhookEndpoint.deliveries_count), 0))) or 0)

    latest_eval = db.scalar(select(EvalRun).order_by(desc(EvalRun.created_at), desc(EvalRun.id)).limit(1))
    return OpsMetricsSummary(
        total_invoices=total_inv,
        auto_approved_invoices=auto_inv,
        pending_hitl_approvals=pending_hitl,
        completed_workflows=completed_wf,
        rbac_blocks_recorded=rbac_blocks,
        webhook_deliveries_total=wh_total,
        latest_eval_target=latest_eval.target_version if latest_eval else "v1_baseline",
        latest_eval_pass_rate=latest_eval.overall_pass_rate if latest_eval else 0.0,
        latest_eval_verdict=latest_eval.release_verdict if latest_eval else "UNRUN",
        demo_mode=settings.demo_mode or not has_configured_llm_keys(),
        version=settings.version,
        uptime_seconds=round(time.monotonic() - BOOT_MONOTONIC, 2),
    )


# ---------------------------------------------------------------------------
# Auth & RBAC Endpoints
# ---------------------------------------------------------------------------
@app.post("/api/v1/auth/login", response_model=TokenResponse, tags=["Auth"])
def login(req: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == req.email.lower()))
    if user is None or not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    token = create_access_token(user)
    return TokenResponse(
        access_token=token,
        expires_in_seconds=settings.jwt_expire_minutes * 60,
        user=UserRead.model_validate(user),
    )


@app.get("/api/v1/auth/me", response_model=UserRead, tags=["Auth"])
def me(current_user: User = Depends(get_current_user)) -> UserRead:
    return UserRead.model_validate(current_user)


# ---------------------------------------------------------------------------
# Tab 1: Invoices, Multimodal Extraction & Audit Trail
# ---------------------------------------------------------------------------
@app.get("/api/v1/invoices/samples", tags=["Invoices"])
def list_invoice_samples(_user: User = Depends(get_current_user)) -> list:
    return list(SAMPLE_INVOICES.values())


@app.post("/api/v1/invoices/extract", response_model=InvoiceRead, status_code=status.HTTP_201_CREATED, tags=["Invoices"])
def extract_invoice_json(
    req: InvoiceExtractRequest,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InvoiceRead:
    cleaned_idem = idempotency_key.strip()[:128] if (idempotency_key and idempotency_key.strip()) else None
    if cleaned_idem:
        existing = db.scalar(
            select(Invoice).where(
                Invoice.submitted_by_email == current_user.email,
                Invoice.idempotency_key == cleaned_idem,
            )
        )
        if existing is not None:
            return serialize_invoice(existing, idempotent_replay=True)

    if not req.sample_id and not (req.raw_text and req.raw_text.strip()):
        raise HTTPException(status_code=422, detail="Provide either 'sample_id' or 'raw_text'.")
    row = extract_and_persist_invoice(
        db=db,
        actor=current_user,
        raw_text=req.raw_text or "",
        sample_id=req.sample_id,
        idempotency_key=cleaned_idem,
    )
    return serialize_invoice(row)


@app.post("/api/v1/invoices/upload", response_model=InvoiceRead, status_code=status.HTTP_201_CREATED, tags=["Invoices"])
async def upload_invoice_file(
    file: UploadFile = File(...),
    notes: Optional[str] = Form(default=""),
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InvoiceRead:
    cleaned_idem = idempotency_key.strip()[:128] if (idempotency_key and idempotency_key.strip()) else None
    if cleaned_idem:
        existing = db.scalar(
            select(Invoice).where(
                Invoice.submitted_by_email == current_user.email,
                Invoice.idempotency_key == cleaned_idem,
            )
        )
        if existing is not None:
            return serialize_invoice(existing, idempotent_replay=True)

    raw_bytes = await file.read()
    decoded_hint = notes or ""
    if file.content_type and ("text" in file.content_type or (file.filename or "").endswith((".txt", ".json", ".csv"))):
        decoded_hint = raw_bytes.decode("utf-8", errors="ignore")
    elif not decoded_hint:
        decoded_hint = f"Vendor: Uploaded Document ({file.filename or 'invoice.pdf'})\nInvoice No: UPL-2026-108\nGSTIN: 29AABCA8472K1Z8\nSubtotal: INR 14000.00\nGST: INR 2520.00\nTotal Payable: INR 16520.00"

    row = extract_and_persist_invoice(
        db=db,
        actor=current_user,
        raw_text=decoded_hint,
        file_bytes=raw_bytes,
        mime_type=file.content_type or "application/pdf",
        idempotency_key=cleaned_idem,
    )
    return serialize_invoice(row)


@app.get("/api/v1/invoices", response_model=List[InvoiceRead], tags=["Invoices"])
def list_invoices(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[InvoiceRead]:
    stmt = select(Invoice).order_by(desc(Invoice.created_at), desc(Invoice.id))
    if current_user.role.upper() == "SUBMITTER":
        stmt = stmt.where(Invoice.submitted_by_email == current_user.email)
    return [serialize_invoice(r) for r in db.scalars(stmt)]


@app.get("/api/v1/audit", response_model=List[AuditLogRead], tags=["Audit"])
def list_audit_logs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[AuditLogRead]:
    stmt = select(AuditLog).order_by(desc(AuditLog.created_at), desc(AuditLog.id)).limit(40)
    if current_user.role.upper() == "SUBMITTER":
        stmt = stmt.where(AuditLog.actor_email == current_user.email)
    return [AuditLogRead.model_validate(r) for r in db.scalars(stmt)]


# ---------------------------------------------------------------------------
# Tab 2: Permission-Aware Policy RAG Copilot
# ---------------------------------------------------------------------------
@app.post("/api/v1/rag/query", response_model=RagQueryResponse, tags=["Policy RAG"])
def query_policy_rag(
    req: RagQueryRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RagQueryResponse:
    return answer_policy_question(db=db, user=current_user, question=req.question)


@app.get("/api/v1/rag/policies", tags=["Policy RAG"])
def list_accessible_policy_docs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list:
    from .models import PolicyDocument
    import json as _json

    docs = list(db.scalars(select(PolicyDocument)))
    role = current_user.role.upper()
    visible = []
    for d in docs:
        allowed = [r.upper() for r in _json.loads(d.allowed_roles_json or "[]")]
        if role in allowed:
            visible.append({"doc_code": d.doc_code, "title": d.title, "allowed_roles": allowed})
    return visible


@app.get("/api/v1/rag/admin-policies", tags=["Policy RAG"])
def read_admin_confidential_policies(
    _admin: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> list:
    from .models import PolicyDocument

    docs = list(db.scalars(select(PolicyDocument).where(PolicyDocument.doc_code == "POL-ADM-2026-V1")))
    return [{"doc_code": d.doc_code, "title": d.title, "body": d.markdown_body} for d in docs]


# ---------------------------------------------------------------------------
# Tab 3: Stateful Agentic Workflows & HITL Approvals
# ---------------------------------------------------------------------------
@app.post("/api/v1/agent/run", response_model=WorkflowRunRead, status_code=status.HTTP_201_CREATED, tags=["Agent HITL"])
def trigger_agent_workflow(
    req: AgentRunRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkflowRunRead:
    row = start_hitl_agent_workflow(db=db, actor=current_user, sample_id=req.sample_id, raw_text=req.raw_text)
    return serialize_workflow_run(row)


@app.get("/api/v1/agent/runs", response_model=List[WorkflowRunRead], tags=["Agent HITL"])
def list_agent_workflows(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[WorkflowRunRead]:
    stmt = select(WorkflowRun).order_by(desc(WorkflowRun.created_at), desc(WorkflowRun.id))
    if current_user.role.upper() == "SUBMITTER":
        stmt = stmt.where(WorkflowRun.submitter_email == current_user.email)
    return [serialize_workflow_run(r) for r in db.scalars(stmt)]


@app.post("/api/v1/agent/runs/{thread_id}/resume", response_model=WorkflowRunRead, tags=["Agent HITL"])
def resume_agent_workflow_endpoint(
    thread_id: str,
    req: AgentResumeRequest,
    reviewer: User = Depends(require_roles("APPROVER", "ADMIN")),
    db: Session = Depends(get_db),
) -> WorkflowRunRead:
    row = db.scalar(select(WorkflowRun).where(WorkflowRun.thread_id == thread_id))
    if row is None:
        raise HTTPException(status_code=404, detail=f"Workflow thread '{thread_id}' not found.")
    if row.status != "WAITING_APPROVAL":
        raise HTTPException(status_code=409, detail=f"Workflow thread '{thread_id}' is already '{row.status}'.")
    updated = resume_hitl_workflow(db=db, run_row=row, reviewer=reviewer, req=req)
    return serialize_workflow_run(updated)


# ---------------------------------------------------------------------------
# Tab 4: Automated AI Evaluations & Release Safety Gate
# ---------------------------------------------------------------------------
@app.post("/api/v1/evals/run", response_model=EvalRunRead, status_code=status.HTTP_201_CREATED, tags=["AI Evals"])
def trigger_ai_eval(
    req: EvalTriggerRequest,
    current_user: User = Depends(require_roles("APPROVER", "ADMIN")),
    db: Session = Depends(get_db),
) -> EvalRunRead:
    row = run_eval_benchmark(
        db=db,
        target_version=req.target_version,
        actor_email=current_user.email,
        actor_role=current_user.role,
    )
    return serialize_eval_run(row)


@app.get("/api/v1/evals/runs", response_model=List[EvalRunRead], tags=["AI Evals"])
def list_ai_eval_runs(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> List[EvalRunRead]:
    rows = list(db.scalars(select(EvalRun).order_by(desc(EvalRun.created_at), desc(EvalRun.id)).limit(12)))
    return [serialize_eval_run(r) for r in rows]


@app.post("/api/v1/mock-erp/receive", tags=["Webhooks"])
async def mock_erp_webhook_receiver(
    request: Request,
    x_clearops_signature: str = Header(default="", alias="X-ClearOps-Signature"),
    x_clearops_event: str = Header(default="", alias="X-ClearOps-Event"),
    db: Session = Depends(get_db),
) -> dict:
    """Built-in Mock ERP receiver verifying HMAC-SHA256 webhook signatures."""
    raw_body = await request.body()
    endpoint = db.scalar(select(WebhookEndpoint).where(WebhookEndpoint.is_active.is_(True)).limit(1))
    secret = endpoint.signing_secret if endpoint else "whsec_clearops_erp_hmac_2026"
    if not verify_hmac_signature(secret, raw_body, x_clearops_signature):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid HMAC-SHA256 webhook signature.")
    return {"verified": True, "event": x_clearops_event, "bytes_received": len(raw_body)}


# ---------------------------------------------------------------------------
# Single-Container Zero-CORS Frontend Static Serving
# ---------------------------------------------------------------------------
@app.get("/", include_in_schema=False)
def serve_frontend_index() -> Response:
    index_file = FRONTEND_DIR / "index.html"
    if index_file.exists():
        return FileResponse(index_file, media_type="text/html")
    return JSONResponse({"service": settings.app_name, "version": settings.version, "docs": "/docs"})


@app.get("/styles.css", include_in_schema=False)
def serve_frontend_css() -> Response:
    css_file = FRONTEND_DIR / "styles.css"
    if css_file.exists():
        return FileResponse(css_file, media_type="text/css")
    raise HTTPException(status_code=404, detail="styles.css not found")


@app.get("/app.js", include_in_schema=False)
def serve_frontend_js() -> Response:
    js_file = FRONTEND_DIR / "app.js"
    if js_file.exists():
        return FileResponse(js_file, media_type="application/javascript")
    raise HTTPException(status_code=404, detail="app.js not found")
