# 06 — 7-Week Technical Architecture & FDE Delivery Roadmap

ClearOps is architected to run reliably on a **free-tier / low-cost, open-source-friendly stack** (`<= $0.004` / `₹0.35` per invoice, `$0/month` fixed infra on developer/pilot tiers) with clean separation between **probabilistic LLM capabilities** (multimodal extraction + Policy RAG) and **deterministic code guarantees** (arithmetic, `GSTIN` checksums, RBAC metadata filtering, and LangGraph HITL state transitions).

---

## 1. High-Level System Architecture

```mermaid
flowchart LR
    subgraph Client["Frontend Workbench (Vercel)"]
        UI["Next.js 14 / React + TypeScript (Upload, Side-by-Side PDF Reviewer, Policy Copilot, Approval Queue)"]
    end

    subgraph API["Backend Core (Docker on GCP Cloud Run / Render)"]
        FA["FastAPI REST + SSE Gateway (JWT Auth, Multi-Tenant RBAC, Rate Limiter)"]
        LG["LangGraph Checkpointed Orchestrator (Intake -> Extract -> Verify -> RAG -> HITL Pause/Resume)"]
        DV["Deterministic Python Verifier (Line-Item Math, GSTIN Modulo-36, SHA-256 + Fuzzy Dedup, 7-Day Split Check)"]
    end

    subgraph Models["Model & Failover Layer"]
        GM["Gemini 2.5 Flash API (Primary Multimodal VLM Extraction + Embeddings)"]
        GQ["Groq API: Llama-3.3-70B (Fast Text/Policy RAG Reasoning & 429 Failover)"]
    end

    subgraph Storage["Persistence & Vector Store"]
        PG["PostgreSQL + pgvector (Neon / Supabase Free Tier; SQLite + Local Qdrant in Dev)"]
        OBJ["Encrypted Blob Store (Local Volume / Cloudflare R2 / Supabase Storage)"]
    end

    subgraph Ops["Observability & CI/CD"]
        LF["Langfuse Cloud Free Tier (Traces, Prompt Versions, Cost & Eval Scores)"]
        GHA["GitHub Actions CI (Pytest, 100-Doc Golden Eval Gate, Red-Team Injection Suite)"]
    end

    UI <-->|"HTTPS / JWT"| FA
    FA --> LG
    LG --> OBJ
    LG --> GM
    LG -->|"Fallback / Fast RAG"| GQ
    LG --> DV
    DV --> PG
    LG <-->|"Vector Clause Search + Checkpoints"| PG
    LG -.->|"Redacted OpenTelemetry Traces"| LF
    GHA -.->|"Regression Gate on PR"| FA
```

---

## 2. Production Stack & Free-Tier Cost Justification

| Layer | Technology Choice | Local Dev Mode | Live Cloud Deployment | Why Chosen (FDE Trade-Off) |
| :--- | :--- | :--- | :--- | :--- |
| **Frontend UI** | **React 18 / Next.js (App Router) + Tailwind CSS** | `localhost:3000` | **Vercel** (Hobby / Free Tier) | Zero-ops global CDN, instant PR preview deployments, responsive mobile receipt upload + split-pane PDF reviewer. |
| **Backend API** | **FastAPI (Python 3.11) + Pydantic v2** | Uvicorn + Docker Compose | **GCP Cloud Run** (scale-to-zero container) | Native async I/O, strict Pydantic v2 JSON validation, sub-second cold start in slim Python container. |
| **Workflow & HITL State** | **LangGraph** (`PostgresSaver` / `SqliteSaver`) | `SQLite` WAL file | `PostgreSQL` checkpoint tables | Native `interrupt_before` human approval gates, resumable thread IDs, and deterministic state replay on crashes. |
| **Relational + Vector DB** | **PostgreSQL 16 + `pgvector`** (optional **Qdrant** adapter) | SQLite + local Qdrant / Docker Postgres | **Neon** or **Supabase** Free Tier (`500 MB`) | Keeps relational `org_id` + `min_role_level` RBAC joins atomic with vector similarity search in one ACID transaction. |
| **Multimodal VLM & LLM** | **Gemini 2.5 Flash** (primary) + **Groq Llama-3.3-70B** (secondary) | Free API keys + mock deterministic fixture provider | Pay-as-you-go / Free quotas (`< $3/mo` at 700 bills) | Gemini 2.5 Flash handles skewed multi-script Indian/global invoice images natively; Groq provides `< 600ms` text/RAG reasoning and `429` failover. |
| **Observability & Evals** | **Langfuse** + Custom `evals/` CLI harness | Self-hosted or Cloud Hobby | **Langfuse Cloud** (50k observations/mo free) | Tracks exact token cost per invoice, prompt version hashes, latency `p95`, and human-edit correction diffs. |
| **Packaging & CI/CD** | **Docker + GitHub Actions** | `docker compose up` | Automated lint, unit tests, 100-doc eval check & deploy | Guarantees deterministic builds and blocks prompt/validator regressions before production merge. |

---

## 3. 7-Week Phase-by-Phase FDE Build Roadmap

| Phase | Week | Milestone Title | Concrete Engineering Deliverables | Exit Gate & Measurable Verification |
| :---: | :---: | :--- | :--- | :--- |
| **Phase 1** | **Week 1** | **Customer Discovery & Operational Specification** *(Complete)* | - Quantified BRD (`01-business-requirements.md`) with strict v1 out-of-scope boundaries.<br>- 3 operational personas & 18 discovery Q&As (`02-user-personas-and-interviews.md`).<br>- As-Is vs. To-Be Mermaid workflows & 12-row AI/HITL autonomy matrix (`03-workflows-as-is-vs-to-be.md`).<br>- Baseline-vs-Target KPI framework (`04-success-metrics-and-kpis.md`) & 10-case risk matrix (`05-risks-and-edge-cases.md`).<br>- Live static Discovery Portal (`index.html`) deployed via GitHub Pages. | Stakeholder sign-off on v1 boundaries, zero-silent-failure threshold (`0.88`), and `APPROVED_FOR_PAYOUT` non-custodial handoff. |
| **Phase 2** | **Week 2** | **Multimodal Document Extraction & Deterministic Verifier** | - FastAPI service scaffold + `InvoiceExtractionV1` Pydantic schema.<br>- Pre-flight image blur/resolution filter + `pdfplumber` hidden-text sanitizer.<br>- Gemini 2.5 Flash VLM extractor + RapidOCR/Groq fallback adapter.<br>- Pure-Python `DeterministicVerifier`: line-item arithmetic check, 15-char Indian `GSTIN` modulo-36 & `CGST/SGST` vs `IGST` state validator, `Sec 194C/194J` TDS base hint, `PRO_FORMA` detector, and `SHA-256` + 90-day fuzzy deduplicator. | `100%` Pydantic schema validity; `0.00%` false-negative escape on 30 seeded math/GSTIN/duplicate unit tests. |
| **Phase 3** | **Week 3** | **Role-Scoped Expense & Procurement Policy RAG** | - Heading-aware Markdown/PDF policy ingester tagging `org_id`, `clause_id`, `scope`, `effective_date`, and `min_role_level`.<br>- Hybrid retrieval (`pgvector` cosine + PostgreSQL `tsvector` BM25 RRF) with mandatory pre-retrieval RBAC `WHERE` filtering.<br>- `PolicyEvaluator` generating `COMPLIANT` / `NEEDS_EXCEPTION` / `NON_COMPLIANT` verdicts + deterministic substring/`clause_id` citation verifier.<br>- Interactive Policy Q&A endpoint for employees checking rules pre-spend. | `>= 98%` citation groundedness; `0.00%` confidential vendor chunk leakage across `SUBMITTER` RBAC test suite. |
| **Phase 4** | **Week 4** | **Stateful LangGraph Orchestration, RBAC & HITL Gates** | - Full LangGraph state machine (`Intake -> Extract -> Verify -> PolicyRAG -> ConfidenceRouter -> HITL Interrupt -> Export`) backed by PostgreSQL checkpoints.<br>- JWT auth + 4-role RBAC (`SUBMITTER`, `APPROVER`, `FINANCE_CONTROLLER`, `ADMIN`) + self-approval prevention guard.<br>- Rolling 7-day cumulative vendor/submitter velocity check to catch split-invoice threshold evasion.<br>- Reason-coded override API (`HTTP 422` without reason code + `>= 15 char` audit comment) & append-only `audit_events` ledger. | End-to-end stateful pause/resume across simulated container restarts; 100% enforcement of self-approval & split-bill escalation rules. |
| **Phase 5** | **Week 5** | **Golden Evaluation Suite, Red-Teaming & Langfuse Telemetry** | - Curate 100-document benchmark (`evals/golden_invoices_v1.jsonl`: clean digital PDFs, skewed/blurred Indian GST invoices, faded thermal cab/meal slips, multi-currency USD/SGD bills, pro-forma traps, and 25 prompt-injection/RBAC adversarial cases).<br>- Automated `pytest` + CLI eval scorecard reporting field exact-match, line-item F1, policy verdict F1, `p50`/`p95` latency, and cost/doc.<br>- Redacted PII/bank-account Langfuse tracing tracking human-edit field diffs. | CI Eval Gate green: Critical field accuracy `>= 94.5%`, Policy groundedness `>= 98.0%`, Injection/RBAC bypass `0.00%`, cost `<= $0.006/doc`. |
| **Phase 6** | **Week 6** | **Interactive Reviewer Workbench & Accounting Exports** | - Next.js Workbench UI: drag-and-drop batch uploader with instant `< 9.5s` submitter policy nudges.<br>- Split-pane Reviewer screen: zoomable PDF/image viewer on left, confidence-highlighted fields + cited policy clauses + 1-click fuzzy duplicate diff modal on right.<br>- 1-click `GREEN` Fast-Track batch verification queue + Founder Escalation inbox showing 90-day cumulative vendor spend.<br>- Schema-validated CSV/JSON export profiles for **Zoho Books**, **Tally Prime**, and **QuickBooks Online**. | Shadowed usability test: active review time `<= 1.5 min/doc`; exported CSV imports cleanly into Zoho Books sandbox without column errors. |
| **Phase 7** | **Week 7** | **Production Hardening, CI/CD & Live Cloud Deployment** | - Multi-stage slim Dockerfiles, `docker-compose.yml` one-command local spin-up, and GitHub Actions CI/CD pipeline.<br>- Rate limiting, idempotency locks (`org_id + file_sha256`), provider circuit-breaker load testing (50-invoice concurrent burst), and database migration scripts.<br>- Live deployment to **Vercel** (Frontend) + **GCP Cloud Run** (FastAPI/LangGraph) + **Neon `pgvector`** + seeded demo organization for live stakeholder walkthrough. | Live URL passing synthetic health checks: `p95 <= 9.5s`, unit cost `<= $0.004/doc`, critical field accuracy `>= 97.5%`, full FDE runbook & handoff docs published. |
