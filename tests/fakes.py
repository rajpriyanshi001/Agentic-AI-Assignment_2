"""Fake servers used only by the tests:
  * fake OpenAI-compatible LLM (so the LLM code path is tested without a key)
  * fake n8n 'approved' webhook

Author: Priyanshi Raj
"""
from __future__ import annotations

import json
import re
import socket
import threading
import time

import uvicorn
from fastapi import FastAPI, Request

# ------------------------------------------------------------------ fake LLM
llm_app = FastAPI()
CALLS: list[str] = []


def _chunks(user: str) -> list[tuple[str, str]]:
    out = []
    for m in re.finditer(r"\[([^\]\s,]+#c\d+)(?:, page \d+)?\]\n(.+?)(?=\n\n\[|\n\n[A-Z]{3,}|\Z)", user, re.S):
        out.append((m.group(1), m.group(2)))
    return out


def _first_sentence(text: str) -> str:
    for s in re.split(r"(?<=\.)\s+", text):
        if len(s.split()) > 6:
            return s.strip()
    return text[:120]


@llm_app.post("/v1/chat/completions")
async def chat(req: Request):
    body = await req.json()
    system, user = body["messages"][0]["content"], body["messages"][1]["content"]
    ch = _chunks(user)
    if "CONTENT ANALYST" in system:
        CALLS.append("analyst")
        a, b = ch[0], ch[1]
        out = {"title": "Notes", "summary": "s", "learning_objectives": ["x"],
               "key_concepts": [{"term": "Term", "definition": _first_sentence(a[1]), "citations": [a[0]]}],
               "sections": [{"heading": "H", "points": [
                   {"text": _first_sentence(a[1]), "citations": [a[0]]},
                   {"text": _first_sentence(b[1]), "citations": [a[0]]},  # wrong citation -> should be corrected
                   {"text": "Jan Ingenhousz discovered this in 1779 in London.", "citations": [a[0]]},  # hallucination
               ]}]}
    elif "help test a fact-checking agent" in system:
        CALLS.append("demo")
        out = {"question": "Who discovered it in 1779?", "options": ["Jan Ingenhousz", "Darwin", "Newton", "Curie"],
               "answer_index": 0, "explanation": "history"}
    elif "objected to one of your questions" in system:
        CALLS.append("revise")
        cid, text = ch[0]
        s = _first_sentence(text)
        out = {"action": "revise", "argument": f"Rewrote from {cid}",
               "question": {"question": f"Which statement is in the material? ({cid})", "options": [s, "Wrong A", "Wrong B", "Wrong C"],
                            "answer_index": 0, "explanation": s, "citations": [cid], "proposed_difficulty": "hard"}}
    elif "QUIZ CREATOR" in system:
        CALLS.append("creator")
        qs = []
        for cid, text in ch[:3]:
            s = _first_sentence(text)
            qs.append({"question": f"Which statement is correct about {cid}?", "options": [s, "Wrong 1", "Wrong 2", "Wrong 3"],
                       "answer_index": 0, "explanation": s, "citations": [cid], "proposed_difficulty": "medium"})
        out = {"questions": qs}
    elif "ACCURACY REVIEWER" in system:
        CALLS.append("reviewer")
        bad = "1779" in user or '"citations": []' in user
        out = {"verdict": "unsupported" if bad else "supported", "reason": "fake judge",
               "evidence_ids": [], "suggested_fix": "use the material"}
    else:
        out = {}
    return {"choices": [{"message": {"role": "assistant", "content": "```json\n" + json.dumps(out) + "\n```"}}]}


# ------------------------------------------------------------------ fake n8n
n8n_app = FastAPI()
RECEIVED: list[dict] = []


@n8n_app.post("/webhook/study-pack/approved")
async def approved(req: Request):
    body = await req.json()
    RECEIVED.append(body)
    return {"stored": True, "file": f"/files/{body['run_id']}.json", "email_sent_to": body["teacher_email"]}


# ------------------------------------------------------------------ helpers
def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def serve(app, port: int) -> uvicorn.Server:
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    return server
