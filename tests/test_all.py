"""End-to-end and unit tests. Run: pytest -q     Author: Priyanshi Raj"""
import time

from fastapi.testclient import TestClient

from a2a_specialist.server import app as a2a_app
from app import store
from app.agents import coordinator
from app.config import settings
from app.rag import chunk_text, index, support_score
from tests import fakes


# ------------------------------------------------------------------ RAG
def test_chunking_and_retrieval_with_citation_ids():
    assert len(chunk_text("word " * 300, 120, 30)) == 3
    hits = index.retrieve("enzyme that fixes carbon dioxide RuBisCO", k=3)
    assert hits and hits[0][0].doc == "photosynthesis.md"
    assert "#c" in hits[0][0].id
    pdf_hits = index.retrieve("Round Robin time quantum", k=1)
    assert pdf_hits[0][0].doc.endswith(".pdf") and pdf_hits[0][0].page in (1, 2)


def test_support_score():
    ev = "RuBisCO is the enzyme that fixes carbon dioxide in the Calvin cycle."
    assert support_score("Which enzyme fixes carbon dioxide? RuBisCO", ev) > 0.6
    assert support_score("Jan Ingenhousz discovered it in 1779", ev) < 0.2


# ------------------------------------------------------------------ A2A server
def test_a2a_agent_card_and_message_send():
    c = TestClient(a2a_app)
    card = c.get("/.well-known/agent-card.json").json()
    assert card["skills"][0]["id"] == "calibrate_quiz" and card["preferredTransport"] == "JSONRPC"
    req = {"jsonrpc": "2.0", "id": "1", "method": "message/send", "params": {"message": {
        "kind": "message", "role": "user", "messageId": "m1",
        "parts": [{"kind": "data", "data": {"questions": [
            {"id": "Q1", "question": "Which of the following is NOT a transport protocol?", "options": ["TCP", "UDP", "IP", "QUIC"], "answer_index": 2},
            {"id": "Q2", "question": "Compare TCP and UDP flow control.", "options": ["a", "b", "c", "d"], "answer_index": 0}]}}]}}}
    res = c.post("/", json=req).json()["result"]
    assert res["kind"] == "task" and res["status"]["state"] == "completed"
    ratings = res["artifacts"][0]["parts"][0]["data"]["ratings"]
    assert ratings[0]["bloom_level"] == "analyze" and "negative_phrasing" in ratings[0]["flags"]
    # task can be fetched again
    assert c.post("/", json={"jsonrpc": "2.0", "id": "2", "method": "tasks/get", "params": {"id": res["id"]}}).json()["result"]["id"] == res["id"]
    assert c.post("/", json={"jsonrpc": "2.0", "id": "3", "method": "nope"}).json()["error"]["code"] == -32601


# ------------------------------------------------------------------ full pipeline, offline mode
def _run(params):
    run = store.new_run(params, "test", "offline")
    coordinator.run_pipeline(run["id"])
    return store.load(run["id"])


def _wait(run_id, status, timeout=20):
    for _ in range(timeout * 10):
        r = store.load(run_id)
        if r["status"] == status:
            return r
        time.sleep(0.1)
    raise AssertionError(f"status stayed {r['status']}")


def test_pipeline_conflict_a2a_and_teacher_approval():
    r = _run({"topic": "photosynthesis", "num_questions": 5, "docs": [], "inject_unsupported": True})
    assert r["status"] == "awaiting_approval", r["errors"]
    assert r["final"] is None  # nothing is final before the teacher acts
    for q in r["questions"]:
        assert q["citations"] and q["review"]["verdict"] in ("supported", "partially_supported")
        assert q.get("difficulty") and q.get("bloom_level")
    types = {c["type"] for c in r["conflicts"]}
    assert "unsupported_question" in types
    unsupported = next(c for c in r["conflicts"] if c["type"] == "unsupported_question")
    assert unsupported["rounds"][0]["Quiz Creator"].startswith("defend")
    assert r["a2a"] and r["a2a"][0]["ok"] and r["a2a"][0]["response"]["result"]["kind"] == "task"

    # teacher rejects one question -> revision -> new version
    coordinator.reject(r["id"], "Ms. Rao", "Q1 is too easy, ask something else", "revise", ["Q1"])
    r2 = _wait(r["id"], "awaiting_approval")
    assert r2["version"] == 2 and r2["history"][0]["version"] == 1
    assert any(c["type"] == "teacher_override" for c in r2["conflicts"])

    # teacher approves -> stored + sent to n8n
    fakes.RECEIVED.clear()
    r3 = coordinator.approve(r["id"], "Ms. Rao", "Looks good")
    assert r3["status"] == "finalized", r3["n8n"]
    assert fakes.RECEIVED and fakes.RECEIVED[0]["pack"]["approved_by"] == "Ms. Rao"
    assert (settings.APPROVED_DIR / f"{r['id']}.json").exists()
    assert fakes.RECEIVED[0]["pack"]["sources"]


def test_reject_discard():
    r = _run({"topic": "TCP UDP transport layer", "num_questions": 3, "docs": [], "inject_unsupported": False})
    out = coordinator.reject(r["id"], "Ms. Rao", "Wrong unit", "discard")
    assert out["status"] == "rejected" and out["final"] is None


# ------------------------------------------------------------------ full pipeline through the LLM code path (fake LLM)
def test_pipeline_with_llm_client(services):
    old = (settings.LLM_PROVIDER, settings.LLM_BASE_URL, settings.LLM_API_KEY)
    settings.LLM_PROVIDER, settings.LLM_BASE_URL, settings.LLM_API_KEY = "openai", services["llm_url"], "test-key"
    try:
        r = _run({"topic": "photosynthesis", "num_questions": 3, "docs": [], "inject_unsupported": True})
    finally:
        settings.LLM_PROVIDER, settings.LLM_BASE_URL, settings.LLM_API_KEY = old
    assert r["status"] == "awaiting_approval", r["errors"]
    note_conf = next(c for c in r["conflicts"] if c["type"] == "note_support")
    actions = {d["action"] for d in note_conf["details"]}
    assert "removed_unsupported" in actions and "citation_corrected" in actions
    assert {"analyst", "creator", "reviewer", "revise", "demo"} <= set(fakes.CALLS)
    assert any(c["type"] == "unsupported_question" and c["outcome"] == "revised" for c in r["conflicts"])


# ------------------------------------------------------------------ HTTP API
def test_api_endpoints():
    from app.main import app
    c = TestClient(app)
    assert c.get("/api/health").json()["author"] == "Priyanshi Raj"
    assert c.get("/api/search", params={"q": "three-way handshake"}).json()[0]["doc"] == "computer_networks_tcp_ip.md"
    assert c.post("/api/generate", json={"topic": "x"}).status_code == 401  # n8n secret required
    res = c.post("/api/generate", json={"topic": "CPU scheduling", "num_questions": 2},
                 headers={"X-Shared-Secret": settings.N8N_SHARED_SECRET})
    assert res.status_code == 202
    rid = res.json()["run_id"]
    assert _wait(rid, "awaiting_approval")["initiated_by"] == "n8n"
