"""Generates n8n/study_pack_workflow.json (the exported n8n workflow).

Two flows in one workflow:
  A) POST /webhook/study-pack/start     -> calls backend /api/generate (n8n INITIATES generation)
  B) POST /webhook/study-pack/approved  -> validates teacher approval, saves the pack as a JSON file,
                                           emails the teacher, replies to the backend

Author: Priyanshi Raj
"""
import json
import uuid
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "n8n" / "study_pack_workflow.json"
STORE_DIR = "/home/node/.n8n-files/approved"  # mapped to ./n8n/approved_output by docker-compose

WEBHOOK_APPROVED = "Approved Pack (Webhook)"
PREPARE = "Prepare Record"


def node(name, ntype, version, pos, params, **extra):
    return {"parameters": params, "id": str(uuid.uuid5(uuid.NAMESPACE_DNS, name)), "name": name,
            "type": ntype, "typeVersion": version, "position": pos, **extra}


nodes = [
    node("Note", "n8n-nodes-base.stickyNote", 1, [-80, -260], {
        "content": "## Study Pack Generator (Priyanshi Raj)\n**Flow A** - teacher/UI calls `/webhook/study-pack/start`; n8n starts the "
                   "agent pipeline in the backend.\n**Flow B** - after the TEACHER APPROVES in the web UI, the backend posts the pack to "
                   "`/webhook/study-pack/approved`; n8n stores it as a JSON file and emails the teacher.\n\nSet your SMTP credential on "
                   "*Email Teacher* before activating.", "height": 220, "width": 520}),
    # ---------------- Flow A: initiate generation ----------------
    node("Start Generation (Webhook)", "n8n-nodes-base.webhook", 2, [0, 0],
         {"httpMethod": "POST", "path": "study-pack/start", "responseMode": "responseNode", "options": {}},
         webhookId=str(uuid.uuid5(uuid.NAMESPACE_DNS, "study-pack-start"))),
    node("Call Agent Backend", "n8n-nodes-base.httpRequest", 4.2, [240, 0], {
        "method": "POST",
        "url": "={{ $json.body.backend_url }}/api/generate",
        "sendHeaders": True,
        "headerParameters": {"parameters": [{"name": "X-Shared-Secret", "value": "={{ $json.body.secret }}"}]},
        "sendBody": True,
        "specifyBody": "json",
        "jsonBody": "={{ JSON.stringify({ topic: $json.body.topic || '', num_questions: $json.body.num_questions || 6, "
                    "docs: $json.body.docs || [], inject_unsupported: !!$json.body.inject_unsupported }) }}",
        "options": {"timeout": 30000},
    }),
    node("Respond: Run Started", "n8n-nodes-base.respondToWebhook", 1.1, [480, 0], {
        "respondWith": "json",
        "responseBody": "={{ JSON.stringify({ ok: true, initiated_by: 'n8n', run_id: $json.run_id, status: $json.status, "
                        "message: 'Agents are working. Review and approve in the teacher UI.' }) }}",
        "options": {},
    }),
    # ---------------- Flow B: store approved output + email ----------------
    node(WEBHOOK_APPROVED, "n8n-nodes-base.webhook", 2, [0, 300],
         {"httpMethod": "POST", "path": "study-pack/approved", "responseMode": "responseNode", "options": {}},
         webhookId=str(uuid.uuid5(uuid.NAMESPACE_DNS, "study-pack-approved"))),
    node(PREPARE, "n8n-nodes-base.code", 2, [240, 300], {"jsCode": """// Only teacher-approved packs may be stored.
const b = $input.first().json.body || {};
const pack = b.pack;
if (!pack || pack.status !== 'approved' || !pack.approved_by) {
  throw new Error('Rejected: payload is not a teacher-approved study pack');
}
return [{ json: { ...pack, stored_at: new Date().toISOString(), stored_by: 'n8n' } }];"""}),
    node("Convert to JSON File", "n8n-nodes-base.convertToFile", 1.1, [480, 300], {
        "operation": "toJson", "mode": "each",
        "options": {"fileName": "={{ $json.run_id }}-v{{ $json.version }}.json"},
    }),
    node("Save Approved Pack", "n8n-nodes-base.readWriteFile", 1, [720, 300], {
        "operation": "write",
        "fileName": f"={STORE_DIR}/{{{{ $('{PREPARE}').item.json.run_id }}}}-v{{{{ $('{PREPARE}').item.json.version }}}}.json",
        "dataPropertyName": "data",
        "options": {},
    }),
    node("Email Teacher", "n8n-nodes-base.emailSend", 2.1, [960, 300], {
        "fromEmail": f"={{{{ $('{WEBHOOK_APPROVED}').item.json.body.from_email }}}}",
        "toEmail": f"={{{{ $('{WEBHOOK_APPROVED}').item.json.body.teacher_email }}}}",
        "subject": f"={{{{ $('{WEBHOOK_APPROVED}').item.json.body.subject }}}}",
        "emailFormat": "html",
        "html": f"={{{{ $('{WEBHOOK_APPROVED}').item.json.body.email_html }}}}",
        "options": {},
    }, credentials={"smtp": {"id": "REPLACE_WITH_YOUR_SMTP_CREDENTIAL", "name": "SMTP account"}}),
    node("Respond: Stored", "n8n-nodes-base.respondToWebhook", 1.1, [1200, 300], {
        "respondWith": "json",
        "responseBody": f"={{{{ JSON.stringify({{ stored: true, file: '{STORE_DIR}/' + $('{PREPARE}').item.json.run_id + '-v' + "
                        f"$('{PREPARE}').item.json.version + '.json', stored_at: $('{PREPARE}').item.json.stored_at, "
                        f"email_sent_to: $('{WEBHOOK_APPROVED}').item.json.body.teacher_email }}) }}}}",
        "options": {},
    }),
]


def link(a, b):
    return {a: {"main": [[{"node": b, "type": "main", "index": 0}]]}}


connections = {}
for a, b in [("Start Generation (Webhook)", "Call Agent Backend"), ("Call Agent Backend", "Respond: Run Started"),
             (WEBHOOK_APPROVED, PREPARE), (PREPARE, "Convert to JSON File"), ("Convert to JSON File", "Save Approved Pack"),
             ("Save Approved Pack", "Email Teacher"), ("Email Teacher", "Respond: Stored")]:
    connections.update(link(a, b))

workflow = {
    "name": "Study Pack Generator - initiate + store approved (Priyanshi Raj)",
    "nodes": nodes,
    "connections": connections,
    "settings": {"executionOrder": "v1"},
    "pinData": {},
    "active": False,
    "meta": {"templateCredsSetupCompleted": False},
    "tags": [],
}

if __name__ == "__main__":
    OUT.write_text(json.dumps(workflow, indent=2), encoding="utf-8")
    print("wrote", OUT)
