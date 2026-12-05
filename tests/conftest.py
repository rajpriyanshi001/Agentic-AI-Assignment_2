"""Test setup: isolated data folder, sample docs indexed, A2A specialist +
fake n8n running on free ports. Author: Priyanshi Raj"""
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="studypack-test-")
os.environ["LLM_PROVIDER"] = "offline"

import pytest  # noqa: E402

from app.config import settings  # noqa: E402
from app.rag import index  # noqa: E402
from tests import fakes  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def services():
    for f in (ROOT / "sample_docs").iterdir():
        shutil.copy(f, settings.UPLOAD_DIR / f.name)
    index.rebuild()

    from a2a_specialist import server as a2a_server
    a2a_port, n8n_port, llm_port = fakes.free_port(), fakes.free_port(), fakes.free_port()
    a2a_server.AGENT_CARD["url"] = f"http://127.0.0.1:{a2a_port}/"
    servers = [fakes.serve(a2a_server.app, a2a_port), fakes.serve(fakes.n8n_app, n8n_port), fakes.serve(fakes.llm_app, llm_port)]
    settings.A2A_SPECIALIST_URL = f"http://127.0.0.1:{a2a_port}"
    settings.N8N_APPROVED_WEBHOOK_URL = f"http://127.0.0.1:{n8n_port}/webhook/study-pack/approved"
    yield {"llm_url": f"http://127.0.0.1:{llm_port}/v1"}
    for s in servers:
        s.should_exit = True
