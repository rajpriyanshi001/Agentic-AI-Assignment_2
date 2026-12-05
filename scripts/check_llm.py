"""Checks your LLM settings from .env: lists available models and makes one test call.

Run: python scripts/check_llm.py        Author: Priyanshi Raj
"""
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import llm  # noqa: E402
from app.config import settings  # noqa: E402

print("Provider:", settings.LLM_PROVIDER, "| model:", settings.LLM_MODEL)
if llm.is_offline():
    print("Offline mode (no LLM_API_KEY or LLM_PROVIDER=offline). The app will use rule-based agents.")
    sys.exit(0)

base = (settings.LLM_BASE_URL or llm.BASE_URLS.get(settings.LLM_PROVIDER, llm.BASE_URLS["openai"])).rstrip("/")
try:
    r = httpx.get(f"{base}/models", headers={"Authorization": f"Bearer {settings.LLM_API_KEY}"}, timeout=20)
    if r.status_code == 200:
        ids = [m.get("id", "") for m in r.json().get("data", [])]
        print(f"{len(ids)} models available. Some of them:")
        for i in [x for x in ids if "flash" in x or "llama" in x or "gpt" in x][:15] or ids[:15]:
            print("  ", i.replace("models/", ""))
    else:
        print("Could not list models:", r.status_code, r.text[:200])
except Exception as e:
    print("Could not list models:", e)

try:
    out = llm.chat_json("You are a test.", 'Return JSON {"ok": true, "msg": "hello"}')
    print("Test call OK:", out)
except Exception as e:
    print("Test call FAILED:", e)
    print("-> check LLM_API_KEY and LLM_MODEL in .env")
