# 01 — Business Requirements Document (BRD): ClearOps v1

| Metadata | Detail |
| :--- | :--- |
| **Product** | ClearOps — AI Invoice, Expense Policy & Approval Copilot |
| **Engagement Phase** | Phase 1 of 7: Customer Discovery & Operational Scoping |
| **Target Segment** | Small Businesses, Digital/Consulting Agencies, and Seed–Series B Startups (20–150 headcount; 250–1,500 bills/month) |
| **Document Status** | Baseline Approved for Phase 2 Extraction Prototyping |
| **Owner** | Senior Forward Deployed Engineer (FDE) |

---

## 1. Problem Statement & Quantified Operational Pain

Across discovery shadowing with **6 SMBs, agencies, and growth startups** (14 stakeholder interviews and 412 audited historical payable/reimbursement packets across INR, USD, EUR, and GBP), finance and operations teams run Accounts Payable (AP) and employee Travel & Expense (T&E) on a brittle patchwork of Gmail, WhatsApp forwards, Slack DMs, shared Google Drive folders, and manual spreadsheet staging before booking entries into Zoho Books, Tally Prime, or QuickBooks Online.

Four measurable operational bottlenecks emerged:

1. **Manual Data Entry & Verification Overhead (`11.4 min / document` median)**
   - Operations and finance associates manually open every PDF or mobile photo, transcribe **14–19 fields** (vendor legal name, invoice number, invoice date, due date, currency, line items, `HSN/SAC` codes, pre-tax subtotal, `CGST`/`SGST`/`IGST` or VAT/sales tax, `TDS` section deduction, and grand total), visually check whether a 15-character Indian `GSTIN` or US `EIN` is present and valid, and cross-check line-item arithmetic.
   - At 600 documents/month, a single organization burns **114+ skilled finance hours every month** purely on clerical triage and keying.

2. **Arithmetic, Tax-Split & Duplicate Payout Errors (`4.8% error rate`; `1.3% duplicate payout rate`)**
   - **4.8% of audited bills** contained concrete discrepancies missed during rushed month-end processing: interstate vendors charging `CGST + SGST` instead of `IGST`, `TDS` (`Sec 194C` 1%/2% or `Sec 194J` 10%) mistakenly computed on the GST-inclusive total rather than the pre-tax base, or pro-forma quotations booked as final tax invoices.
   - **1.3% of vendor invoices were paid twice** within a 45-day window—most commonly when a vendor emailed a PDF invoice to `accounts@company.com` and simultaneously sent a WhatsApp image of the same bill to an agency Account Director who uploaded it as an urgent project payout.

3. **Delayed Vendor Payouts & Locked Input Tax Credit (`6.2 business days` median turnaround; `p90 = 14.5 days`)**
   - Approval requests stall in Slack threads and email chains because approvers lack inline policy context (e.g., *"Is this ₹72,000 contractor bill within the Q4 project cap, and did they include a valid GSTIN?"*).
   - Delayed bookings push vendor tax invoices past monthly `GSTR-2B` reconciliation cutoffs, deferring **18% Input Tax Credit (ITC)** claims by 30–60 days and triggering cloud/SaaS vendor service suspensions on expired or over-limit cards.

4. **Silent Expense Policy Violations (`14.2% policy leakage rate`)**
   - Written PDF/Notion spend policies exist, but finance teams rarely enforce clause-level rules on every receipt under time pressure.
   - Audited leakage included hotel folios bundling non-reimbursable minibar/alcohol charges, team dinner claims split across two receipts to stay below the ₹2,500/person receipt review threshold, domestic flights booked `< 7 days` before departure without VP waiver, and auto-renewed USD SaaS tools exceeding seat budgets.

---

## 2. V1 Scope Boundaries: In-Scope vs. Explicitly Out-of-Scope

To ship a live, auditable production system within **7 weekly FDE phases** without regulatory or financial blast-radius creep, v1 enforces strict scope boundaries.

### 2.1 In-Scope for ClearOps v1 (Weeks 1–7)

- **Multi-Format Document Ingestion**: Upload via web workbench (drag-and-drop batch PDF, PNG, JPEG, WEBP up to 15 MB/file, 10 pages max per invoice) with document classification (`TAX_INVOICE`, `REIMBURSEMENT_RECEIPT`, `PRO_FORMA_OR_QUOTE`, `CREDIT_NOTE`, `UNSUPPORTED`).
- **Hybrid VLM/OCR Extraction + Deterministic Verification**: Structured extraction into a versioned Pydantic schema, followed by deterministic Python validators for line-item sum checks, tax-rate math, `GSTIN` 15-character format & modulo-36 checksum verification, currency normalization, and exact (`SHA-256`) + semantic fuzzy duplicate detection (`vendor_tax_id + normalized_invoice_no + amount + ±7 day window`).
- **Clause-Grounded Policy RAG**: Ingestion of tenant markdown/PDF expense, travel, and vendor procurement policies into `pgvector`/Qdrant with section-aware chunking, metadata filtering (`doc_access_tier`, `department`, `effective_date`), and cited `PASS` / `SOFT_WARN` / `HARD_VIOLATION` verdicts quoting exact policy section IDs.
- **Role-Based Stateful HITL Approval Workflows**: LangGraph state machine enforcing tiered routing (`Submitter` -> `Department Manager` -> `Finance Controller` -> `Founder/Admin` based on amount, currency, and risk flags) with mandatory human sign-off, reason-coded overrides, and rejection feedback loops.
- **Accounting-Ready Export & Audit Ledger**: Immutable append-only event log per document plus one-click CSV/JSON batch export formatted for **Zoho Books**, **Tally Prime**, and **QuickBooks Online** import templates.
- **Automated Evaluation & Observability Harness**: 100-document golden dataset covering clean, noisy, handwritten, Indian GST, and multi-currency SaaS bills evaluated in CI alongside Langfuse trace telemetry.

### 2.2 Explicitly Out-of-Scope for ClearOps v1 (What We Will NOT Build Yet)

| Out-of-Scope Capability | Why Excluded in v1 | Target Phase / Workaround |
| :--- | :--- | :--- |
| **1. Direct Bank Payout Execution (NEFT / RTGS / UPI / ACH / Wire)** | Holding payout credentials or initiating irrevocable bank transfers introduces custodial regulatory compliance and catastrophic financial blast radius on extraction bugs. | **v2+** — v1 terminates at `APPROVED_FOR_PAYOUT` and exports bank/ERP batch files for human upload in RazorpayX, ICICI Corporate, Mercury, or Wise. |
| **2. Live Two-Way ERP OAuth Write-Back** | Real-time ledger sync across custom Tally XML local servers, Zoho chart-of-accounts permutations, and QuickBooks sandboxes would consume 4+ weeks of integration edge cases. | **v2** — v1 ships deterministic, schema-validated CSV/JSON export profiles for Zoho Books, Tally Prime, and QuickBooks Online. |
| **3. Government Tax Portal Filing (`GSTR-1`, `GSTR-3B`, `26Q` TDS)** | Direct GSTN/TRACES portal filing requires GSP licensing and statutory CA sign-off workflows beyond operational AP triage. | **Out of Product Boundary** — ClearOps flags missing/invalid GSTINs and calculates suggested TDS sections for CA review. |
| **4. Payroll, Contractor Equity, or Corporate Card Issuing** | Governed by separate employment tax and banking rails rather than invoice/receipt policy verification. | **Out of Product Boundary** — Restrict v1 strictly to vendor AP bills and employee T&E reimbursements. |
| **5. Native iOS / Android Mobile Apps** | App Store review cycles slow weekly FDE iteration with zero discovery advantage over mobile-responsive web uploads. | **v2+** — v1 uses a mobile-responsive Next.js upload view for camera receipt capture. |
| **6. Autonomous External Vendor Email Rejections** | Allowing an LLM to email external suppliers autonomously risks relationship damage if a legitimate bill is misclassified. | **Permanent Guardrail** — AI drafts rejection reasons internally; a human Finance Controller triggers any external notification. |

---

## 3. Functional Requirements

### 3.1 Document Extraction & Deterministic Validation (`FR-EXT`)

| ID | Requirement Specification | Acceptance Criteria |
| :--- | :--- | :--- |
| **FR-EXT-01** | Ingest single or multi-page PDFs (digital text layer or scanned raster) and mobile images (JPEG/PNG/WEBP) up to 15 MB. | Rejects encrypted/corrupt files within `< 1.0s` with actionable error code (`ERR_ENCRYPTED_PDF`, `ERR_LOW_RESOLUTION`). |
| **FR-EXT-02** | Classify document type before field extraction (`TAX_INVOICE`, `RECEIPT`, `PRO_FORMA_QUOTE`, `PURCHASE_ORDER`, `OTHER`). | `PRO_FORMA_QUOTE` and `PURCHASE_ORDER` are automatically blocked from direct payout approval unless linked to a final invoice or explicitly overridden by Finance. |
| **FR-EXT-03** | Extract canonical header & line-item schema (`vendor_name`, `vendor_tax_id`, `customer_tax_id`, `invoice_number`, `invoice_date`, `due_date`, `currency`, `subtotal`, `tax_breakdown[]`, `tds_applicable_hint`, `grand_total`, `line_items[]`) with per-field confidence `[0.0, 1.0]` and bounding/page provenance. | 100% of pipeline outputs conform to `InvoiceExtractionV1` Pydantic schema; invalid LLM JSON retries max once before routing to `MANUAL_REVIEW`. |
| **FR-EXT-04** | Execute deterministic post-extraction checks in pure Python (never delegated to LLM arithmetic): `sum(line_items) == subtotal`, `subtotal + sum(taxes) - discount == grand_total` (within `±0.50` minor rounding tolerance), and 15-char Indian `GSTIN` regex + modulo-36 check digit verification. | Any math delta `> 0.50` or invalid `GSTIN` check digit attaches a structured `DETERMINISTIC_MISMATCH` flag and prevents fast-track routing. |
| **FR-EXT-05** | Detect duplicate submissions across channels using two layers: (a) exact file `SHA-256` hash, and (b) composite fuzzy key (`normalized_vendor_name/tax_id` + `alphanumeric_invoice_no` + `grand_total ± 1%` within `90 days`). | Flags exact duplicates with `HARD_BLOCK` and fuzzy matches with `POTENTIAL_DUPLICATE` linking directly to the prior submission ID and timestamp. |

### 3.2 Authentication, Multi-Tenancy & RBAC (`FR-AUTH`)

| ID | Requirement Specification | Acceptance Criteria |
| :--- | :--- | :--- |
| **FR-AUTH-01** | Authenticate users via JWT session tokens (email/OTP or Google Workspace OAuth) scoped strictly to an `org_id` tenant boundary. | Every SQL query and vector search enforces mandatory `WHERE org_id = :current_org_id` row-level filtering. |
| **FR-AUTH-02** | Enforce four granular RBAC roles: `SUBMITTER` (upload & view own submissions), `APPROVER` (review & approve assigned department/project queue), `FINANCE_CONTROLLER` (full org queue, tax/GL edits, policy corpus upload, ERP export), and `ADMIN` (threshold configuration, user roles, final high-value sign-off). | Role-violation API attempts return `HTTP 403` and record a security audit event; submitters cannot approve their own submissions (`submitter_id != approver_id` self-approval guard). |

### 3.3 Expense & Procurement Policy RAG (`FR-RAG`)

| ID | Requirement Specification | Acceptance Criteria |
| :--- | :--- | :--- |
| **FR-RAG-01** | Parse and index tenant policy documents (Markdown/PDF) by structural heading hierarchy, preserving `policy_id`, `version`, `effective_date`, `section_code`, and `min_role_visibility` metadata. | Confidential procurement addenda (`min_role_visibility = FINANCE_CONTROLLER`) are never retrieved or quoted in `SUBMITTER`-facing explanations. |
| **FR-RAG-02** | Evaluate every extracted invoice/receipt against retrieved policy clauses + structured threshold rules, returning a structured `PolicyEvaluation` (`COMPLIANT`, `NEEDS_EXCEPTION_APPROVAL`, `NON_COMPLIANT`) with verbatim `clause_id` and quoted span. | Zero uncited policy rejections: if retrieved chunks fall below similarity/rerank threshold or lack a matching `clause_id` in the active corpus, the system outputs `POLICY_UNSPECIFIED_ROUTE_TO_HUMAN` instead of inventing a rule. |
| **FR-RAG-03** | Detect split-transaction policy evasion across rolling windows (e.g., multiple receipts from the same submitter + merchant category on the same calendar day whose sum exceeds per-diem or approval thresholds). | Aggregates same-day/same-vendor submissions per user and evaluates both single-document and rolling-window caps. |

### 3.4 Human-in-the-Loop (HITL) Approvals & Auditability (`FR-HITL`)

| ID | Requirement Specification | Acceptance Criteria |
| :--- | :--- | :--- |
| **FR-HITL-01** | Route every processed submission into a checkpointed LangGraph state (`QUEUED_FAST_TRACK`, `AWAITING_DEPT_APPROVAL`, `AWAITING_FINANCE_REVIEW`, `AWAITING_ADMIN_ESCALATION`, `NEEDS_SUBMITTER_CLARIFICATION`, `APPROVED_FOR_PAYOUT`, `REJECTED`). | No invoice reaches `APPROVED_FOR_PAYOUT` without at least one authenticated human approval click (even high-confidence `GREEN` fast-track items use 1-click verified human batch sign-off in v1). |
| **FR-HITL-02** | Provide side-by-side Workbench UI showing original PDF/image viewer alongside extracted fields, highlighted math/duplicate/policy badges, cited policy clause text, and inline field correction with mandatory edit audit trail. | Any human edit to an extracted field records `(field_name, ai_value, human_value, editor_id, timestamp)` for downstream extraction accuracy telemetry. |
| **FR-HITL-03** | Require structured reason codes and free-text justification (`>= 15 chars`) whenever an Approver or Admin overrides a `NON_COMPLIANT` policy flag or `POTENTIAL_DUPLICATE` warning. | Override attempts without reason code and comment are rejected at the API schema layer (`HTTP 422`). |

### 3.5 Continuous Evaluation & Regression Gate (`FR-EVAL`)

| ID | Requirement Specification | Acceptance Criteria |
| :--- | :--- | :--- |
| **FR-EVAL-01** | Maintain a versioned golden evaluation suite (`evals/golden_invoices_v1.jsonl`, `N >= 100` cases across clean digital PDFs, blurred Indian GST bills, thermal cab/meal receipts, multi-currency SaaS invoices, duplicates, and adversarial prompt-injected PDFs). | Offline CLI runner computes field-level exact match, numeric tolerance match, duplicate precision/recall, policy verdict accuracy, and citation groundedness, failing regression checks if critical accuracy drops below gates defined in `04-success-metrics-and-kpis.md`. |

---

## 4. Non-Functional Requirements (`NFR`)

| ID | Category | Concrete Target & Engineering Constraint |
| :--- | :--- | :--- |
| **NFR-01** | **End-to-End Latency** | Single-page invoice ingestion -> extraction -> deterministic validation -> Policy RAG check completes in **`p50 <= 4.5s`** and **`p95 <= 9.5s`**. Multi-page PDFs (2–5 pages) complete in **`p95 <= 16.0s`**. Interactive HITL approval actions respond in **`p95 <= 300ms`**. |
| **NFR-02** | **Zero-Silent-Failure Confidence Gates** | System must **never silently pass low-confidence or unverified outputs**. Escalate automatically to `AWAITING_FINANCE_REVIEW` with highlighted field warnings whenever: (a) any critical field (`vendor_tax_id`, `invoice_number`, `grand_total`, `currency`) has confidence `< 0.88`, (b) deterministic math check fails by `> 0.50` units, (c) Policy RAG citation span fails substring/chunk-ID verification, or (d) primary + fallback LLM calls time out. |
| **NFR-03** | **Free-Tier / Low-Cost Cloud Economics** | Unit AI + compute inference cost must stay **`<= $0.004` (`~₹0.35`) per processed invoice** using Gemini 2.5 Flash (multimodal primary) and Groq Llama-3.3-70B (text/RAG fallback), hosted within free/hobby-compatible tiers: Vercel (Next.js frontend), GCP Cloud Run / Render Docker container (FastAPI + LangGraph), Neon/Supabase PostgreSQL + `pgvector` (`<= 500 MB` DB tier), and Langfuse Cloud free hobby tier. |
| **NFR-04** | **Data Privacy & PII/Secret Redaction** | Mask bank account numbers (`IFSC`/`IBAN`/routing numbers beyond last 4 digits), employee personal phone numbers, and card PANs via deterministic regex redaction **before** sending text chunks to external LLM text endpoints or logging traces to Langfuse. Never use customer invoices for provider model training (zero-data-retention API settings where supported). |
| **NFR-05** | **Idempotency & Fault Recovery** | Every upload request carries a deterministic `idempotency_key` (`org_id + sha256(file_bytes)`). Network retries or browser refreshes resume from the latest persisted LangGraph SQLite/Postgres checkpoint without re-billing LLM tokens or creating duplicate rows. |
| **NFR-06** | **Audit Retention & Reproducibility** | Every approval decision logs the exact `model_id`, `prompt_version_hash`, `policy_corpus_version`, and deterministic validator version so any historical approval decision can be replayed identically during financial audits. |
