# 03 — Operational Workflows: "As-Is" Manual vs. "To-Be" AI-Assisted

This document maps the current fragmented Accounts Payable & T&E workflow observed during Phase 1 shadowing (**As-Is**) against the checkpointed ClearOps LangGraph + HITL architecture (**To-Be**), explicitly defining the boundary between autonomous AI execution and mandatory human control.

---

## 1. Current Manual Workflow ("As-Is")

In the baseline workflow, documents enter through 3+ uncoordinated channels with zero intake validation. Context loss between submitters, department heads, and finance creates multi-day ping-pong loops and silent ledger errors.

```mermaid
flowchart TD
    subgraph Intake["Fragmented Multi-Channel Intake"]
        A1["Vendor Emails PDF to accounts@"]
        A2["Employee / Vendor Sends Photo on WhatsApp"]
        A3["Month-End Batch Dump in Shared Drive + Google Form"]
    end

    A1 --> B["Ops Associate Downloads & Renames Files Manually (2.5 min)"]
    A2 --> B
    A3 --> B

    B --> C{"Readable & Complete?"}
    C -->|"Missing GSTIN / Blurry Photo / Pro-Forma"| D["Bottleneck 1: Slack / Email Chase Loop with Submitter (1–4 Days Delay)"]
    D --> B

    C -->|"Readable"| E["Bottleneck 2: Manual Keying of 14–19 Fields into Tracker Sheet (5.5 min)"]
    E --> F["Bottleneck 3: Ad-Hoc Visual Math, GST Split & Memory-Based Policy Check (3.4 min)"]

    F --> G{"Policy or Cap Doubt?"}
    G -->|"Yes (Unclear Cap / SOW)"| H["Bottleneck 4: Context-Free Slack Ping to Dept Head / Founder (2–6 Days Delay)"]
    H --> I{"Informal Thumbs-Up?"}
    I -->|"No"| J["Manual Email / Slack Rejection to Submitter"]
    I -->|"Yes (Unlogged in Audit Trail)"| K["Manual Re-Entry into Zoho Books / Tally / QuickBooks"]

    G -->|"Assumed OK (14.2% Silent Policy Leakage)"| K
    K --> L["Payout Batch Upload (1.3% Duplicate Payout Risk & Missed GSTR-2B ITC)"]
```

### Quantified "As-Is" Bottleneck Breakdown

| Bottleneck Stage | Median Active Touch Time | Calendar Wait Time | Dominant Failure Mode |
| :--- | :---: | :---: | :--- |
| **1. Multi-Channel Collection & Chasing** | `2.5 min` | `1.0 – 4.0 days` | Cropped WhatsApp photos missing `GSTIN`/billing entity; pro-forma quotes mixed with tax bills. |
| **2. Manual Field Transcription** | `5.5 min` | `0.5 – 2.0 days` | Transposition typos on invoice numbers (`INV-204` vs `INV-240`), wrong pre-tax vs post-tax base. |
| **3. Manual Tax & Policy Verification** | `3.4 min` | `0.5 – 1.5 days` | `CGST+SGST` vs `IGST` state mismatch missed; hotel folio non-reimbursable line items overlooked. |
| **4. Slack/Email Approval Ping-Pong** | `1.5 min` | `2.0 – 6.0 days` | Approver lacks cumulative vendor spend & policy clause context; Slack `👍` leaves zero audit trail. |
| **Total Baseline Per Document** | **`11.4 min` (median)** | **`6.2 business days`** | **`4.8%` ledger/tax error rate · `1.3%` duplicate payouts · `14.2%` policy leakage** |

---

## 2. Proposed ClearOps AI-Assisted Workflow ("To-Be")

ClearOps replaces unvalidated inbox triage with a **synchronous `< 9.5s` (`p95`) ingestion-to-policy pipeline** backed by deterministic Python validators and a **persisted LangGraph HITL state machine**. AI performs extraction, arithmetic/checksum verification, duplicate matching, and clause-cited policy checks; humans retain 100% authority over final payout sign-off and exception overrides.

```mermaid
flowchart TD
    U["Unified Upload Portal / Forwarded Attachment (PDF, JPEG, PNG)"] --> G1["Stage 1: Intake Guard & Exact SHA-256 File Hash Check"]

    G1 -->|"Exact Byte Duplicate"| B1["Hard Block: Duplicate File Linked to Original Submission ID"]
    G1 -->|"New File Bytes"| EXT["Stage 2: Multimodal VLM/OCR Extraction (Strict Pydantic InvoiceExtractionV1)"]

    EXT --> CLS{"Doc Class Check"}
    CLS -->|"Pro-Forma / Quote / PO"| B2["Hold Queue: Flag as Non-Payable Quote (Requires Final Tax Invoice or Controller Override)"]
    CLS -->|"Tax Invoice / T&E Receipt"| DET["Stage 3: Deterministic Python Verifier (Line-Item Sum, Tax Split, GSTIN Checksum, 90-Day Fuzzy Duplicate, Rolling Split-Bill Check)"]

    DET --> RAG["Stage 4: Role-Scoped Policy RAG (pgvector Clause Retrieval + Citation Span Grounding Check)"]

    RAG --> RTR{"Stage 5: Confidence & Risk Router"}

    RTR -->|"GREEN: All Conf >= 0.88 + Math Exact + Zero Duplicate + Policy COMPLIANT + Amount <= Tier-1 Cap"| H1["HITL Gate A: 1-Click Finance Fast-Track Batch Verification Queue"]

    RTR -->|"AMBER: Conf < 0.88 OR Soft Policy Exception OR Fuzzy Duplicate Match OR Tier-2 Amount"| H2["HITL Gate B: Side-by-Side Exception Workbench (Dept Approver + Finance Review)"]

    RTR -->|"RED: Hard Policy Violation OR Split-Bill Evasion OR Amount > Founder Cap (e.g. INR 50k / USD 600)"| H3["HITL Gate C: Mandatory Escalation Gate (Admin / Founder Approval + Reason-Coded Audit Note)"]

    H2 -->|"Missing Info / Bad Scan"| SUB["Return to Submitter instantaneously with Exact Field / Clause Prompt"]
    SUB --> U

    H1 -->|"Human Verified"| EXP["Immutable Audit Log + Schema-Validated Export (Zoho Books / Tally Prime / QuickBooks CSV & JSON)"]
    H2 -->|"Approved / Corrected with Diff Log"| EXP
    H3 -->|"Reason-Coded Override Approved"| EXP
    H2 -->|"Rejected by Approver"| REJ["Rejected Archive + Human-Triggered Submitter Notification"]
    H3 -->|"Rejected by Admin"| REJ
```

---

## 3. Autonomy Boundary: Where AI Acts Autonomously vs. Where Human Approval Is Mandatory

A core FDE principle in financial operations software is **asymmetric blast-radius control**: automate 100% of read-only extraction, cross-checking, citation retrieval, and routing prep, while gating every state transition that commits money, alters accounting records, or communicates externally behind an authenticated human checkpoint.

| Operational Step | Execution Mode | Exact System Rule & Guardrail | Why This Boundary Exists |
| :--- | :--- | :--- | :--- |
| **1. File Quality & Exact Hash Deduplication** | **AI / Deterministic Autonomous** | Immediately block corrupted/encrypted PDFs (`< 1s`) and exact `SHA-256` byte duplicates at upload time, showing the uploader the existing record ID. | Zero ambiguity; prevents junk records from polluting Finance queues. |
| **2. Document Type Classification & Field Extraction** | **AI Autonomous (Read-Only Draft)** | Populate draft JSON fields (`InvoiceExtractionV1`) with bounding/page provenance and per-field confidence `[0.00–1.00]`. | Eliminates 5.5 minutes of manual typing without committing unreviewed data to accounting books. |
| **3. Arithmetic, `GSTIN` Modulo-36 & `TDS` Hint Calculation** | **Deterministic Code Autonomous** | Pure Python verifies `subtotal + taxes == grand_total`, checks 15-char `GSTIN` checksum & state-code match (`CGST/SGST` vs `IGST`), and suggests `Sec 194C`/`194J` TDS on pre-tax base. | LLMs must never be trusted with arithmetic or check-digit validation; Python math is 100% reproducible. |
| **4. Immediate Upload-Time Submitter Nudge** | **AI Autonomous (Advisory UI)** | If a submitter uploads a client meal `> ₹2,500` missing attendee names or a blurry photo (`conf < 0.75`), prompt them inline *before* final queue submission. | Eliminates the 4-day Slack chase loop while still allowing the submitter to attach a note and submit if needed. |
| **5. Policy Clause Retrieval & Verdict Tagging** | **AI Autonomous (Cited Tagging)** | Attach `COMPLIANT`, `NEEDS_EXCEPTION_APPROVAL`, or `NON_COMPLIANT` badge with verbatim `clause_id` and quote. Uncited outputs degrade automatically to `POLICY_UNSPECIFIED_ROUTE_TO_HUMAN`. | Speeds review from 3.4 min to `< 25 sec` while preventing hallucinated policy rules. |
| **6. Queue Routing & Escalation Assignment** | **Deterministic State Machine Autonomous** | LangGraph routes submissions to `Fast-Track`, `Dept Approver`, or `Founder Escalation` based on tenant threshold matrix and risk flags. | Removes manual triage bottleneck and prevents threshold-bypassing shortcuts. |
| **7. Correcting Low-Confidence Extracted Fields (`conf < 0.88`)** | **MANDATORY HUMAN (`FINANCE_CONTROLLER` / `APPROVER`)** | Highlighted amber input cannot enter `Fast-Track`; reviewer must confirm or edit the value against the side-by-side PDF viewer. | Prevents smudged receipts (`₹380` -> `₹3,800`) from silently corrupting financial ledgers. |
| **8. Resolving Fuzzy Duplicates & Pro-Forma Holds** | **MANDATORY HUMAN (`FINANCE_CONTROLLER`)** | Only a Finance Controller can dismiss a `POTENTIAL_DUPLICATE` or link a `PRO_FORMA_QUOTE` advance to a final tax invoice with an explicit comment. | Distinguishing legitimate recurring monthly retainers from double-billed invoices requires business judgment. |
| **9. Approving Routine Compliant Bills (`GREEN` Fast-Track)** | **MANDATORY HUMAN (1-Click Batch Sign-Off)** | Even when all checks pass (`conf >= 0.88`, math exact, policy compliant), a Finance Controller executes 1-click batch approval (`<= 10s` for 20 bills). | Preserves 100% human fiduciary accountability in v1 while cutting effort by ~90%. |
| **10. Policy Exception & High-Value Sign-Off (`> ₹50,000` / `$600`)** | **MANDATORY HUMAN (`APPROVER` + `ADMIN`)** | Requires authenticated Admin/Founder click, structured override reason code (`CLIENT_BILLABLE_MSA`, `EMERGENCY_TRAVEL`, `EXEC_WAIVER`), and `>= 15 char` audit justification. | High-value spend and policy exceptions are governance decisions, never statistical predictions. |
| **11. External Vendor Rejection Communication** | **MANDATORY HUMAN (`FINANCE_CONTROLLER`)** | AI drafts a polite, fact-grounded discrepancy note (e.g., *"GSTIN state code 29 requires CGST+SGST instead of IGST"*); human reviews and sends. | Protects vendor relationships against false-positive AI misclassifications. |
| **12. ERP Export & Bank Payout Batch Commit** | **MANDATORY HUMAN (`FINANCE_CONTROLLER`)** | Controller triggers final Zoho/Tally/QuickBooks export batch and uploads payout file into corporate banking portal. | Zero autonomous fund movement in v1 eliminates catastrophic financial blast radius. |
