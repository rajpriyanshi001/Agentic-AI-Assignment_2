# Evidence: n8n executions

Read from the database of the n8n instance (n8n 2.50.7) that ran the exported workflow `n8n/study_pack_workflow.json` during the evidence run (imported unchanged except for the SMTP credential, which pointed to a local test mail server).

| Execution | Status | Trigger | Started (UTC) | Finished (UTC) | Nodes executed |
|---|---|---|---|---|---|
| 7 | success | webhook | 2026-12-05 21:23:15.999 | 2026-12-05 21:23:16.028 | Start Generation (Webhook) → Call Agent Backend → Respond: Run Started |
| 8 | success | webhook | 2026-12-05 21:23:20.101 | 2026-12-05 21:23:20.150 | Approved Pack (Webhook) → Prepare Record → Convert to JSON File → Save Approved Pack → Email Teacher → Respond: Stored |
| 9 | success | webhook | 2026-12-05 21:23:29.420 | 2026-12-05 21:23:29.469 | Start Generation (Webhook) → Call Agent Backend → Respond: Run Started |

The first row is flow A for the evidence run (n8n initiated the agent run), the second is flow B (stored the teacher-approved pack as a JSON file and emailed the teacher), the third is flow A for the second run shown in screenshots 01–02 (still awaiting approval).