"""Multi-provider LLM Fallback Client: Gemini Primary -> Gemini Backup -> Groq/OpenRouter Primary -> Backup -> Deterministic."""

from __future__ import annotations

import base64
from typing import Any, Dict, List, Optional

import httpx

from ..config import settings


def has_configured_llm_keys() -> bool:
    return any(
        bool(k.strip())
        for k in (
            settings.gemini_api_key,
            settings.gemini_api_key_backup,
            settings.openrouter_api_key,
            settings.openrouter_api_key_backup,
        )
    )


def _call_gemini(
    api_key: str,
    prompt: str,
    file_bytes: Optional[bytes] = None,
    mime_type: Optional[str] = None,
    json_mode: bool = False,
) -> Optional[str]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent"
    parts: List[Dict[str, Any]] = [{"text": prompt}]
    if file_bytes and mime_type:
        parts.append({"inlineData": {"mimeType": mime_type, "data": base64.b64encode(file_bytes).decode("ascii")}})
    gen_cfg: Dict[str, Any] = {"temperature": 0.05}
    if json_mode:
        gen_cfg["temperature"] = 0.0
        gen_cfg["responseMimeType"] = "application/json"

    try:
        with httpx.Client(timeout=settings.llm_timeout_seconds) as client:
            resp = client.post(
                url,
                params={"key": api_key.strip()},
                json={"contents": [{"role": "user", "parts": parts}], "generationConfig": gen_cfg},
            )
        if resp.status_code == 200:
            cands = resp.json().get("candidates") or []
            if cands:
                txt = "".join(p.get("text", "") for p in cands[0].get("content", {}).get("parts", [])).strip()
                if txt:
                    return txt
    except Exception:
        return None
    return None


def _call_openai_compat(api_key: str, prompt: str, json_mode: bool = False) -> Optional[str]:
    key = api_key.strip()
    if key.startswith("gsk_"):
        url = "https://api.groq.com/openai/v1/chat/completions"
        model = settings.openrouter_model or "openai/gpt-oss-20b"
    else:
        url = "https://openrouter.ai/api/v1/chat/completions"
        model = settings.openrouter_model if "/" in settings.openrouter_model else "google/gemini-2.0-flash-001"

    payload: Dict[str, Any] = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.0 if json_mode else 0.05,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    try:
        with httpx.Client(timeout=settings.llm_timeout_seconds) as client:
            resp = client.post(
                url,
                headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                json=payload,
            )
        if resp.status_code == 200:
            choices = resp.json().get("choices") or []
            if choices:
                txt = (choices[0].get("message", {}).get("content") or "").strip()
                if txt:
                    return txt
    except Exception:
        return None
    return None


def call_llm_with_fallback(
    prompt: str,
    file_bytes: Optional[bytes] = None,
    mime_type: Optional[str] = None,
    json_mode: bool = False,
) -> Optional[str]:
    """Try configured LLM keys in priority order; return None if all fail or DEMO_MODE=true."""
    if settings.demo_mode or not has_configured_llm_keys():
        return None

    for g_key in (settings.gemini_api_key, settings.gemini_api_key_backup):
        if g_key and g_key.strip():
            out = _call_gemini(g_key, prompt, file_bytes=file_bytes, mime_type=mime_type, json_mode=json_mode)
            if out:
                return out

    for o_key in (settings.openrouter_api_key, settings.openrouter_api_key_backup):
        if o_key and o_key.strip():
            out = _call_openai_compat(o_key, prompt, json_mode=json_mode)
            if out:
                return out

    return None
