"""Central configuration. Every value comes from environment variables (.env).

Author: Priyanshi Raj
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


class Settings:
    # ---- LLM (any OpenAI-compatible API: Gemini, Groq, OpenAI, Ollama) ----
    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "gemini").lower()  # gemini | groq | openai | ollama | offline
    LLM_API_KEY: str = os.getenv("LLM_API_KEY", "")
    LLM_MODEL: str = os.getenv("LLM_MODEL", "gemini-2.5-flash")
    LLM_BASE_URL: str = os.getenv("LLM_BASE_URL", "")  # optional override
    LLM_TIMEOUT: float = float(os.getenv("LLM_TIMEOUT", "150"))

    # ---- RAG ----
    CHUNK_SIZE_WORDS: int = int(os.getenv("CHUNK_SIZE_WORDS", "120"))
    CHUNK_OVERLAP_WORDS: int = int(os.getenv("CHUNK_OVERLAP_WORDS", "30"))
    TOP_K: int = int(os.getenv("TOP_K", "6"))
    SUPPORT_THRESHOLD: float = float(os.getenv("SUPPORT_THRESHOLD", "0.45"))

    # ---- Agents / workflow ----
    MAX_REVISION_ROUNDS: int = int(os.getenv("MAX_REVISION_ROUNDS", "2"))
    DEFAULT_NUM_QUESTIONS: int = int(os.getenv("DEFAULT_NUM_QUESTIONS", "6"))

    # ---- A2A specialist ----
    A2A_SPECIALIST_URL: str = os.getenv("A2A_SPECIALIST_URL", "http://localhost:8001")

    # ---- n8n ----
    N8N_START_WEBHOOK_URL: str = os.getenv("N8N_START_WEBHOOK_URL", "http://localhost:5678/webhook/study-pack/start")
    N8N_APPROVED_WEBHOOK_URL: str = os.getenv("N8N_APPROVED_WEBHOOK_URL", "http://localhost:5678/webhook/study-pack/approved")
    # How n8n (often inside Docker) can reach this backend
    BACKEND_URL_FOR_N8N: str = os.getenv("BACKEND_URL_FOR_N8N", "http://host.docker.internal:8000")
    N8N_SHARED_SECRET: str = os.getenv("N8N_SHARED_SECRET", "change-me")

    # ---- People ----
    TEACHER_EMAIL: str = os.getenv("TEACHER_EMAIL", "teacher@example.com")
    EMAIL_FROM: str = os.getenv("EMAIL_FROM", os.getenv("TEACHER_EMAIL", "study-assistant@example.com"))
    APP_AUTHOR: str = "Priyanshi Raj"

    # ---- Storage ----
    DATA_DIR: Path = Path(os.getenv("DATA_DIR", str(ROOT_DIR / "data")))
    UPLOAD_DIR: Path = DATA_DIR / "uploads"
    RUNS_DIR: Path = DATA_DIR / "runs"
    APPROVED_DIR: Path = DATA_DIR / "approved"
    A2A_LOG_FILE: Path = DATA_DIR / "a2a_exchanges.jsonl"


settings = Settings()
for _d in (settings.DATA_DIR, settings.UPLOAD_DIR, settings.RUNS_DIR, settings.APPROVED_DIR):
    _d.mkdir(parents=True, exist_ok=True)
