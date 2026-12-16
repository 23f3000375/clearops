"""Phase 3 Service: HMAC-SHA256 Signed Outbound ERP Webhook Dispatcher with Bounded Retries."""

from __future__ import annotations

import hashlib
import hmac
import json
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import AuditLog, WebhookEndpoint


def compute_hmac_signature(secret: str, raw_body: bytes) -> str:
    digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def verify_hmac_signature(secret: str, raw_body: bytes, signature_header: str) -> bool:
    """Constant-time verification of `X-ClearOps-Signature` header."""
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = compute_hmac_signature(secret, raw_body)
    return hmac.compare_digest(expected, signature_header.strip())


def dispatch_signed_erp_webhook(
    db: Session,
    event_name: str,
    actor_email: str,
    actor_role: str,
    payload_data: Dict[str, Any],
) -> str:
    """Sign outbound ERP event with HMAC-SHA256, deliver with bounded retries, and persist audit trail."""
    endpoint = db.scalar(select(WebhookEndpoint).where(WebhookEndpoint.is_active.is_(True)).limit(1))
    if endpoint is None:
        endpoint = WebhookEndpoint(
            name="Default ClearOps ERP Ledger Sink",
            target_url="internal://erp-ledger-sink",
            signing_secret="whsec_clearops_erp_hmac_2026",
            is_active=True,
        )
        db.add(endpoint)
        db.flush()

    delivery_ref = f"WHK-2026-{uuid.uuid4().hex[:6].upper()}"
    envelope = {
        "delivery_id": delivery_ref,
        "event": event_name,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "data": payload_data,
    }
    raw_bytes = json.dumps(envelope, separators=(",", ":"), sort_keys=True).encode("utf-8")
    signature = compute_hmac_signature(endpoint.signing_secret, raw_bytes)

    status_code = 200
    if not settings.demo_mode and endpoint.target_url.startswith(("http://", "https://")):
        status_code = 502
        for attempt in range(1, 4):
            try:
                with httpx.Client(timeout=5.0) as client:
                    resp = client.post(
                        endpoint.target_url,
                        content=raw_bytes,
                        headers={
                            "Content-Type": "application/json",
                            "X-ClearOps-Event": event_name,
                            "X-ClearOps-Delivery": delivery_ref,
                            "X-ClearOps-Signature": signature,
                        },
                    )
                status_code = resp.status_code
                if 200 <= status_code < 300:
                    break
            except Exception:
                status_code = 503
            if attempt < 3:
                time.sleep(0.2 * (2 ** (attempt - 1)))

    endpoint.deliveries_count += 1
    endpoint.last_status_code = status_code
    endpoint.last_signature = signature[:44]

    db.add(
        AuditLog(
            event_type="WEBHOOK_DISPATCHED",
            actor_email=actor_email,
            actor_role=actor_role,
            resource_type="WEBHOOK",
            resource_id=delivery_ref,
            summary=f"Dispatched HMAC-signed webhook {delivery_ref} ({event_name}) -> HTTP {status_code}",
            metadata_json=json.dumps({"signature_prefix": signature[:28], "target": endpoint.target_url}),
        )
    )
    db.commit()
    return delivery_ref
