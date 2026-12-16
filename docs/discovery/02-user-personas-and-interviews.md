# 02 — User Personas & Customer Discovery Interviews

To ground ClearOps in day-to-day operational reality rather than idealized finance theory, Phase 1 discovery synthesized structured 45-minute workflow walkthroughs across **three core operational personas**:

1. **The Finance / Operations Approver** (owns accuracy, GST/tax compliance, duplicate prevention, and month-end close).
2. **The Employee / Vendor Liaison Submitter** (owns fast reimbursement and keeping external delivery vendors unblocked).
3. **The Founder / Admin Escalation Approver** (owns cash-flow visibility, burn governance, and exception sign-offs).

---

## Persona 1: Priya Nair — Senior Finance & Operations Manager (Primary Approver)

| Attribute | Operational Profile |
| :--- | :--- |
| **Organization** | 58-person Digital Product & Engineering Agency (Bengaluru HQ + US Delaware LLC billing entity) |
| **Monthly Volume** | ~520 vendor invoices + ~190 employee T&E receipts/month across `INR` (`82%`) and `USD`/`EUR` (`18%`) |
| **Current Stack** | Gmail (`accounts@`), WhatsApp Web, Google Drive folders, Google Sheets master tracker, Zoho Books, RazorpayX |
| **Primary Goal** | Close monthly payables by the 5th business day with zero duplicate payouts, clean `GSTR-2B` ITC reconciliation, and documented approval trails for statutory audit. |
| **Biggest Frustrations** | Chasing project leads on Slack for context, manually checking 15-digit `GSTIN` state codes (`29` Karnataka vs `27` Maharashtra) against `CGST/SGST` vs `IGST` tax splits, and catching pro-forma invoices disguised as tax bills. |

### Discovery Interview Notes — Priya Nair (Finance / Ops Manager)

**Q1 (FDE): Walk me through the messiest 30 minutes of your week handling invoices.**
> **Priya:** "Thursday afternoon payout batching. Half the bills came to `accounts@`, the other half sit in WhatsApp chats between freelancers and project managers who forward me a cropped screenshot at 4:30 PM saying *'urgent, vendor won't release Figma files until paid.'* When I open the screenshot, the vendor's `GSTIN` is blurry, there's no `SAC` service code, and they added 18% GST on top of a lump sum without splitting `CGST 9% + SGST 9%` even though both of us are registered in Karnataka. I spend 15 minutes typing numbers into a spreadsheet and DMing the PM just to ask which client SOW this belongs to."

**Q2 (FDE): How often do duplicate bills actually slip into your queue, and how do they look?**
> **Priya:** "At least 6 to 8 times a month they enter the queue, and twice last quarter we actually paid twice. It's almost never the exact same PDF file uploaded twice—so basic file-hash deduplication doesn't save us. What happens is an event vendor emails a *"Pro-Forma Invoice #PF-118"* for ₹85,000 to book a venue, gets paid, and two weeks later emails *"Tax Invoice #TI-204"* for the exact same ₹85,000 to `accounts@`. Or a contractor re-exports the PDF with invoice number `INV/24-25/09` instead of `INV-24-25-09` because nobody replied in 4 days."

**Q3 (FDE): Where do existing OCR tools or accounting plug-ins break down for your team?**
> **Priya:** "Zoho's built-in autoscan reads clean Stripe or AWS USD PDFs fine, but it falls apart on Indian local vendor bills and multi-item hotel folios. On a Taj or Marriott hotel bill, an employee stays 2 nights: room tariff is 12% or 18% GST and reimbursable, laundry is non-reimbursable per our policy, and room-service beer is strictly disallowed. Generic OCR just gives me the bottom ₹24,680 total. I still have to read every line item against our 14-page travel policy PDF."

**Q4 (FDE): How do you handle TDS deductions and tax mismatches right now?**
> **Priya:** "Purely in my head and a cheat-sheet tab. If it's a software contractor or design consultant (`Sec 194J`), we deduct 10% TDS on the **pre-GST subtotal**, not the grand total. Twice a junior ops associate calculated 10% TDS on the GST-inclusive total, short-paid the vendor, and created a reconciliation nightmare during quarterly `26Q` filing. If ClearOps at least flags the pre-tax base and checks whether line items + tax actually equal the printed total, that alone saves me hours."

**Q5 (FDE): Where do you want AI to act on its own versus stopping for you?**
> **Priya:** "Let the AI read the document, check the math, verify the `GSTIN` format, catch duplicates, match our policy PDF, and pre-route it to the right department head. Even if every check is green, I still want a 1-click batch sign-off table before anything enters our payout export CSV. Never auto-approve a mismatch or guess a tax number when a scan is smudged."

**Q6 (FDE): What would make you immediately stop using ClearOps?**
> **Priya:** "Silent hallucination. If a smudged thermal cab receipt says `₹380` and the AI confidently writes `₹3,800`—or invents a `GSTIN` digit to make it 15 characters—without throwing a bright amber warning for human review, trust is dead on day one. I can live with the tool saying *'22% of bills are low-confidence, please check this highlighted box.'* I cannot live with confident wrong numbers in my ledger."

---

## Persona 2: Rohan Kulkarni — Account Director & Submitter (Employee / Vendor Liaison)

| Attribute | Operational Profile |
| :--- | :--- |
| **Organization** | Same 58-person Agency (leads 4 enterprise client delivery pods; travels 6–8 days/month) |
| **Monthly Volume** | Submits 18–25 T&E receipts (flights, Uber/rapido, hotels, client dinners) + uploads 10–15 external freelancer/production bills on behalf of boutique vendors |
| **Current Stack** | Phone camera, WhatsApp, Slack, monthly Google Form + zipped Drive folder on the 28th of the month |
| **Primary Goal** | Submit receipts in `< 30 seconds` right after paying, know immediately if a receipt violates policy or is missing a field, and get reimbursed within the current payroll cycle. |
| **Biggest Frustrations** | Discovering 12 days after upload that Finance rejected an entire ₹38,000 expense batch because one airport receipt lacked the company GSTIN or exceeded a meal cap he didn't know existed. |

### Discovery Interview Notes — Rohan Kulkarni (Submitter)

**Q1 (FDE): Why do most of your expense claims arrive in Finance's inbox on the very last day of the month?**
> **Rohan:** "Because our current Google Form asks for 11 manual fields per receipt—date, merchant, pre-tax amount, GST amount, category, client project code, billable yes/no. Nobody fills that out standing outside Mumbai T2 airport in humid weather holding a crumpled cab slip. So I stuff paper slips in my backpack, snap 20 photos on the 29th, half of them have coffee stains or creases, and dump them at once."

**Q2 (FDE): What happens after you submit a batch today?**
> **Rohan:** "A black hole for a week, followed by a Slack DM from Priya saying *'Row 7 dinner receipt for ₹6,400 is rejected—policy cap is ₹1,500 per head unless client names and attendees are listed.'* By then I barely remember which four client stakeholders were at the table, and my entire ₹34,000 reimbursement holds until next Friday."

**Q3 (FDE): Tell me about vendor invoices you upload on behalf of contractors.**
> **Rohan:** "Boutique video editors and illustrators don't use enterprise portals. They WhatsApp me a Canva-exported invoice PDF. Half the time they forget to put our company's billing GSTIN on it, or they write `'50% Advance — Project Atlas'` without referencing the approved SOW cap. Today I forward it blindly to Finance, and 5 days later Finance bounces it back, the freelancer gets annoyed at me, and project delivery stalls."

**Q4 (FDE): If ClearOps flags a policy issue at the exact moment you upload, how should it behave?**
> **Rohan:** "Tell me in plain English in 5 seconds right on the upload screen! If I upload a ₹6,400 client dinner bill, tell me immediately: *'Section 4.2 Client Meals requires attendee names & company for bills above ₹2,500.'* Let me type the 4 client names right there before submitting, or check an *'Request Exception Approval from Siddharth'* box with a one-line note, instead of bouncing it back 9 days later."

**Q5 (FDE): Should you be able to ask the tool questions about spend policy before spending money?**
> **Rohan:** "100%. Last week I needed to book a same-day flight from Bengaluru to Gurugram because a client workshop moved up, and I had no idea whether `< 48-hour` domestic economy fares above ₹12,000 need Founder pre-approval or just Project Director approval. Searching Notion brings up three outdated 2023 policy docs."

**Q6 (FDE): What would make you immediately stop using ClearOps?**
> **Rohan:** "Two things: first, if uploading a receipt still forces me to manually type 10 fields when the photo clearly shows the merchant, date, and total. Second, if the AI acts like a dumb robotic gatekeeper that hard-blocks legitimate client-billable emergencies with zero way to attach business context and escalate to a human approver."

---

## Persona 3: Siddharth Menon — Co-Founder & Managing Partner (Admin / Final Escalation)

| Attribute | Operational Profile |
| :--- | :--- |
| **Organization** | 72-person B2B SaaS & Services Startup (Seed+/Series A; ₹2.4 Cr / ~$285K monthly operating spend) |
| **Monthly Volume** | Reviews 25–40 high-value or exception items/month (`>= ₹50,000` / `$600`, out-of-policy exceptions, new software vendors, unbudgeted contractor extensions) |
| **Current Stack** | Slack DMs, forwarded Gmail threads, monthly P&L variance deck 15 days after month-end |
| **Primary Goal** | Prevent surprise SaaS/vendor burn spikes and policy drift while spending `< 20 minutes/week` approving genuine exceptions with full context on one screen. |
| **Biggest Frustrations** | Approving exceptions via one-line Slack messages (*"Sid, ok to pay ₹1.2L to CloudScale?"*) without seeing cumulative spend with that vendor, contract caps, or whether Finance already verified tax details. |

### Discovery Interview Notes — Siddharth Menon (Founder / Admin)

**Q1 (FDE): How do high-value approvals and policy exceptions reach you right now?**
> **Siddharth:** "In the worst possible way—context-free Slack DMs while I'm between customer calls. Someone pings: *'Hey Sid, need quick approval on $1,450 annual Datadog overage / ₹1.1L agency sprint bill.'* If I don't reply fast, I'm the bottleneck delaying vendor goodwill. If I reply *'👍 go ahead'*, I find out three weeks later we already paid that same vendor ₹3.8L earlier in the quarter or signed up for duplicate seats."

**Q2 (FDE): Have you seen employees or teams unintentionally game approval thresholds?**
> **Siddharth:** "Yes. Our policy says Department Heads can approve software or contractor spend up to ₹50,000, and anything above ₹50,000 routes to me. Last quarter, a marketing contractor split a ₹92,000 campaign deliverable into two separate invoices of ₹46,000 dated two days apart so the Marketing Lead could approve both without escalating. Nobody noticed until quarterly burn review."

**Q3 (FDE): What happens when two policies conflict—for example, client-reimbursable project spend versus internal company T&E caps?**
> **Siddharth:** "That happens constantly. Our internal T&E doc caps domestic hotels at ₹7,500/night, while enterprise client MSAs often permit up to ₹14,000/night in Mumbai if client-reimbursable. Right now Finance blocks it using the internal cap, the Account Director argues on email, and I get dragged in to arbitrate. The system needs to surface *both* clauses clearly so the approver sees why there's a conflict."

**Q4 (FDE): What security or confidentiality boundaries worry you with an AI policy & contract copilot?**
> **Siddharth:** "We keep master vendor rate cards, executive travel addenda, and legal retainer caps in Finance's policy folder. An employee submitting a cab receipt should be able to query T&E meal and flight caps, NOT ask the AI chatbot *'What is our maximum hourly rate for external legal counsel or AWS enterprise discount?'* Role-scoped document access isn't optional—it's mandatory."

**Q5 (FDE): What infrastructure budget is realistic for an internal operations copilot at your stage?**
> **Siddharth:** "We won't buy a $18,000/year enterprise AP suite built for Fortune 500 ERPs. If this runs cleanly on our existing cloud/free-tier credits and costs less than ₹500–₹1,000 ($6–$12) a month in LLM API calls for 700 invoices, it's an instant no-brainer."

**Q6 (FDE): What would make you immediately stop using ClearOps?**
> **Siddharth:** "Alert fatigue or zero auditability. If it escalates 60% of routine ₹2,000 bills to my queue because its prompts are overly twitchy, I'll mute it in three days. Conversely, if someone overrides a policy violation and six months later during due diligence we can't trace *who* approved it, *which* policy version was active, and *why* they overrode it, the system failed governance."

---

## Cross-Persona Synthesis: Non-Negotiable Product Design Rules

| Discovery Signal | Architectural Consequence for Phases 2–7 |
| :--- | :--- |
| **"Never put confident wrong numbers in my ledger"** (Priya) | Separate **probabilistic VLM extraction** from **deterministic Python math/GSTIN verification**; force visual amber highlight + HITL review below `0.88` field confidence or `> 0.50` arithmetic delta. |
| **"Tell me in 5 seconds at upload time, not 9 days later"** (Rohan) | Run synchronous `< 9.5s` (`p95`) extraction + Policy RAG pre-check on upload so submitters can attach missing attendee context or justification immediately. |
| **"Catch split invoices & pro-forma double-billing"** (Priya + Siddharth) | Combine `SHA-256` file hashing with 90-day composite fuzzy matching, `PRO_FORMA` classification guardrails, and 7-day rolling vendor/user spend aggregation. |
| **"Don't leak confidential vendor contracts via RAG"** (Siddharth) | Enforce strict `org_id` + `min_role_visibility` metadata filters inside `pgvector`/Qdrant retrieval *before* chunks ever enter the LLM prompt context. |
