# Evidence — Study Material & Quiz Generator (Priyanshi Raj)

These files were produced by **one real end-to-end run** of the whole system:
A2A specialist (port 8001) + backend (port 8000) + **n8n running the exported workflow** `n8n/study_pack_workflow.json`.
The run was started through n8n, rejected once by the teacher, revised by the agents, approved, stored by n8n and emailed.
It was created with `python scripts/generate_evidence.py --via n8n --topic photosynthesis`.

| Requirement | Evidence file(s) |
|---|---|
| **RAG citations** | [`rag_citations.md`](rag_citations.md) (every note/question with its chunk ids **and** the cited source text), screenshots `03_quiz_with_rag_citations.png`, `04_citation_source_chunk.png` |
| **Real A2A exchange** | [`a2a_exchange.json`](a2a_exchange.json) (Agent Card + raw JSON-RPC `message/send` request + `Task` response with artifact, one per version), screenshot `05_a2a_exchange.png` |
| **Conflict handling** | [`conflict_handling.md`](conflict_handling.md): unsupported question → Quiz Creator defends → defense rejected → question revised; difficulty disagreement with the A2A specialist; teacher override. Screenshot `02_conflict_unsupported_question.png` |
| **Human approval / rejection** | [`approval_and_rejection.md`](approval_and_rejection.md): v1 rejected with feedback on Q1 → v2 → approved. Screenshots `01_awaiting_teacher_approval.png`, `06_approved_finalized_with_rejection_history.png` |
| **n8n initiates + stores** | [`n8n_executions.md`](n8n_executions.md) (both flows, all nodes, status success), [`n8n_stored_pack.json`](n8n_stored_pack.json) (the file n8n wrote) |
| **Received email** | [`email_received.eml`](email_received.eml) (the raw email n8n sent), screenshot `08_email_received.png` |
| Collaboration / coordination | [`agent_trace.md`](agent_trace.md), screenshot `07_agent_trace.png` |
| Everything | [`run_record.json`](run_record.json) — the full run record |

## Two honest notes about this run

1. **LLM mode was `offline (rule-based)`** because no API key was available in the build environment. In this mode the agents use
   deterministic rules instead of an LLM; the RAG retrieval, citations, A2A call, review/revision loop, conflict rules,
   approval gate and n8n flow are exactly the same code paths. The LLM path itself is covered by `tests/test_all.py::test_pipeline_with_llm_client`.
2. **The email went to a local test mail server** (an SMTP sink on 127.0.0.1), not to a real inbox.

## Re-create the evidence with your own LLM key and real inbox (recommended before submitting)

1. Set `LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL`, `TEACHER_EMAIL`, `EMAIL_FROM` in `.env`; set the Gmail SMTP credential in n8n.
2. Start the 3 services (README section 4) and make the workflow Active/Published.
3. Run `python scripts/generate_evidence.py --via n8n --topic photosynthesis` — it overwrites the `.md`/`.json` files here.
4. Add your own screenshots to `evidence/screenshots/`:
   * `09_gmail_inbox_received.png` — the email in your real inbox
   * `10_n8n_executions.png` — n8n → *Executions* list showing both flows green
   * `11_n8n_workflow_canvas.png` — the workflow canvas
