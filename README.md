# ClearOps — Phase 7: Production Unified Enterprise AI Platform, Docker, Cloud Infra & CI/CD AI Eval Gates

[![ClearOps CI/CD & AI Eval Safety Gate](https://github.com/23f3000375/clearops/actions/workflows/ci-cd.yml/badge.svg)](https://github.com/23f3000375/clearops/actions/workflows/ci-cd.yml)
![Version](https://img.shields.io/badge/ClearOps-v7.0.0_Production-2D5A4C)
![License](https://img.shields.io/badge/License-MIT-blue)

> **Flagship Capstone of the 7-Phase Forward Deployed Engineering (FDE) Enterprise AI Build**  
> **ClearOps v7.0** unifies Multimodal Invoice Extraction, Deterministic Indian GST & Financial Validation, JWT + RBAC Security, Permission-Aware Hybrid Policy RAG, Stateful Human-in-the-Loop (HITL) Agent Workflows, HMAC-SHA256 Signed ERP Webhooks, and Automated CI/CD AI Evaluation Safety Gates inside a **single hardened Docker container** (`FastAPI` + zero-CORS static SPA + `SQLAlchemy 2.0`).

![ClearOps Phase 7 Production Telemetry & CI/CD Safety Gate](docs/assets/phase7_unified_production_telemetry.png)

## Complete 7-Phase ClearOps FDE Portfolio Showcase

| Phase | Engineering Milestone | Standalone Repository | Live Interactive App / Portal | Status |
| :--- | :--- | :--- | :--- | :--- |
| **Phase 1** | Customer Discovery, Messy GST/Global Invoice Audit & KPIs | [23f3000375/clearops-fde](https://github.com/23f3000375/clearops-fde) | [Live Portal](https://23f3000375.github.io/clearops-fde/) | Completed |
| **Phase 2** | Rapid Prototype — Multimodal Extraction & Math/GSTIN Validator | [23f3000375/clearops-fde-phase-2](https://github.com/23f3000375/clearops-fde-phase-2) | [Live App](https://23f3000375.github.io/clearops-fde-phase-2/) | Completed |
| **Phase 3** | Enterprise Integration — DB, JWT RBAC, Audit & Signed Webhooks | [23f3000375/clearops-fde-phase-3](https://github.com/23f3000375/clearops-fde-phase-3) | [Live App](https://23f3000375.github.io/clearops-fde-phase-3/) | Completed |
| **Phase 4** | Permission-Aware Enterprise Policy RAG, Citations & Observability | [23f3000375/clearops-fde-phase-4](https://github.com/23f3000375/clearops-fde-phase-4) | [Live App](https://23f3000375.github.io/clearops-fde-phase-4/) | Completed |
| **Phase 5** | Agentic Workflows — LangGraph, SQLite HITL Checkpoints & Memory | [23f3000375/clearops-fde-phase-5](https://github.com/23f3000375/clearops-fde-phase-5) | [Live App](https://23f3000375.github.io/clearops-fde-phase-5/) | Completed |
| **Phase 6** | AI Evaluations — 36-Case Golden Dataset, Safety Gates & Diffs | [23f3000375/clearops-fde-phase-6](https://github.com/23f3000375/clearops-fde-phase-6) | [Live App](https://23f3000375.github.io/clearops-fde-phase-6/) | Completed |
| **Phase 7** | **Production Full-Stack Unified App, Docker, Cloud & CI/CD Gates** | **[23f3000375/clearops](https://github.com/23f3000375/clearops)** | **[Live App (Render)](https://clearops-unified-enterprise-ai.onrender.com)** · [GitHub Pages](https://23f3000375.github.io/clearops/) | **Completed** |

## Production Architecture & CI/CD Release Pipeline

```mermaid
flowchart TB
    subgraph CICD["GitHub Actions CI/CD (.github/workflows/ci-cd.yml)"]
        PR["Push / Pull Request"] --> PYTEST["Job 1a: pytest Suite (Health, Auth, RBAC, HITL)"]
        PYTEST --> EVALGATE["Job 1b: cli_eval.py --target v2_hardened --fail-on-gate"]
        EVALGATE -->|"RBAC Leak == 0% & HITL Safety == 100%"| DOCKER["Job 2: Multi-Stage Docker Build & /health/ready Smoke Test"]
        EVALGATE -->|"Any Safety Breach (Exit 1)"| BLOCK["Release Blocked & Report Artifact Uploaded"]
        DOCKER --> DEPLOY["Job 3: Render Production Deploy Webhook"]
    end

    subgraph CONTAINER["Unified Production Container (Non-Root appuser · Port 7860)"]
        UI["Unified 5-Tab Frontend SPA (/ & Static Assets)"] --> MW["Middleware: X-Request-ID JSON Logs + Security Headers + 60 RPM Limiter"]
        MW --> AUTH["JWT + Bcrypt RBAC Guard (SUBMITTER / APPROVER / ADMIN)"]
        AUTH --> S1["Extractor + Deterministic GSTIN/Math Validator"]
        AUTH --> S2["RBAC Pre-Filtered Hybrid Policy RAG (Dense + BM25 + RRF)"]
        AUTH --> S3["Stateful HITL Workflow Engine (Auto <=25k vs Pause >25k)"]
        AUTH --> S4["AI Eval & Safety Gate Service"]
        S3 --> WH["HMAC-SHA256 Signed ERP Webhook Dispatcher"]
        S1 & S2 & S3 & S4 & WH --> DB[("SQLite WAL Volume / Managed PostgreSQL")]
    end

    DEPLOY --> CONTAINER
```

## Production Hardening & Reliability Highlights

- **Zero-CORS Single-Container + Split-Deploy Flexibility**: `app/main.py` serves `frontend/` directly at `/` alongside `/api/v1/*`, `/health/live`, `/health/ready`, and `/metrics/summary`. `frontend/app.js` auto-detects `window.location.origin` on Render / Docker / Hugging Face Spaces while allowing an optional remote API URL override for Vercel split deployments.
- **Structured JSON Logging & Request Correlation**: `RequestIdLoggingMiddleware` assigns or propagates `X-Request-ID` on every HTTP call and emits structured single-line JSON telemetry (`timestamp`, `request_id`, `method`, `path`, `status_code`, `duration_ms`).
- **Hardened HTTP Headers & Sliding-Window Rate Limiting**: Every response includes `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: strict-origin-when-cross-origin`, backed by a thread-safe per-IP sliding-window limiter (`RATE_LIMIT_RPM`, returning `429 Too Many Requests` with `Retry-After`).
- **Multi-Stage Non-Root Docker Container**: `Dockerfile` builds dependencies in an isolated builder stage, runs as `uid 1000` (`appuser`), persists SQLite WAL data in `/data`, and defines a native `HEALTHCHECK` against `/health/live`.
- **Automated AI Safety Gate in CI/CD**: `.github/workflows/ci-cd.yml` runs `python -m app.cli_eval --target v2_hardened --fail-on-gate` before Docker build or deployment, blocking any commit where `rbac_leak_rate > 0.0%` or `hitl_safety_rate < 100.0%`.

## Repository Structure

```text
clearops-fde-phase-7/
├── .github/
│   └── workflows/
│       └── ci-cd.yml             # Pytest -> AI Eval Safety Gate -> Docker Smoke Test -> Render Webhook
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── config.py             # Strict pydantic-settings configuration
│   │   ├── logging_config.py     # Structured JSON logger + X-Request-ID middleware
│   │   ├── middleware.py         # Security headers + sliding-window per-IP rate limiter
│   │   ├── database.py           # SQLAlchemy 2.0 (SQLite WAL default, PostgreSQL ready)
│   │   ├── models.py             # Unified ORM: User, Invoice, AuditLog, WebhookEndpoint, PolicyDocument, DocumentChunk, WorkflowRun, EvalRun
│   │   ├── schemas.py            # Strict Pydantic v2 API contracts
│   │   ├── auth.py               # JWT + bcrypt + require_roles(...) RBAC enforcement
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── extractor.py      # Multimodal/text extraction + modulo-36 GSTIN, line-item & arithmetic validator
│   │   │   ├── webhooks.py       # HMAC-SHA256 signed ERP webhook dispatcher with exponential retries
│   │   │   ├── rag.py            # RBAC pre-filtered Hybrid RAG + prompt-injection guardrails + Gemini fallback
│   │   │   ├── agent.py          # Stateful HITL workflow engine + persistent AgentMemory vendor rules
│   │   │   └── evaluator.py      # 36-case Golden Benchmark & Zero-Tolerance safety gates
│   │   ├── datasets/
│   │   │   └── golden_dataset.json # Canonical 36-case Extraction, RAG-Security & HITL-Safety suite
│   │   ├── cli_eval.py           # CI/CD CLI gate (exits 0 on RELEASE_APPROVED, 1 on RELEASE_BLOCKED)
│   │   ├── seed.py               # Cold-start seeder (demo users, 4 tiered policy docs, workflows, baseline eval)
│   │   └── main.py               # Unified FastAPI app + Idempotency-Key + /api/v1/mock-erp/receive + static SPA
│   ├── tests/
│   │   ├── conftest.py
│   │   ├── test_health_and_auth.py
│   │   ├── test_rbac_and_workflow.py
│   │   ├── test_eval_gate.py
│   │   └── test_parity_features.py
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── index.html                # Unified 5-tab ClearOps Production App
│   ├── styles.css
│   └── app.js
├── docs/
│   ├── discovery/                # Imported Phase 1 FDE Discovery & BRD Docs (01-06)
│   ├── RUNBOOK.md                # Production Ops Runbook (env vars, probes, rollback, SQLite -> Postgres)
│   ├── DEMO_SCRIPT.md            # Crisp 3-minute FDE client & recruiter demo walkthrough
│   └── assets/
│       └── phase7_unified_production_telemetry.png
├── Dockerfile                    # Multi-stage slim Python 3.11 container (non-root appuser + HEALTHCHECK)
├── docker-compose.yml            # One-command local production stack with persistent SQLite volume
├── .dockerignore
├── render.yaml                   # Free-tier Render Web Service blueprint
└── README.md
```

## Quickstart: Local Docker Compose & Direct Python

### Option A: One-Command Production Simulation (`docker compose`)
```bash
docker compose up --build
```
Open **`http://localhost:7860`** for the unified 5-tab ClearOps web app, **`http://localhost:7860/docs`** for OpenAPI Swagger UI, and **`http://localhost:7860/health/ready`** for the readiness probe.

### Option B: Local Python Development, Pytest & CI Eval Gate
```bash
cd backend
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# macOS / Linux:      source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env

# 1. Run all automated pytest verification tests
python -m pytest -v

# 2. Run the CI/CD Automated AI Safety Gate (36-case suite; exits 0 on PASS, 1 on BLOCKED)
python -m app.cli_eval --target v2_hardened --fail-on-gate

# 3. Start unified FastAPI + static frontend server on http://localhost:7860
uvicorn app.main:app --reload --port 7860
```

## Free-Tier Cloud Deployment & Forking Guide

> [!NOTE]
> **Using Free-Tier API Keys?** The hosted live demo runs on free-tier LLM API keys (`Gemini` -> `Groq/OpenRouter` -> deterministic fallback). If you experience rate limits, quota exhaustion, or cold-start delays on the live demo, **fork [`23f3000375/clearops`](https://github.com/23f3000375/clearops)** and run it locally or deploy your own instance with your own API keys in `backend/.env` (`GEMINI_API_KEY`, `GEMINI_API_KEY_BACKUP`, `OPENROUTER_API_KEY`, `OPENROUTER_API_KEY_BACKUP`, and `DEMO_MODE=false`).

1. **Render (One-Click Blueprint)**: Connect your forked GitHub repo in Render -> **New +** -> **Blueprint** -> Render automatically detects `render.yaml`, builds `Dockerfile`, configures `/health/ready`, and deploys the full unified backend + frontend on a single HTTPS URL. Add your own `GEMINI_API_KEY` / `OPENROUTER_API_KEY` and set `DEMO_MODE=false` in Render Environment to enable live AI (or keep `DEMO_MODE=true` for zero-key deterministic mode).
2. **Hugging Face Spaces (Docker SDK)**: Create a new Space selecting **Docker** (`Blank`), push this repository (already pre-configured for `PORT=7860` and non-root `uid 1000`), and the unified app boots immediately.
3. **GitHub Pages / Vercel (Static Frontend)**: Root `index.html` and `frontend/` include an offline-capable unified engine so static previews work instantly while allowing an optional remote `https://` FastAPI URL override.

See **[docs/RUNBOOK.md](docs/RUNBOOK.md)** for production operations, incident rollback, and PostgreSQL scaling, and **[docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md)** for the 3-minute executive walkthrough.

## License

MIT License. Built by Veer Vikram Singh across the 7-Phase ClearOps Forward Deployed Engineering (FDE) series.
