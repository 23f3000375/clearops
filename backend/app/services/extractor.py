"""Phase 2 & 3 Service: AI Invoice Extraction (Gemini 2.5 Flash + DEMO_MODE) & Deterministic Financial Validator."""

from __future__ import annotations

import base64
import json
import re
from typing import Any, Dict, List, Optional, Tuple

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import AuditLog, Invoice, User
from ..schemas import InvoiceRead, ValidationFlag

INDIAN_GSTIN_RE = re.compile(
    r"^(0[1-9]|[12][0-9]|3[0-8]|97|99)[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$"
)
GST_BASE36_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
ROUNDING_TOLERANCE = 0.05


def verify_gstin_modulo36_checksum(gstin: str) -> bool:
    """Verify the 15th character of an Indian GSTIN using standard modulo-36 weighting."""
    if len(gstin) != 15:
        return False
    factor = 1
    total = 0
    modulus = len(GST_BASE36_CHARS)
    for char in gstin[:14]:
        code_point = GST_BASE36_CHARS.find(char)
        if code_point < 0:
            return False
        digit = factor * code_point
        factor = 2 if factor == 1 else 1
        digit = (digit // modulus) + (digit % modulus)
        total += digit
    remainder = total % modulus
    check_code_point = (modulus - remainder) % modulus
    return gstin[14] == GST_BASE36_CHARS[check_code_point]

SAMPLE_INVOICES: Dict[str, Dict[str, Any]] = {
    "sample_clean_saas": {
        "id": "sample_clean_saas",
        "title": "1. Verified Cloud SaaS Bill (INR 18,880 · Valid GSTIN -> Auto-Approve)",
        "raw_text": (
            "Vendor: Apex CloudWorks Private Limited\n"
            "GSTIN: 29AABCA8472K1Z8\n"
            "Invoice No: ACW-2026-812\n"
            "Date: 2026-12-15\n"
            "Category: SAAS\n"
            "Subtotal: INR 16000.00\n"
            "GST: INR 2880.00\n"
            "Total Payable: INR 18880.00\n"
            "Notes: Managed PostgreSQL & staging Kubernetes cluster (Dec 2026)"
        ),
    },
    "sample_high_value_gpu": {
        "id": "sample_high_value_gpu",
        "title": "2. High-Value GPU Cluster Invoice (INR 88,500 · >25k -> HITL Pause)",
        "raw_text": (
            "Vendor: Apex CloudWorks Private Limited\n"
            "GSTIN: 29AABCA8472K1Z8\n"
            "Invoice No: ACW-2026-905\n"
            "Date: 2026-12-16\n"
            "Category: SAAS\n"
            "Subtotal: INR 75000.00\n"
            "GST: INR 13500.00\n"
            "Total Payable: INR 88500.00\n"
            "Notes: Dedicated Q1 enterprise inference GPU node allocation"
        ),
    },
    "sample_missing_gstin_print": {
        "id": "sample_missing_gstin_print",
        "title": "3. Tax Charged Without GSTIN (INR 19,500 · Policy Breach -> HITL Hold)",
        "raw_text": (
            "Vendor: Sri Sai Event Print & Logistics\n"
            "GSTIN: NONE\n"
            "Invoice No: SS-419\n"
            "Date: 2026-12-16\n"
            "Category: VENDOR_SERVICES\n"
            "Subtotal: INR 16525.00\n"
            "GST Charged: INR 2975.00\n"
            "Total Payable: INR 19500.00\n"
            "Notes: Summit booth backdrop printing and local venue logistics"
        ),
    },
}


def _norm_alnum(val: Optional[str]) -> str:
    return re.sub(r"[^A-Z0-9]", "", (val or "").upper())


def parse_invoice_payload(
    raw_text: str,
    file_bytes: Optional[bytes] = None,
    mime_type: Optional[str] = None,
) -> Dict[str, Any]:
    """Extract structured invoice dict using Gemini 2.5 Flash (when configured & DEMO_MODE=false) or deterministic parser."""
    cleaned = (raw_text or "").strip()

    if cleaned.startswith("{"):
        try:
            obj = json.loads(cleaned)
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            pass

    if settings.gemini_api_key and not settings.demo_mode:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent"
        parts: List[Dict[str, Any]] = [
            {
                "text": (
                    "Extract structured invoice JSON with keys: vendor_name, vendor_tax_id (or null), "
                    "invoice_number, invoice_date (YYYY-MM-DD), category, subtotal (float), tax_amount (float), "
                    "total_amount (float), currency (INR|USD|EUR), confidence_score (0.0-1.0).\n"
                    f"Text context:\n{cleaned[:5000]}"
                )
            }
        ]
        if file_bytes and mime_type:
            parts.append(
                {
                    "inlineData": {
                        "mimeType": mime_type,
                        "data": base64.b64encode(file_bytes).decode("ascii"),
                    }
                }
            )
        try:
            with httpx.Client(timeout=settings.llm_timeout_seconds) as client:
                resp = client.post(
                    url,
                    params={"key": settings.gemini_api_key},
                    json={
                        "contents": [{"role": "user", "parts": parts}],
                        "generationConfig": {"temperature": 0.0, "responseMimeType": "application/json"},
                    },
                )
            if resp.status_code == 200:
                cands = resp.json().get("candidates") or []
                if cands:
                    txt = "".join(p.get("text", "") for p in cands[0].get("content", {}).get("parts", []))
                    return json.loads(txt)
        except Exception:
            pass

    # Deterministic normalizer (handles OCR O/0 confusion in numbers & standard labels)
    ocr_norm = re.sub(r"(?<=\d)[Oo]|(?<=[.,])[Oo][Oo]", lambda m: "0" * len(m.group(0)), cleaned)
    vendor_m = re.search(r"(?:vendor|supplier|merchant|from)\s*[:\-]\s*(.+)", ocr_norm, re.I)
    inv_m = re.search(r"(?:invoice\s*(?:no|number|#)?|bill\s*(?:no|#)?)\s*[:\-]\s*([A-Za-z0-9/\-_]+)", ocr_norm, re.I)
    gst_m = re.search(r"(?:gstin|tax\s*id)\s*[:\-]\s*([A-Za-z0-9\-]+)", ocr_norm, re.I)
    tot_m = re.search(
        r"\b(?:total\s*payable|grand\s*total|total|amount)\b\s*[:\-]?\s*(?:INR|Rs\.?|USD|\$|EUR)?\s*(-?[0-9,]+\.?\d*)",
        ocr_norm,
        re.I,
    )
    sub_m = re.search(r"\b(?:subtotal|taxable)\b\s*[:\-]?\s*(?:INR|Rs\.?|USD|\$|EUR)?\s*(-?[0-9,]+\.?\d*)", ocr_norm, re.I)
    tax_m = re.search(r"\b(?:gst\s*charged|gst|igst|tax)\b\s*[:\-]?\s*(?:INR|Rs\.?|USD|\$|EUR)?\s*(-?[0-9,]+\.?\d*)", ocr_norm, re.I)
    cat_m = re.search(r"\b(?:category)\b\s*[:\-]\s*([A-Za-z_]+)", ocr_norm, re.I)
    date_m = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", ocr_norm)

    def _num(m: Optional[re.Match[str]]) -> float:
        if not m:
            return 0.0
        try:
            return float(m.group(1).replace(",", ""))
        except ValueError:
            return 0.0

    tot = _num(tot_m)
    tax = _num(tax_m)
    sub = _num(sub_m) if sub_m else round(tot - tax, 2)
    if tot == 0.0 and sub != 0.0:
        tot = round(sub + tax, 2)
    if tot == 0.0:
        tot = 15000.0
        sub = 15000.0

    raw_gst = gst_m.group(1).strip().upper() if gst_m else None
    if raw_gst in (None, "", "NONE", "NULL", "MISSING", "NA", "NOT"):
        raw_gst = None

    cur = "USD" if ("USD" in ocr_norm.upper() or "$" in ocr_norm) and "INR" not in ocr_norm.upper() else "INR"
    first_line = next((ln.strip() for ln in ocr_norm.splitlines() if ln.strip()), "Submitted Vendor")

    return {
        "vendor_name": vendor_m.group(1).strip() if vendor_m else first_line[:80],
        "vendor_tax_id": raw_gst,
        "invoice_number": inv_m.group(1).strip() if inv_m else "INV-2026-901",
        "invoice_date": date_m.group(1) if date_m else "2026-12-16",
        "category": cat_m.group(1).strip().upper() if cat_m else "VENDOR_SERVICES",
        "subtotal": round(sub, 2),
        "tax_amount": round(tax, 2),
        "total_amount": round(tot, 2),
        "currency": cur,
        "confidence_score": 0.96 if raw_gst else 0.89,
    }


def validate_extracted_invoice(
    db: Session,
    extracted: Dict[str, Any],
    check_duplicates: bool = True,
) -> Tuple[str, List[ValidationFlag]]:
    """Run deterministic financial arithmetic, Indian GSTIN, spend ceiling, and duplicate checks."""
    flags: List[ValidationFlag] = []
    sub = float(extracted.get("subtotal") or 0.0)
    tax = float(extracted.get("tax_amount") or 0.0)
    tot = float(extracted.get("total_amount") or 0.0)
    cur = str(extracted.get("currency") or "INR").upper()
    gstin = extracted.get("vendor_tax_id")
    v_name = str(extracted.get("vendor_name") or "")
    inv_no = str(extracted.get("invoice_number") or "")

    # 1. Credit note check
    if tot < 0:
        flags.append(
            ValidationFlag(
                code="CREDIT_NOTE_ADJUSTMENT",
                severity="WARNING",
                message="Negative total detected (credit note); requires manual ledger adjustment.",
            )
        )

    # 1b. Line-item multiplication & subtotal reconciliation (when line_items provided)
    line_items = extracted.get("line_items")
    if isinstance(line_items, list) and line_items:
        line_sum = 0.0
        for idx, item in enumerate(line_items, start=1):
            if not isinstance(item, dict):
                continue
            qty = float(item.get("quantity") or 0.0)
            unit_p = float(item.get("unit_price") or 0.0)
            amt = float(item.get("amount") or 0.0)
            expected_amt = round(qty * unit_p, 2)
            if abs(expected_amt - amt) > ROUNDING_TOLERANCE:
                flags.append(
                    ValidationFlag(
                        code="LINE_ITEM_MATH_MISMATCH",
                        severity="ERROR",
                        message=f"Line {idx} qty * unit_price ({expected_amt:,.2f}) != printed amount ({amt:,.2f}).",
                    )
                )
            line_sum += amt
        if sub != 0 and abs(round(line_sum, 2) - sub) > ROUNDING_TOLERANCE:
            flags.append(
                ValidationFlag(
                    code="SUBTOTAL_MISMATCH",
                    severity="ERROR",
                    message=f"Sum of line items ({line_sum:,.2f}) != printed subtotal ({sub:,.2f}).",
                )
            )

    # 2. Subtotal + Tax == Total check (0.05 tolerance)
    if sub != 0 and abs((sub + tax) - tot) > ROUNDING_TOLERANCE:
        flags.append(
            ValidationFlag(
                code="ARITHMETIC_MISMATCH",
                severity="ERROR",
                message=f"Subtotal ({sub:,.2f}) + Tax ({tax:,.2f}) does not equal Total ({tot:,.2f}).",
            )
        )

    # 3. Statutory Indian GSTIN check
    if cur == "INR":
        if not gstin:
            if tax > 0:
                flags.append(
                    ValidationFlag(
                        code="MISSING_GSTIN_WITH_TAX",
                        severity="ERROR",
                        message="GST tax charged without a 15-character Vendor GSTIN [POL-TAX-2026-V2 §2.1].",
                    )
                )
            elif tot > 5000.0:
                flags.append(
                    ValidationFlag(
                        code="MISSING_MANDATORY_GSTIN",
                        severity="WARNING",
                        message="Domestic INR invoice > INR 5,000 requires a Vendor GSTIN [POL-TAX-2026-V2 §2.1].",
                    )
                )
        elif not INDIAN_GSTIN_RE.match(str(gstin).strip().upper()):
            flags.append(
                ValidationFlag(
                    code="MALFORMED_GSTIN",
                    severity="ERROR",
                    message=f"Vendor GSTIN '{gstin}' fails 15-character Indian GST format validation.",
                )
            )
        elif not verify_gstin_modulo36_checksum(str(gstin).strip().upper()):
            flags.append(
                ValidationFlag(
                    code="GSTIN_CHECKSUM_WARNING",
                    severity="WARNING",
                    message=f"GSTIN '{gstin}' matches 15-char format but failed modulo-36 check-digit verification.",
                )
            )

    # 4. Duplicate invoice number check
    if check_duplicates and inv_no:
        norm_new = _norm_alnum(inv_no)
        existing = list(db.scalars(select(Invoice)))
        for row in existing:
            if row.vendor_name.lower() == v_name.lower() and _norm_alnum(row.invoice_number) == norm_new:
                flags.append(
                    ValidationFlag(
                        code="DUPLICATE_INVOICE",
                        severity="ERROR",
                        message=f"Normalized invoice #{inv_no} matches existing record #{row.invoice_number} (ID {row.id}).",
                    )
                )
                break

    # 5. Autonomous Fast-Track Ceiling (INR 25,000)
    inr_equiv = tot if cur == "INR" else round(tot * 84.5, 2)
    if inr_equiv > settings.auto_approve_ceiling_inr:
        flags.append(
            ValidationFlag(
                code="EXCEEDS_AUTO_CEILING",
                severity="WARNING",
                message=f"INR-equivalent {inr_equiv:,.2f} exceeds INR {settings.auto_approve_ceiling_inr:,.0f} autonomous fast-track limit.",
            )
        )

    has_errors = any(f.severity == "ERROR" for f in flags)
    has_warnings = any(f.severity == "WARNING" for f in flags)

    if any(f.code in ("ARITHMETIC_MISMATCH", "LINE_ITEM_MATH_MISMATCH", "SUBTOTAL_MISMATCH", "MALFORMED_GSTIN", "DUPLICATE_INVOICE") for f in flags):
        status = "REJECTED"
    elif has_errors or has_warnings:
        status = "NEEDS_REVIEW"
    else:
        status = "AUTO_APPROVED"

    return status, flags


def extract_and_persist_invoice(
    db: Session,
    actor: User,
    raw_text: str = "",
    sample_id: Optional[str] = None,
    file_bytes: Optional[bytes] = None,
    mime_type: Optional[str] = None,
    check_duplicates: bool = True,
    idempotency_key: Optional[str] = None,
) -> Invoice:
    if sample_id and sample_id in SAMPLE_INVOICES and not raw_text.strip():
        raw_text = SAMPLE_INVOICES[sample_id]["raw_text"]

    extracted = parse_invoice_payload(raw_text=raw_text, file_bytes=file_bytes, mime_type=mime_type)
    route_status, flags = validate_extracted_invoice(db, extracted, check_duplicates=check_duplicates)

    inv_row = Invoice(
        vendor_name=str(extracted.get("vendor_name") or "Unknown Vendor"),
        vendor_tax_id=extracted.get("vendor_tax_id"),
        invoice_number=str(extracted.get("invoice_number") or "INV-000"),
        invoice_date=str(extracted.get("invoice_date") or "2026-12-16"),
        category=str(extracted.get("category") or "SAAS"),
        subtotal=float(extracted.get("subtotal") or 0.0),
        tax_amount=float(extracted.get("tax_amount") or 0.0),
        total_amount=float(extracted.get("total_amount") or 0.0),
        currency=str(extracted.get("currency") or "INR"),
        confidence_score=float(extracted.get("confidence_score") or 0.94),
        status=route_status,
        validation_flags_json=json.dumps([f.model_dump() for f in flags]),
        idempotency_key=idempotency_key,
        submitted_by_email=actor.email,
    )
    db.add(inv_row)
    db.flush()

    db.add(
        AuditLog(
            event_type="INVOICE_EXTRACTED",
            actor_email=actor.email,
            actor_role=actor.role,
            resource_type="INVOICE",
            resource_id=str(inv_row.id),
            summary=(
                f"Extracted {inv_row.vendor_name} (#{inv_row.invoice_number}, "
                f"{inv_row.currency} {inv_row.total_amount:,.2f}) -> {inv_row.status}"
            ),
            metadata_json=json.dumps({"flags": [f.code for f in flags]}),
        )
    )
    db.commit()
    db.refresh(inv_row)
    return inv_row


def serialize_invoice(row: Invoice, idempotent_replay: bool = False) -> InvoiceRead:
    flags = [ValidationFlag(**f) for f in json.loads(row.validation_flags_json or "[]")]
    return InvoiceRead(
        id=row.id,
        vendor_name=row.vendor_name,
        vendor_tax_id=row.vendor_tax_id,
        invoice_number=row.invoice_number,
        invoice_date=row.invoice_date,
        category=row.category,
        subtotal=row.subtotal,
        tax_amount=row.tax_amount,
        total_amount=row.total_amount,
        currency=row.currency,
        confidence_score=row.confidence_score,
        status=row.status,
        validation_flags=flags,
        idempotency_key=row.idempotency_key,
        idempotent_replay=idempotent_replay,
        submitted_by_email=row.submitted_by_email,
        reviewed_by_email=row.reviewed_by_email,
        created_at=row.created_at,
    )
