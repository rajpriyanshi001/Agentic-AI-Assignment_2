# Evidence: human approval and rejection

Run `run-3fe748f4` - initiated by **n8n**.

Start response: `{"via": "n8n", "n8n_response": {"ok": true, "initiated_by": "n8n", "run_id": "run-3fe748f4", "status": "queued", "message": "Agents are working. Review and approve in the teacher UI."}}`

## Decisions

| Version | Decision | Teacher | Comments | Questions | Time |
|---|---|---|---|---|---|
| v1 | rejected (revise) | Priyanshi Raj (acting as teacher) | Q1 only tests recall of a definition. Please replace it with a question about a different part of the material. | Q1 | 2026-12-05T21:23:18+00:00 |
| v2 | approved | Priyanshi Raj (acting as teacher) | Approved after revision. Good citations. |  | 2026-12-05T21:23:20+00:00 |

## Effect of the rejection (v1 -> v2)

Teacher feedback: _Q1 only tests recall of a definition. Please replace it with a question about a different part of the material._

- v1 Q1: Which of the following best describes Photosynthesis?
- v2 revised question: Fill in the blank: Calvin cycle is the second stage of photosynthesis and it takes place in the _____.  `[photosynthesis.md#c4]`

## Final status

- status: **finalized**
- n8n delivery: `{"ts": "2026-12-05T21:23:20+00:00", "ok": true, "response": {"stored": true, "file": "/home/node/.n8n-files/approved/run-3fe748f4-v2.json", "stored_at": "2026-12-05T21:23:20.120Z", "email_sent_to": "teacher.demo@example.com"}}`

Nothing was sent to n8n or emailed before the approval: `final` stayed `null` while the run was `awaiting_approval`.