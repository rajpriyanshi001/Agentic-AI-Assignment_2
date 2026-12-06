# Evidence — Study Material & Quiz Generator (Priyanshi Raj)

All files here come from **one real end-to-end run** of the full system:

* LLM: **Google Gemini (`gemini-3.5-flash`)**
* A2A specialist (separate process, port 8001) + backend (port 8000)
* **n8n** (Docker) running the exported workflow `n8n/study_pack_workflow.json`
* Email sent by n8n through **Gmail SMTP**

The run was started through n8n, **rejected once** by the teacher (v1 → v2), **approved**, stored by n8n as a JSON
file and emailed to the teacher. The text files were produced with
`python scripts/generate_evidence.py --via n8n --topic photosynthesis`.

| Requirement | Evidence |
|---|---|
| **RAG citations** | [`rag_citations.md`](rag_citations.md) — every note/question with its chunk ids **and** the cited source text; screenshots `03_quiz_with_rag_citations.png`, `04_citation_source_chunk.png` |
| **Real A2A exchange** | [`a2a_exchange.json`](a2a_exchange.json) — Agent Card + raw JSON-RPC `message/send` request + `Task` response with artifact; screenshot `05_a2a_exchange.png` |
| **Conflict handling** | [`conflict_handling.md`](conflict_handling.md) — off-material question flagged *unsupported* by the Accuracy Reviewer and revised by the Quiz Creator; difficulty disagreement with the A2A specialist; teacher override. Screenshot `02_conflict_unsupported_question.png` |
| **Human approval / rejection** | [`approval_and_rejection.md`](approval_and_rejection.md) — v1 rejected with feedback → v2 → approved. Screenshots `01_awaiting_teacher_approval.png`, `06_approved_finalized_with_rejection_history.png` |
| **n8n initiates + stores** | screenshots `09_n8n_executions.png` (both flows green) and `10_n8n_workflow_canvas.png`; [`n8n_stored_pack.json`](n8n_stored_pack.json) is the file n8n wrote |
| **Received email** | screenshot `08_email_received.png` (Gmail inbox) and [`email_received.eml`](email_received.eml) (the raw email) |
| Collaboration / coordination | [`agent_trace.md`](agent_trace.md), screenshot `07_agent_trace.png` |
| Everything | [`run_record.json`](run_record.json) — the full run record |
