"""Pedagogy Specialist - a stand-alone agent reachable ONLY through the
A2A (Agent2Agent) protocol, JSON-RPC 2.0 over HTTP.

Endpoints
  GET  /.well-known/agent-card.json   -> Agent Card (discovery)
  GET  /.well-known/agent.json        -> same card (older path)
  POST /                              -> JSON-RPC: message/send, tasks/get

Run:  uvicorn a2a_specialist.server:app --port 8001

Author: Priyanshi Raj
"""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .calibrator import calibrate

PUBLIC_URL = os.getenv("A2A_PUBLIC_URL", "http://localhost:8001")

AGENT_CARD = {
    "protocolVersion": "0.3.0",
    "name": "Pedagogy Specialist",
    "description": "Rates multiple-choice questions by Bloom's taxonomy level and difficulty, "
                   "and flags item-writing problems (negative phrasing, giveaway options, duplicates).",
    "url": PUBLIC_URL + "/",
    "preferredTransport": "JSONRPC",
    "version": "1.0.0",
    "provider": {"organization": "Priyanshi Raj - Agentic AI Assignment 2", "url": PUBLIC_URL},
    "capabilities": {"streaming": False, "pushNotifications": False, "stateTransitionHistory": True},
    "defaultInputModes": ["application/json", "text/plain"],
    "defaultOutputModes": ["application/json", "text/plain"],
    "skills": [
        {
            "id": "calibrate_quiz",
            "name": "Calibrate quiz difficulty",
            "description": "Input: a DataPart {questions:[{id, question, options, answer_index}]}. "
                           "Output: artifact with per-question bloom_level, difficulty, flags and rationale.",
            "tags": ["education", "assessment", "bloom", "difficulty"],
            "examples": ["Rate these 6 MCQs for difficulty and Bloom level"],
            "inputModes": ["application/json"],
            "outputModes": ["application/json"],
        }
    ],
}

TASKS: dict[str, dict] = {}
app = FastAPI(title="Pedagogy Specialist (A2A)")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _rpc_error(rpc_id, code: int, message: str):
    return JSONResponse({"jsonrpc": "2.0", "id": rpc_id, "error": {"code": code, "message": message}})


@app.get("/.well-known/agent-card.json")
@app.get("/.well-known/agent.json")
def agent_card():
    return AGENT_CARD


@app.get("/health")
def health():
    return {"ok": True, "agent": AGENT_CARD["name"], "tasks": len(TASKS)}


@app.post("/")
async def jsonrpc(request: Request):
    try:
        req = await request.json()
    except Exception:
        return _rpc_error(None, -32700, "Parse error")
    rpc_id = req.get("id")
    if req.get("jsonrpc") != "2.0" or "method" not in req:
        return _rpc_error(rpc_id, -32600, "Invalid Request")
    method, params = req["method"], req.get("params") or {}

    if method == "tasks/get":
        task = TASKS.get(params.get("id"))
        if not task:
            return _rpc_error(rpc_id, -32001, "Task not found")
        return {"jsonrpc": "2.0", "id": rpc_id, "result": task}

    if method != "message/send":
        return _rpc_error(rpc_id, -32601, f"Method not found: {method}")

    msg = params.get("message") or {}
    parts = msg.get("parts") or []
    questions = None
    for p in parts:
        if p.get("kind") == "data" and isinstance(p.get("data"), dict) and "questions" in p["data"]:
            questions = p["data"]["questions"]
    if not isinstance(questions, list):
        return _rpc_error(rpc_id, -32602, "Invalid params: expected a data part with {questions: [...]}")

    result = calibrate(questions)
    task_id = str(uuid.uuid4())
    context_id = msg.get("contextId") or str(uuid.uuid4())
    summary = (f"Rated {len(questions)} questions. Difficulty mix: {result['distribution']['difficulty']}. "
               + (" ".join(result["recommendations"]) if result["recommendations"] else "No issues found."))
    agent_msg = {
        "kind": "message", "role": "agent", "messageId": str(uuid.uuid4()),
        "taskId": task_id, "contextId": context_id, "parts": [{"kind": "text", "text": summary}],
    }
    task = {
        "kind": "task",
        "id": task_id,
        "contextId": context_id,
        "status": {"state": "completed", "timestamp": _now(), "message": agent_msg},
        "history": [{**msg, "taskId": task_id, "contextId": context_id}, agent_msg],
        "artifacts": [
            {
                "artifactId": str(uuid.uuid4()),
                "name": "difficulty_calibration",
                "description": "Per-question Bloom level, difficulty and quality flags",
                "parts": [{"kind": "data", "data": result}],
            }
        ],
        "metadata": {"skill": "calibrate_quiz", "agent": AGENT_CARD["name"]},
    }
    TASKS[task_id] = task
    return {"jsonrpc": "2.0", "id": rpc_id, "result": task}
