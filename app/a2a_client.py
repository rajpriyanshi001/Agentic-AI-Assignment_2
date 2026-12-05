"""A2A (Agent2Agent) client used by the coordinator to reach the remote
Pedagogy Specialist. Every raw request/response is appended to
data/a2a_exchanges.jsonl as evidence of a real exchange.

Author: Priyanshi Raj
"""
from __future__ import annotations

import json
import uuid

import httpx

from .config import settings
from .store import now


class A2AError(RuntimeError):
    pass


def _log(entry: dict) -> None:
    with open(settings.A2A_LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def discover(base_url: str | None = None) -> dict:
    base = (base_url or settings.A2A_SPECIALIST_URL).rstrip("/")
    with httpx.Client(timeout=10) as c:
        for path in ("/.well-known/agent-card.json", "/.well-known/agent.json"):
            r = c.get(base + path)
            if r.status_code == 200:
                return r.json()
    raise A2AError(f"No Agent Card found at {base}")


def send_message(skill_id: str, text: str, data: dict, context_id: str, base_url: str | None = None) -> dict:
    """Discover the remote agent, check it offers ``skill_id`` and send one message/send call.

    Returns {"card": ..., "request": ..., "response": ..., "result_data": ..., "summary": ...}
    """
    card = discover(base_url)
    if not any(s.get("id") == skill_id for s in card.get("skills", [])):
        raise A2AError(f"Remote agent '{card.get('name')}' does not advertise skill '{skill_id}'")
    endpoint = card.get("url") or (base_url or settings.A2A_SPECIALIST_URL)
    request = {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4()),
        "method": "message/send",
        "params": {
            "message": {
                "kind": "message",
                "role": "user",
                "messageId": str(uuid.uuid4()),
                "contextId": context_id,
                "parts": [{"kind": "text", "text": text}, {"kind": "data", "data": data}],
                "metadata": {"skill": skill_id, "sender": "Study Assistant Coordinator"},
            },
            "configuration": {"blocking": True, "acceptedOutputModes": ["application/json"]},
        },
    }
    with httpx.Client(timeout=30) as c:
        r = c.post(endpoint, json=request)
        r.raise_for_status()
        response = r.json()
    _log({"ts": now(), "endpoint": endpoint, "agent": card.get("name"), "request": request, "response": response})
    if "error" in response:
        raise A2AError(f"A2A error {response['error']}")
    task = response["result"]
    if task.get("status", {}).get("state") != "completed":
        raise A2AError(f"Remote task not completed: {task.get('status')}")
    result_data = None
    for art in task.get("artifacts", []):
        for p in art.get("parts", []):
            if p.get("kind") == "data":
                result_data = p["data"]
    summary = " ".join(p.get("text", "") for p in task["status"].get("message", {}).get("parts", []) if p.get("kind") == "text")
    return {"card": card, "endpoint": endpoint, "request": request, "response": response, "result_data": result_data, "summary": summary}
