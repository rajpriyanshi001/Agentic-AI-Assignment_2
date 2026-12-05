"""Very small JSON file store for runs (one file per run in data/runs/).

Author: Priyanshi Raj
"""
from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone

from .config import settings

_lock = threading.RLock()


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_run(params: dict, initiated_by: str, llm_mode: str) -> dict:
    run = {
        "id": "run-" + uuid.uuid4().hex[:8],
        "created_at": now(),
        "updated_at": now(),
        "initiated_by": initiated_by,
        "status": "queued",
        "version": 1,
        "params": params,
        "llm_mode": llm_mode,
        "notes": None,
        "questions": [],
        "removed_questions": [],
        "reviews": [],
        "conflicts": [],
        "a2a": [],
        "trace": [],
        "teacher_decisions": [],
        "history": [],
        "final": None,
        "n8n": {},
        "errors": [],
    }
    save(run)
    return run


def save(run: dict) -> None:
    run["updated_at"] = now()
    with _lock:
        path = settings.RUNS_DIR / f"{run['id']}.json"
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(run, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)


def load(run_id: str) -> dict | None:
    path = settings.RUNS_DIR / f"{run_id}.json"
    if not path.exists():
        return None
    with _lock:
        return json.loads(path.read_text(encoding="utf-8"))


def list_runs() -> list[dict]:
    out = []
    for p in sorted(settings.RUNS_DIR.glob("run-*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            r = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        out.append({k: r.get(k) for k in ("id", "created_at", "status", "version", "initiated_by", "params", "llm_mode")})
    return out
