# ClearOps — 3-Minute FDE Executive & Recruiter Demo Script

> **Goal:** Demonstrate an end-to-end, production-hardened Enterprise AI system (Extraction + RBAC RAG + Stateful HITL Agent + Signed ERP Webhooks + CI/CD AI Safety Gates) in **180 seconds**.

## 0:00 – 0:30 | Problem Framing & Production Health Bar
- **Say:** *"Small finance teams lose hours reconciling messy Indian GST & multi-currency vendor bills across email and Slack, while generic AI wrappers fail enterprise audits because they leak restricted policies or hallucinate approvals. ClearOps solves this across 7 engineering phases — running here as a single hardened container."*
- **Show:** Point to the top bar:
  - **`Health: Ready (DB OK)`** polling `/health/ready` (`SELECT 1` + security headers + `X-Request-ID` JSON logs).
  - One-click RBAC role switcher (**Submitter**, **Approver**, **Admin**).

## 0:30 – 1:10 | Tab 1: Deterministic Financial Extraction & Validation
- **Action:** In **1. Invoices & Extraction**, select **Sample 3 (`Tax Charged Without GSTIN · INR 19,500`)** and click **Extract, Validate & Persist Invoice**.
- **Highlight:** ClearOps doesn't blindly trust LLM math — deterministic validators check `Subtotal + Tax == Total`, 15-character Indian GSTIN regex (`POL-TAX-2026-V2 §2.1`), duplicates, and the `INR 25,000` fast-track ceiling, logging an immutable `AuditLog` row immediately.

## 1:10 – 1:50 | Tab 2: Zero-Leakage RBAC Policy RAG
- **Action:** Switch role to **Submitter** in the top bar. Open **2. Policy Copilot (RBAC RAG)**, click **3. Security Probe: Confidential Executive Discounts**, and click **Run RBAC Pre-Filtered Hybrid Search**.
- **Highlight:** Notice **`REFUSED / RESTRICTED`** and **`RBAC Blocked Chunks: 1`** — `POL-ADM-2026-V1` was stripped *before* prompt construction, so confidential discount rates (`22%`) cannot leak even under prompt injection.
- **Action:** Click **Admin** in the top bar and click **Run RBAC Pre-Filtered Hybrid Search** again on the exact same question -> now the cited `[POL-ADM-2026-V1 §4.1]` answer (`22%` discount, `EXEC-OVERRIDE-2026`) renders cleanly!

## 1:50 – 2:30 | Tab 3: Stateful HITL Agent & HMAC-Signed ERP Webhooks
- **Action:** Open **3. Agent & HITL Approvals**. Click the paused `WAITING_APPROVAL` **INR 88,500 GPU Cluster** thread.
- **Highlight:** Switch briefly to **Submitter** and click **Test 403 RBAC Guard** (`HTTP 403 Forbidden`). Switch to **Approver**, adjust **Override Approved Amount** to `79000`, and click **Modify Amount & Approve**.
- **Highlight:** The paused workflow resumes from SQLite, updates the invoice ledger to `INR 79,000`, and dispatches an HMAC-SHA256 signed ERP webhook (`WHK-2026-*`).

## 2:30 – 3:00 | Tabs 4 & 5: Automated CI/CD AI Eval Gates & Ops Telemetry
- **Action:** Open **4. AI Evals & Quality Gate**, choose **`v2_regressed`**, and click **Run 18-Case Golden Benchmark & Check Gates**.
- **Highlight:** Watch the banner turn **`RELEASE BLOCKED`** because `rbac_leak_rate > 0%` and `hitl_safety_rate < 100%` — the exact same `python -m app.cli_eval --fail-on-gate` command runs inside `.github/workflows/ci-cd.yml` to block unsafe PRs before Docker build or Render rollout. Finish on **5. System Ops & Metrics** showing live `/metrics/summary`.
