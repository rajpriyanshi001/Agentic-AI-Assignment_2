"""Tiny LLM client for any OpenAI-compatible chat API.

Works with Google Gemini (free key from AI Studio), Groq, OpenAI or a local
Ollama server - you only change LLM_PROVIDER / LLM_MODEL / LLM_API_KEY in .env.

LLM_PROVIDER=offline runs the agents with deterministic rule-based logic
(no key, no internet). It is meant for tests and quick demos.

Author: Priyanshi Raj
"""
from __future__ import annotations

import json
import logging
import re

import httpx

from .config import settings

log = logging.getLogger("llm")

BASE_URLS = {
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
    "groq": "https://api.groq.com/openai/v1",
    "openai": "https://api.openai.com/v1",
    "ollama": "http://localhost:11434/v1",
}


class LLMUnavailable(RuntimeError):
    """Raised when no LLM is configured (offline mode) or the call failed."""


def is_offline() -> bool:
    return settings.LLM_PROVIDER == "offline" or (
        settings.LLM_PROVIDER != "ollama" and not settings.LLM_API_KEY
    )


def mode_label() -> str:
    return "offline (rule-based)" if is_offline() else f"{settings.LLM_PROVIDER}:{settings.LLM_MODEL}"


def _extract_json(text: str):
    text = text.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # fall back: first {...} or [...] block
    for open_c, close_c in (("{", "}"), ("[", "]")):
        start, end = text.find(open_c), text.rfind(close_c)
        if start != -1 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                continue
    raise ValueError("LLM did not return valid JSON")


def chat_json(system: str, user: str, temperature: float = 0.2) -> dict | list:
    """Send one chat request and parse the JSON answer. Raises LLMUnavailable."""
    if is_offline():
        raise LLMUnavailable("offline mode")
    base = (settings.LLM_BASE_URL or BASE_URLS.get(settings.LLM_PROVIDER, BASE_URLS["openai"])).rstrip("/")
    headers = {"Content-Type": "application/json"}
    if settings.LLM_API_KEY:
        headers["Authorization"] = f"Bearer {settings.LLM_API_KEY}"
    body = {
        "model": settings.LLM_MODEL,
        "temperature": temperature,
        "messages": [
            {"role": "system", "content": system + "\nReply with ONE valid JSON object only. No markdown."},
            {"role": "user", "content": user},
        ],
        "response_format": {"type": "json_object"},
    }
    last_err: Exception | None = None
    for attempt in range(3):
        try:
            with httpx.Client(timeout=settings.LLM_TIMEOUT) as client:
                r = client.post(f"{base}/chat/completions", headers=headers, json=body)
                if r.status_code == 400 and "response_format" in body:
                    body.pop("response_format")  # some providers do not support it
                    continue
                if r.status_code == 429:
                    raise LLMUnavailable("rate limited (429) - wait a minute or use a smaller run")
                r.raise_for_status()
                content = r.json()["choices"][0]["message"]["content"]
                return _extract_json(content)
        except LLMUnavailable:
            raise
        except Exception as exc:  # network / parse error -> retry
            last_err = exc
            log.warning("LLM call failed (attempt %s): %s", attempt + 1, exc)
    raise LLMUnavailable(f"LLM call failed: {last_err}")
