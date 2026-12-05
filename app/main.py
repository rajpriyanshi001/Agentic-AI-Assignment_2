"""FastAPI backend + teacher web UI.

Run:  uvicorn app.main:app --port 8000      then open http://localhost:8000

Author: Priyanshi Raj
"""
from __future__ import annotations

import json
import logging
import shutil
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, File, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import a2a_client, llm, store
from .agents import coordinator
from .config import ROOT_DIR, settings
from .rag import index

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
STATIC = Path(__file__).parent / "static"
SAMPLES = ROOT_DIR / "sample_docs"
ALLOWED = {".pdf", ".txt", ".md", ".markdown"}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if not any(settings.UPLOAD_DIR.iterdir()) and SAMPLES.exists():
        _copy_samples()  # first start: index the sample course material
    index.rebuild()
    yield


app = FastAPI(title="Study Material & Quiz Generator (multi-agent)", version="1.0.0",
              description="Agentic AI Assignment 2 - Priyanshi Raj", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


def _copy_samples() -> None:
    for f in SAMPLES.iterdir():
        if f.suffix.lower() in ALLOWED:
            shutil.copy(f, settings.UPLOAD_DIR / f.name)


# ------------------------------------------------------------------ models
class GenerateParams(BaseModel):
    topic: str = ""
    num_questions: int = Field(default=settings.DEFAULT_NUM_QUESTIONS, ge=1, le=20)
    docs: list[str] = []
    inject_unsupported: bool = False


class Decision(BaseModel):
    teacher: str = "Teacher"
    comments: str = ""
    mode: str = "revise"          # for reject: revise | discard
    question_ids: list[str] = []  # for reject: only revise these


# ------------------------------------------------------------------ UI + health
@app.get("/")
def ui():
    return FileResponse(STATIC / "index.html")


@app.get("/api/health")
def health():
    a2a_ok, card = False, None
    try:
        card = a2a_client.discover()
        a2a_ok = True
    except Exception:
        pass
    return {
        "app": "Study Material & Quiz Generator", "author": settings.APP_AUTHOR,
        "llm_mode": llm.mode_label(), "documents": index.documents(), "chunks": len(index.chunks),
        "a2a_specialist": {"url": settings.A2A_SPECIALIST_URL, "reachable": a2a_ok, "name": card and card.get("name")},
        "n8n": {"start_webhook": settings.N8N_START_WEBHOOK_URL, "approved_webhook": settings.N8N_APPROVED_WEBHOOK_URL},
        "teacher_email": settings.TEACHER_EMAIL,
    }


# ------------------------------------------------------------------ documents / RAG
@app.get("/api/documents")
def documents():
    return index.documents()


@app.post("/api/documents")
async def upload(files: list[UploadFile] = File(...)):
    saved = []
    for f in files:
        name = Path(f.filename or "").name
        if Path(name).suffix.lower() not in ALLOWED:
            raise HTTPException(400, f"{name}: only .pdf, .txt, .md are supported")
        (settings.UPLOAD_DIR / name).write_bytes(await f.read())
        saved.append(name)
    index.rebuild()
    return {"saved": saved, "documents": index.documents()}


@app.post("/api/documents/load-samples")
def load_samples():
    _copy_samples()
    index.rebuild()
    return index.documents()


@app.delete("/api/documents/{name}")
def delete_document(name: str):
    path = settings.UPLOAD_DIR / Path(name).name
    if path.exists():
        path.unlink()
    index.rebuild()
    return index.documents()


@app.get("/api/chunks/{chunk_id:path}")
def chunk(chunk_id: str):
    c = index.get(chunk_id)
    if not c:
        raise HTTPException(404, "unknown chunk")
    return c.to_dict()


@app.get("/api/search")
def search(q: str, k: int = 5):
    return [{"score": s, **c.to_dict()} for c, s in index.retrieve(q, k=k)]


# ------------------------------------------------------------------ starting runs
@app.post("/api/start")
def start_via_n8n(p: GenerateParams):
    """UI button: ask n8n to initiate generation (n8n then calls /api/generate)."""
    body = {**p.model_dump(), "backend_url": settings.BACKEND_URL_FOR_N8N, "secret": settings.N8N_SHARED_SECRET,
            "teacher_email": settings.TEACHER_EMAIL}
    try:
        with httpx.Client(timeout=30) as c:
            r = c.post(settings.N8N_START_WEBHOOK_URL, json=body)
            r.raise_for_status()
            return {"via": "n8n", "n8n_response": r.json()}
    except Exception as exc:
        raise HTTPException(502, f"Could not reach n8n start webhook ({settings.N8N_START_WEBHOOK_URL}): {exc}. "
                                 "Is n8n running and the workflow active?")


@app.post("/api/generate", status_code=202)
def generate_from_n8n(p: GenerateParams, x_shared_secret: str = Header(default="")):
    """Called BY n8n. Starts the agent pipeline in the background and returns the run id."""
    if x_shared_secret != settings.N8N_SHARED_SECRET:
        raise HTTPException(401, "bad shared secret")
    run = store.new_run(p.model_dump(), initiated_by="n8n", llm_mode=llm.mode_label())
    coordinator.start_async(run["id"])
    return {"run_id": run["id"], "status": run["status"], "review_url": f"/#/{run['id']}"}


@app.post("/api/runs/direct", status_code=202)
def generate_direct(p: GenerateParams):
    """Developer shortcut when n8n is not running."""
    run = store.new_run(p.model_dump(), initiated_by="ui-direct", llm_mode=llm.mode_label())
    coordinator.start_async(run["id"])
    return {"run_id": run["id"], "status": run["status"]}


# ------------------------------------------------------------------ runs + teacher gate
@app.get("/api/runs")
def runs():
    return store.list_runs()


@app.get("/api/runs/{run_id}")
def get_run(run_id: str):
    run = store.load(run_id)
    if not run:
        raise HTTPException(404, "run not found")
    return run


@app.post("/api/runs/{run_id}/approve")
def approve(run_id: str, d: Decision):
    try:
        return coordinator.approve(run_id, d.teacher, d.comments)
    except ValueError as e:
        raise HTTPException(409, str(e))


@app.post("/api/runs/{run_id}/reject")
def reject(run_id: str, d: Decision):
    try:
        return coordinator.reject(run_id, d.teacher, d.comments, d.mode, d.question_ids)
    except ValueError as e:
        raise HTTPException(409, str(e))


@app.post("/api/runs/{run_id}/retry-n8n")
def retry_n8n(run_id: str):
    run = store.load(run_id)
    if not run or not run.get("final"):
        raise HTTPException(409, "run is not approved yet")
    return coordinator.deliver_to_n8n(run_id)


@app.get("/api/a2a/log")
def a2a_log(limit: int = 5):
    if not settings.A2A_LOG_FILE.exists():
        return []
    lines = settings.A2A_LOG_FILE.read_text(encoding="utf-8").strip().splitlines()
    return [json.loads(x) for x in lines[-limit:]]
