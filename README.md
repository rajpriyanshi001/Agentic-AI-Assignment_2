# Agentic AI Assignment 2 — Study Material & Quiz Generator

**Author:** Priyanshi Raj
**Problem statement chosen:** #2 — Study Material and Quiz Generator

A multi-agent assistant that turns uploaded course material into **cited study notes** and a **multiple-choice quiz**.
Three agents (Content Analyst, Quiz Creator, Accuracy Reviewer) collaborate through a Coordinator. Every note and question
is grounded with **RAG citations**. A remote **Pedagogy Specialist** is reached through the **A2A protocol**.
Unsupported questions are detected and revised (**conflict handling**). **n8n** starts the generation and stores the approved
output, and nothing is final until a **teacher approves** it. After approval, n8n emails the teacher.

![Workflow diagram](docs/workflow_diagram.png)

---

## 1. How each requirement is met

| Requirement | Where / how |
|---|---|
| Content Analyst, Quiz Creator, Accuracy Reviewer agents | `app/agents/content_analyst.py`, `quiz_creator.py`, `accuracy_reviewer.py` |
| Collaboration & coordination | `app/agents/coordinator.py` runs the pipeline; agents talk through a shared trace (the "Agent trace" tab shows every message: who → whom, what) |
| RAG to support notes and answers | `app/rag.py`: chunking, BM25 retrieval, citation ids like `photosynthesis.md#c4` (PDFs also carry the page number). Every note point and every question has citations, and you can click them in the UI to see the source text |
| One specialist through A2A | `a2a_specialist/server.py` is a **separate process** (port 8001) with an Agent Card at `/.well-known/agent-card.json` and JSON-RPC `message/send` / `tasks/get`. `app/a2a_client.py` discovers it, checks the skill, and sends the questions. Raw request/response logged to `data/a2a_exchanges.jsonl` |
| Identify unsupported questions and revise them | The Accuracy Reviewer checks each question (LLM judge + word-overlap "grounding score" against the retrieved evidence). The Quiz Creator must **revise** or **defend** an unsupported question. A defense without a citation is rejected. After 2 rounds, a question that is still unsupported is removed |
| Conflict resolution | Four logged conflict types with explicit rules (see section 5) |
| n8n initiates generation | n8n flow A: `Webhook /study-pack/start` → `HTTP Request POST /api/generate` |
| n8n stores approved output | n8n flow B: `Webhook /study-pack/approved` → validate approval → `Convert to JSON File` → `Save Approved Pack` (file on disk) → `Send Email` |
| Teacher approval before finalization | Every run stops at `awaiting_approval`. The teacher can **Approve**, **Reject & request revision** (optionally for selected questions → new version), or **Reject & discard** |
| Evidence | `evidence/` folder (section 9) |
| No secrets in GitHub | `.env` is git-ignored; `.env.example` has placeholders; the SMTP password lives only inside n8n credentials |

---

## 2. Agent roles

| Agent | Role | Inputs → outputs |
|---|---|---|
| **Coordinator** | Plans the job, calls the agents in order, applies the conflict rules, consults the A2A specialist, enforces the teacher-approval gate, hands approved output to n8n | run parameters → final study pack |
| **Content Analyst** | Retrieves the most relevant chunks (RAG) and writes study notes: summary, learning objectives, key concepts, sections. Every point cites its chunk | topic + documents → cited notes |
| **Quiz Creator** | Writes 4-option MCQs (one correct answer) from the notes + chunks, with citations and a proposed difficulty. When challenged it **revises** or **defends** the question. Teacher feedback forces a revision | notes → questions |
| **Accuracy Reviewer** | Independent fact checker. Checks notes (fixes wrong citations, removes unsupported points) and each question: `supported` / `partially_supported` / `unsupported`, with reason, evidence ids and a suggested fix | questions + retrieved evidence → verdicts |
| **Pedagogy Specialist (A2A, remote)** | Separate service. Rates each question's Bloom's-taxonomy level and difficulty, and flags item-writing problems (negative phrasing, giveaway answer length, duplicate options) | A2A `message/send` → A2A `Task` with an artifact |
| **Teacher (human)** | Reviews notes, quiz, conflicts and the A2A result; approves or rejects with feedback | UI decision |

---

## 3. Architecture

```
                ┌──────────── n8n (Docker, :5678) ─────────────┐
 Teacher UI ──► │ A: Webhook /study-pack/start ─► HTTP POST /api/generate ──┐
   (:8000)      │ B: Webhook /study-pack/approved ─► check ─► JSON file ─► Email ─► Teacher inbox
                └───────────────────────────────────────────────────────────┘
                                                                            │
 FastAPI backend (:8000) ◄──────────────────────────────────────────────────┘
   Coordinator ─► Content Analyst ─► Accuracy Reviewer (notes)
               ─► Quiz Creator ⇄ Accuracy Reviewer   (review / revise / defend loop)
               ─► A2A client ── JSON-RPC message/send ──► Pedagogy Specialist (:8001, separate process)
               ─► HUMAN GATE (awaiting_approval) ─► approve ─► POST pack to n8n flow B
                                                 └► reject  ─► revise ─► new version ─► gate again
   RAG index (chunks + BM25 + citation ids) used by every agent
   LLM: any OpenAI-compatible API (Gemini / Groq / OpenAI / Ollama) or "offline" rule-based mode
```

Sequence of one run:

```mermaid
sequenceDiagram
    actor T as Teacher
    participant N as n8n
    participant C as Coordinator
    participant CA as Content Analyst
    participant QC as Quiz Creator
    participant AR as Accuracy Reviewer
    participant PS as Pedagogy Specialist (A2A)
    T->>N: POST /webhook/study-pack/start
    N->>C: POST /api/generate (shared secret)
    C->>CA: analyse(topic)
    CA->>CA: RAG retrieve chunks
    CA->>AR: notes with citations
    AR-->>C: fixed citations / removed unsupported points
    C->>QC: create quiz
    QC->>AR: draft questions
    AR-->>QC: Q6 UNSUPPORTED (no evidence)
    QC->>AR: defend ("well-known fact")
    AR-->>QC: defense rejected (outside knowledge)
    QC->>AR: revised question citing doc#cN
    AR-->>C: supported
    C->>PS: A2A message/send (questions)
    PS-->>C: Task + artifact (Bloom, difficulty, flags)
    C->>T: awaiting_approval
    T->>C: Reject + feedback (Q1)  → new version
    T->>C: Approve
    C->>N: POST /webhook/study-pack/approved (pack)
    N->>N: save JSON file
    N->>T: email with the approved pack
```

Diagram files: `docs/workflow_diagram.png`, `docs/workflow_diagram.svg` (source: `docs/workflow_diagram.dot`).

### Project structure

```
app/
  main.py              FastAPI API + serves the teacher UI
  config.py            settings from .env
  rag.py               loading, chunking, BM25 retrieval, grounding score
  llm.py               OpenAI-compatible LLM client (+ offline mode)
  a2a_client.py        A2A discovery + message/send client
  store.py             JSON run store (data/runs/)
  agents/
    coordinator.py     pipeline, conflict rules, approval gate, n8n delivery
    content_analyst.py quiz_creator.py accuracy_reviewer.py base.py
  static/index.html    teacher console
a2a_specialist/
  server.py            A2A server (Agent Card + JSON-RPC)
  calibrator.py        Bloom level / difficulty / item-quality rules
n8n/study_pack_workflow.json   exported n8n workflow (import this)
sample_docs/           3 sample course documents (2 Markdown, 1 PDF)
docs/                  workflow diagram
evidence/              proof of RAG citations, A2A, conflicts, approval/rejection, email
scripts/               check_llm.py, build_n8n_workflow.py, make_sample_pdf.py, generate_evidence.py
tests/                 pytest suite (fake LLM + fake n8n servers)
docker-compose.yml     runs n8n
.env.example           configuration template (no secrets)
```

---

## 4. Setup (step by step)

### Prerequisites
* **Python 3.10+** (`python3 --version`)
* **Docker Desktop** (for n8n) — or Node.js 20+ if you prefer `npx n8n`
* A free **Gemini API key** from <https://aistudio.google.com/apikey> (or a Groq/OpenAI key). Without a key the app still runs in rule-based *offline* mode.
* A **Gmail account with an App Password** (Google Account → Security → 2-Step Verification → App passwords) for the email step.

### Step 1 — get the code and install dependencies
```bash
git clone https://github.com/rajpriyanshi001/Agentic-AI-Assignment_2.git
cd Agentic-AI-Assignment_2
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Step 2 — configure
```bash
cp .env.example .env                 # Windows: copy .env.example .env
```
Edit `.env`: set `LLM_API_KEY`, `TEACHER_EMAIL` (where the approval email should go), `EMAIL_FROM` (your Gmail address)
and `N8N_SHARED_SECRET` (any random text). Check the LLM:
```bash
python scripts/check_llm.py          # lists models + makes one test call
```
If it says the model is not found, copy one of the listed model names into `LLM_MODEL`.

### Step 3 — start the A2A specialist (Terminal 1)
```bash
source .venv/bin/activate
uvicorn a2a_specialist.server:app --port 8001
```
Check: <http://localhost:8001/.well-known/agent-card.json> shows the Agent Card.

### Step 4 — start the backend + teacher UI (Terminal 2)
```bash
source .venv/bin/activate
uvicorn app.main:app --host 0.0.0.0 --port 8000
```
(`--host 0.0.0.0` lets n8n inside Docker reach the backend.) Open <http://localhost:8000>. The header should show your LLM, "A2A specialist: online" and the indexed chunks
(the 3 sample documents are loaded automatically on first start).

### Step 5 — start n8n and import the workflow (Terminal 3)
```bash
docker compose up -d                 # n8n at http://localhost:5678
```
1. Open <http://localhost:5678> and create the owner account (local only).
2. **Workflows → Import from File** → choose `n8n/study_pack_workflow.json`.
3. Open the **Email Teacher** node → *Credential* → **Create new** → SMTP:
   host `smtp.gmail.com`, port `465`, SSL/TLS **on**, user = your Gmail, password = the **App Password**. Save.
4. Click **Save**, then switch the workflow to **Active** (top right; in newer n8n versions click **Publish**).
   The production URLs are now `http://localhost:5678/webhook/study-pack/start` and `.../study-pack/approved`.

> Using `npx n8n` instead of Docker: set `BACKEND_URL_FOR_N8N=http://localhost:8000` in `.env`, and in the
> *Save Approved Pack* node change the path `/home/node/.n8n-files/approved/...` to a folder inside `~/.n8n-files/`.

---

## 5. Using it (demo script)

1. In the UI, type topic **photosynthesis**, 6 questions, tick **"Inject one off-material question"**, click **Start via n8n**.
   (n8n's *Executions* tab shows flow A ran.)
2. Watch the run go `analysing → reviewing_notes → creating_quiz → reviewing_quiz → consulting_specialist → awaiting_approval`.
3. Look at the tabs:
   * **Study notes / Quiz** — blue citation chips; click one to read the source chunk (RAG evidence).
   * **Conflicts** — the injected question is flagged *unsupported*, the Quiz Creator defends it, the defense is rejected,
     and the question is rewritten from the material (or removed). Difficulty disagreements with the specialist are listed too.
   * **A2A exchange** — the real JSON-RPC request and the `Task` response from the specialist.
   * **Agent trace** — every message between agents.
4. **Reject**: enter your name and feedback, tick e.g. `Q1`, click **Reject & request revision** → version 2 appears.
5. **Approve** version 2 → status becomes `finalized`; the JSON file appears in `n8n/approved_output/`, and the email arrives.

### Conflict-resolution rules (in `coordinator.py`)
| Conflict | Parties | Rule |
|---|---|---|
| `note_support` | Content Analyst vs Accuracy Reviewer | Wrong citation → corrected to the chunk that really supports the point; unsupported point → removed |
| `unsupported_question` | Quiz Creator vs Accuracy Reviewer | **Evidence-first**: revise (max `MAX_REVISION_ROUNDS`=2); a defense without a citation is not accepted; still unsupported → removed; partially supported → kept with a warning for the teacher |
| `difficulty_disagreement` | Quiz Creator vs Pedagogy Specialist (A2A) | **Domain authority**: the specialist's difficulty/Bloom rating wins; the creator's label stays in the record |
| `teacher_override` | Teacher vs agent team | **Human authority**: the teacher's decision overrides agent consensus |

---

## 6. API (backend, port 8000)

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | LLM mode, A2A status, documents |
| POST | `/api/documents` | upload files (multipart `files`) |
| POST | `/api/documents/load-samples` | index the sample docs |
| GET | `/api/search?q=` | raw RAG retrieval |
| GET | `/api/chunks/{id}` | text of one cited chunk |
| POST | `/api/start` | UI → asks n8n to start a run |
| POST | `/api/generate` | **called by n8n** (header `X-Shared-Secret`) |
| POST | `/api/runs/direct` | start without n8n (developer shortcut) |
| GET | `/api/runs`, `/api/runs/{id}` | runs and full run record |
| POST | `/api/runs/{id}/approve` | `{teacher, comments}` |
| POST | `/api/runs/{id}/reject` | `{teacher, comments, mode: "revise"\|"discard", question_ids: []}` |
| POST | `/api/runs/{id}/retry-n8n` | resend an approved pack to n8n |
| GET | `/api/a2a/log` | last A2A exchanges |

A2A specialist (port 8001): `GET /.well-known/agent-card.json`, `POST /` (JSON-RPC 2.0: `message/send`, `tasks/get`).

---

## 7. Dependencies

Python (see `requirements.txt`): `fastapi`, `uvicorn`, `httpx`, `pydantic`, `pypdf`, `python-dotenv`, `python-multipart`;
`pytest` and `reportlab` for tests and the sample PDF. External: n8n (Docker image `n8nio/n8n`), an OpenAI-compatible LLM API,
an SMTP account. No vector database or GPU is needed — retrieval is BM25 in pure Python.

## 8. Configuration (`.env`)

| Variable | Meaning |
|---|---|
| `LLM_PROVIDER` | `gemini`, `groq`, `openai`, `ollama` or `offline` |
| `LLM_API_KEY`, `LLM_MODEL`, `LLM_BASE_URL` | LLM credentials / model / optional base URL |
| `CHUNK_SIZE_WORDS`, `CHUNK_OVERLAP_WORDS`, `TOP_K` | RAG chunking and retrieval |
| `SUPPORT_THRESHOLD` | minimum grounding score (0–1) for "supported" when no LLM judge is available |
| `MAX_REVISION_ROUNDS`, `DEFAULT_NUM_QUESTIONS` | agent loop limits |
| `A2A_SPECIALIST_URL` | where the A2A specialist runs |
| `N8N_START_WEBHOOK_URL`, `N8N_APPROVED_WEBHOOK_URL` | n8n webhooks |
| `BACKEND_URL_FOR_N8N` | how n8n reaches the backend (`host.docker.internal:8000` from Docker) |
| `N8N_SHARED_SECRET` | shared secret so `/api/generate` only accepts runs started via n8n |
| `TEACHER_EMAIL`, `EMAIL_FROM` | email recipient and sender (SMTP password stays in n8n) |

## 9. Evidence

See [`evidence/README.md`](evidence/README.md). It contains:

* `rag_citations.md` — notes and questions with their chunk citations and the source text
* `a2a_exchange.json` — the raw A2A Agent Card, JSON-RPC request and Task response
* `conflict_handling.md` — the unsupported-question conflict (defend → rejected → revised) and the difficulty disagreement
* `approval_and_rejection.md` — a rejection with feedback (v1 → v2) and the approval
* `email_received.eml` — the email produced by the approval step, and screenshots of the n8n execution + inbox

## 10. Tests

```bash
pytest -q
```
Covers RAG, the A2A server, the full pipeline (offline mode and through the LLM client against a fake OpenAI-compatible
server), the reject → revise → approve path and n8n delivery (fake webhook).

## 11. Troubleshooting

| Problem | Fix |
|---|---|
| "Could not reach n8n start webhook" | n8n not running, or the workflow is not Active/Published. Use **Start directly** to test without n8n |
| n8n "Call Agent Backend" fails with connection refused | backend not running on port 8000, or set `BACKEND_URL_FOR_N8N` correctly (Docker: `http://host.docker.internal:8000`) |
| 401 "bad shared secret" | restart the backend after changing `N8N_SHARED_SECRET` |
| "A2A specialist: offline" | start Terminal 1 (`uvicorn a2a_specialist.server:app --port 8001`) |
| LLM 404 / model not found | run `python scripts/check_llm.py` and copy a listed model into `LLM_MODEL` |
| 429 rate limit | free tiers are limited; wait a minute or use fewer questions |
| Email not sent | check the SMTP credential (Gmail App Password, port 465, SSL on) and that `EMAIL_FROM` equals the Gmail address |
| Save Approved Pack: "access to the file is not allowed" | keep `N8N_RESTRICT_FILE_ACCESS_TO=/home/node/.n8n-files` (already in `docker-compose.yml`) |

---
*Agentic AI Assignment 2 — Priyanshi Raj*
