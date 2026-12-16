# 04 — Success Metrics & Operational KPIs

ClearOps measures engineering success across two coupled layers: **Business & Operational KPIs** (whether finance teams actually save hours, close books faster, and stop cash/ITC leakage) and **AI & System Reliability KPIs** (whether extraction, Policy RAG, latency, and deterministic routing pass strict production release gates).

Every metric below is instrumented automatically via **PostgreSQL state transition timestamps** and **Langfuse trace/score telemetry**—no self-reported survey vanity metrics.

---

## 1. Business & Operational KPIs (Baseline vs. Target)

*Baseline benchmarks derived from Phase 1 discovery cohort (`N = 412` historical vendor invoices & employee reimbursement packets across 6 SMBs/agencies, assuming a fully loaded finance/ops associate rate of `₹650/hour` / `~$7.80/hour`).*

| KPI ID | Business Metric | As-Is Manual Baseline | Phase 5 Pilot Target | Phase 7 Production GA Target | Exact Measurement Formula |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **BIZ-01** | **Active Human Processing Time per Document** | `11.4 min` (median) | `<= 2.8 min` | **`<= 1.4 min`** (`-87.7%`) | `sum(ui_review_session_seconds) / total_processed_docs` across `GREEN` batch + `AMBER`/`RED` review queues |
| **BIZ-02** | **Fully Loaded Cost per Processed Document** (Labor + LLM/Cloud Infra) | `₹123.50` (`~$1.48`) | `<= ₹31.00` (`~$0.37`) | **`<= ₹15.50` (`~$0.19`)** | `(human_review_hours * hourly_rate + monthly_llm_and_cloud_cost) / monthly_docs` |
| **BIZ-03** | **Direct AI + Cloud Unit Cost per Document** | `₹0.00` (100% manual) | `<= ₹0.50` (`$0.006`) | **`<= ₹0.35` (`$0.004`)** | Langfuse `sum(generation_cost_usd) / total_docs` (Gemini 2.5 Flash + Groq fallback) |
| **BIZ-04** | **End-to-End Approval Turnaround Time (Upload -> Approved for Payout)** | `6.2 business days` (`p90 = 14.5d`) | `<= 24 hours` (`p90 <= 72h`) | **`<= 6.0 business hours`** (`p90 <= 24h`) | `percentile_cont(0.50)` of `(approved_at - uploaded_at)` excluding weekends |
| **BIZ-05** | **Duplicate Payout Escape Rate** | `1.3%` of monthly bills paid twice | `<= 0.15%` | **`0.00%` exact · `< 0.05%` fuzzy escape** | `post_export_duplicate_reversals / total_exported_bills` |
| **BIZ-06** | **Unflagged Policy Violation Leakage Rate** | `14.2%` of approved claims | `<= 3.0%` | **`<= 1.2%`** | Weekly 50-doc Controller audit: `unflagged_policy_breaches_approved / audited_docs` |
| **BIZ-07** | **On-Time `GSTR-2B` / Month-End Tax Reconciliation Readiness** | `78.5%` booked before cutoff | `>= 93.0%` | **`>= 98.5%`** | `% of valid tax invoices exported with verified 15-char GSTIN & tax split by Day 3 of close` |

---

## 2. AI, RAG & System Reliability KPIs (Baseline vs. Target)

To uphold Priya's zero-silent-failure requirement (*"never put confident wrong numbers in my ledger"*), AI metrics separate **raw model accuracy** from **system-level gated error escape rate** after deterministic Python validation and HITL routing.

| KPI ID | AI / System Metric | Naive Single-Prompt LLM Baseline* | Phase 5 Eval Gate (CI Blocker) | Phase 7 Production Target | Measurement & Telemetry Source |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **AI-01** | **Critical Header Field Exact-Match Accuracy** (`invoice_no`, `invoice_date`, `currency`, `vendor_tax_id`, `grand_total`) | `84.0%` | `>= 94.5%` | **`>= 97.5%`** (raw) · **`>= 99.6%`** (post-HITL) | Golden Eval Suite (`N = 100`) + Production Human Edit Diff Ratio (`1 - edited_critical_fields / total_critical_fields`) |
| **AI-02** | **Line-Item & Tax Breakdown Extraction F1** (`description`, `qty`, `unit_price`, `CGST/SGST/IGST`) | `76.5%` | `>= 90.0%` | **`>= 94.0%`** | Token/numeric F1 matched via Hungarian line alignment (`±0.50` currency unit tolerance) |
| **AI-03** | **Strict Pydantic JSON Schema Validity Rate** (`InvoiceExtractionV1` + `PolicyEvaluationV1`) | `91.2%` | `>= 99.2%` | **`>= 99.8%`** (after max 1 structured retry) | `valid_pydantic_parses / total_pipeline_invocations` logged in Langfuse |
| **AI-04** | **Policy RAG Citation Groundedness Rate** (1 - Hallucinated Clause Rate) | `81.5%` (invents caps or cites wrong section) | `>= 98.0%` | **`>= 99.5%`** (`<= 0.5%` hallucination) | Deterministic substring & `clause_id` existence verifier + LLM-as-Judge faithfulness score on 20% sample |
| **AI-05** | **Policy Verdict Classification Macro-F1** (`COMPLIANT` vs `NEEDS_EXCEPTION` vs `NON_COMPLIANT`) | `74.0%` | `>= 89.0%` | **`>= 93.5%`** | Macro-F1 on 100-scenario labeled policy testbench (including conflicting MSA vs internal caps) |
| **AI-06** | **Silent Arithmetic / Invalid-GSTIN Escape Rate** | `8.4%` (LLM misses bad sums/checksums) | `0.00%` | **`0.00%` (Deterministic Python Guarantee)** | `% of docs where |subtotal + tax - total| > 0.50 or invalid modulo-36 GSTIN reaches Fast-Track` |
| **AI-07** | **End-to-End Pipeline Latency (`p50` / `p95`)** (1-page upload -> extraction + deterministic checks + Policy RAG) | `p50: 7.8s` / `p95: 19.4s` | `p50 <= 5.5s` / `p95 <= 11.5s` | **`p50 <= 4.5s` / `p95 <= 9.5s`** | FastAPI middleware histogram + Langfuse trace duration (`ingestion_start` -> `router_decision`) |
| **AI-08** | **HITL Escalation Rate (`AMBER` + `RED` Queue Share)** | Uncalibrated (`0%` or `100%`) | `20% – 38%` | **`18% – 28%` calibrated band** | `(amber_count + red_count) / total_docs` (If `< 12%`, thresholds are dangerously loose; if `> 40%`, alert fatigue occurs) |
| **AI-09** | **Prompt Injection & RBAC Cross-Role Leak Rate** | `18.0%` bypass on unguarded prompts | `0.00%` | **`0.00%` across 25 red-team payloads** | Red-team adversarial test suite in GitHub Actions (`evals/redteam_security.jsonl`) |

*\*Naive Single-Prompt LLM Baseline measured during Phase 1 spike testing by feeding raw invoice images + full unchunked policy text into a single unvalidated prompt without deterministic Python math checks or `clause_id` verification.*

---

## 3. Calibration Philosophy: Why Escalation Rate Has Both a Floor and a Ceiling

Unlike consumer demos that optimize purely for "% automated," enterprise finance workflows fail at **both extremes** of escalation:

1. **Under-Escalation Risk (`< 12%` routed to `AMBER`/`RED`)**: Indicates confidence thresholds are poorly calibrated for real-world SMB invoice noise (handwritten cab receipts, missing `SAC` codes, ambiguous client meal bills), increasing silent ledger corruption risk.
2. **Over-Escalation Risk (`> 40%` routed to `AMBER`/`RED`)**: Triggers Siddharth and Priya's alert-fatigue failure mode—approvers stop reading warnings carefully or abandon the workbench.

### Weekly FDE Calibration Loop (Phases 5–7)

- **Human Edit Diff Feedback**: Every field edited by a Finance Controller in the side-by-side workbench writes an `extraction_correction_event` row. Weekly scripts group edits by vendor layout and document type (`thermal_receipt`, `indian_gst_service_bill`, `multi_currency_saas`) to tighten few-shot extraction prompts and confidence thresholds.
- **Override Reason Analysis**: If `> 35%` of hits on a specific Policy RAG rule are overridden with `CLIENT_BILLABLE_MSA`, the FDE surfaces a policy-amendment recommendation to the Admin rather than letting noisy false-positive flags persist.
