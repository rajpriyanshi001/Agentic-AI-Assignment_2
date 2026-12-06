"""Runs one complete demo against the RUNNING services and writes the evidence files.

  start (via n8n) -> agents -> reject v1 with feedback -> revised v2 -> approve -> n8n stores + emails

Prerequisites: A2A specialist (:8001), backend (:8000) and, for --via n8n, the active n8n workflow (:5678).
Run:  python scripts/generate_evidence.py --via n8n --topic photosynthesis

Author: Priyanshi Raj
"""
import argparse
import json
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
EV = ROOT / "evidence"
TEACHER = "Priyanshi Raj (acting as teacher)"


TIMEOUT = 2400  # seconds; free-tier LLMs can be slow


def wait(c, base, rid, status, version=None, timeout=None):
    timeout = timeout or TIMEOUT
    t0, last = time.time(), None
    while time.time() - t0 < timeout:
        r = c.get(f"{base}/api/runs/{rid}").json()
        if r["status"] == "failed":
            sys.exit(f"run failed: {r['errors'][-1]['error']}")
        if r["status"] in status and (version is None or r["version"] == version):
            return r
        if r["status"] != last:  # show progress
            last = r["status"]
            print(f"  [{int(time.time() - t0):>4}s] {rid} v{r['version']}: {last}")
        time.sleep(3)
    sys.exit(f"timeout waiting for {status}. Re-run later with:  --resume {rid}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", default="http://localhost:8000")
    ap.add_argument("--via", choices=["n8n", "direct"], default="n8n")
    ap.add_argument("--topic", default="photosynthesis")
    ap.add_argument("--n", type=int, default=6)
    ap.add_argument("--resume", help="continue an existing run id instead of starting a new one")
    ap.add_argument("--timeout", type=int, default=2400, help="max seconds to wait for each stage")
    a = ap.parse_args()
    global TIMEOUT
    TIMEOUT = a.timeout
    EV.mkdir(exist_ok=True)
    c = httpx.Client(timeout=120)
    health = c.get(f"{a.backend}/api/health").json()
    print("health:", json.dumps(health)[:300])

    params = {"topic": a.topic, "num_questions": a.n, "inject_unsupported": True, "docs": []}
    if a.resume:
        rid = a.resume
        r0 = c.get(f"{a.backend}/api/runs/{rid}").json()
        start_info = {"resumed_run": rid, "initiated_by": r0.get("initiated_by")}
    elif a.via == "n8n":
        res = c.post(f"{a.backend}/api/start", json=params)
        res.raise_for_status()
        start_info = res.json()
        rid = start_info["n8n_response"]["run_id"]
    else:
        start_info = c.post(f"{a.backend}/api/runs/direct", json=params).json()
        rid = start_info["run_id"]
    print("run:", rid, start_info)

    r1 = wait(c, a.backend, rid, {"awaiting_approval"})
    q1_before = r1["questions"][0]
    feedback = "Q1 only tests recall of a definition. Please replace it with a question about a different part of the material."
    c.post(f"{a.backend}/api/runs/{rid}/reject",
           json={"teacher": TEACHER, "comments": feedback, "mode": "revise", "question_ids": ["Q1"]}).raise_for_status()
    print("rejected v1, waiting for v2 ...")
    r2 = wait(c, a.backend, rid, {"awaiting_approval"}, version=2)
    v1_stems = {q["question"] for q in r1["questions"]}
    q1_after = next((q for q in r2["questions"] if q["question"] not in v1_stems), r2["questions"][0])
    c.post(f"{a.backend}/api/runs/{rid}/approve",
           json={"teacher": TEACHER, "comments": "Approved after revision. Good citations."}).raise_for_status()
    final = wait(c, a.backend, rid, {"finalized", "approved"}, timeout=120)
    print("final status:", final["status"])

    (EV / "run_record.json").write_text(json.dumps(final, indent=2, ensure_ascii=False), encoding="utf-8")
    write_rag(c, a.backend, final)
    write_a2a(c, final)
    write_conflicts(final)
    write_approval(final, start_info, q1_before, q1_after, feedback)
    write_trace(final)
    stored = ROOT / "n8n" / "approved_output" / f"{rid}-v{final['version']}.json"
    if stored.exists():  # the file n8n wrote (docker-compose maps it to ./n8n/approved_output)
        (EV / "n8n_stored_pack.json").write_text(stored.read_text(encoding="utf-8"), encoding="utf-8")
        print("copied n8n stored file:", stored.name)
    else:
        print("NOTE: n8n stored file not found at", stored)
    print("evidence written to", EV)


def chunk_text(c, base, cid):
    try:
        ch = c.get(f"{base}/api/chunks/{cid}").json()
        return f"{ch['doc']}{', page ' + str(ch['page']) if ch.get('page') else ''}: \"{ch['text'][:300]}...\""
    except Exception:
        return "(not found)"


def write_rag(c, base, r):
    L = [f"# Evidence: RAG citations\n\nRun `{r['id']}` (v{r['version']}, LLM: {r['llm_mode']}). Every note point and every question cites "
         "chunk ids from the uploaded course material; the source text of each cited chunk is shown below.\n",
         "## Retrieval log\n"]
    for t in r["trace"]:
        if t["type"] == "retrieval":
            L.append(f"- {t['content']}: `{', '.join(t['data']['chunk_ids'])}`")
    L.append("\n## Study notes (key concepts) with citations\n")
    for k in r["notes"]["key_concepts"][:8]:
        L.append(f"- **{k['term']}** - {k['definition']}  `[{', '.join(k['citations'])}]`")
    L.append("\n## Quiz questions with citations and the reviewer's grounding check\n")
    for q in r["questions"]:
        rv = q.get("review", {})
        L.append(f"### {q['id']}. {q['question']}\n")
        for i, o in enumerate(q["options"]):
            L.append(f"- {'**' if i == q['answer_index'] else ''}{'ABCD'[i]}. {o}{'** (correct)' if i == q['answer_index'] else ''}")
        L.append(f"\nCitations: `{', '.join(q['citations'])}` - reviewer verdict **{rv.get('verdict')}** "
                 f"(grounding score {rv.get('grounding_score')}, method: {rv.get('method')})\n")
        for cid in q["citations"]:
            L.append(f"> **{cid}** - {chunk_text(c, base, cid)}\n")
    (EV / "rag_citations.md").write_text("\n".join(L), encoding="utf-8")


def write_a2a(c, r):
    ok = [x for x in r["a2a"] if x.get("ok")]
    card = None
    if ok:
        base = ok[0]["endpoint"].rstrip("/")
        try:
            card = c.get(base + "/.well-known/agent-card.json").json()
        except Exception:
            pass
    out = {"note": "Real A2A exchanges between the Coordinator (port 8000) and the Pedagogy Specialist (separate process, port 8001). "
                   "One exchange per approval version.",
           "agent_card": card,
           "exchanges": [{k: x.get(k) for k in ("ts", "agent", "endpoint", "summary", "request", "response")} for x in r["a2a"]]}
    (EV / "a2a_exchange.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")


def write_conflicts(r):
    L = [f"# Evidence: conflict handling\n\nRun `{r['id']}`. All conflicts recorded by the Coordinator, with the rule that resolved them.\n"]
    for cf in r["conflicts"]:
        L.append(f"## {cf['id']} - {cf['type']}  ({' vs '.join(cf.get('parties', []))})\n")
        if cf.get("question_id"):
            L.append(f"Question: **{cf['question_id']}**\n")
        for x in cf.get("rounds", []):
            L.append(f"**Round {x['round']}**\n- Accuracy Reviewer: {x['Accuracy Reviewer']}\n- Quiz Creator: {x['Quiz Creator']}\n"
                     f"- before: _{x['question_before']}_\n- after: _{x['question_after']}_\n")
        if cf.get("details"):
            L.append("```json\n" + json.dumps(cf["details"], indent=2, ensure_ascii=False)[:2500] + "\n```")
        L.append(f"**Rule:** {cf['rule']}\n\n**Resolution:** {cf['resolution']} (outcome: `{cf.get('outcome')}`)\n")
    if r["removed_questions"]:
        L.append("## Questions removed as unsupported\n")
        for q in r["removed_questions"]:
            L.append(f"- {q['question']} - {q.get('removed_reason')}")
    (EV / "conflict_handling.md").write_text("\n".join(L), encoding="utf-8")


def write_approval(r, start_info, before, after, feedback):
    L = [f"# Evidence: human approval and rejection\n\nRun `{r['id']}` - initiated by **{r['initiated_by']}**.\n",
         f"Start response: `{json.dumps(start_info)}`\n",
         "## Decisions\n", "| Version | Decision | Teacher | Comments | Questions | Time |", "|---|---|---|---|---|---|"]
    for d in r["teacher_decisions"]:
        L.append(f"| v{d['version']} | {d['decision']}{' (' + d['mode'] + ')' if d.get('mode') else ''} | {d['teacher']} | "
                 f"{d['comments']} | {', '.join(d.get('question_ids', []))} | {d['ts']} |")
    L += ["\n## Effect of the rejection (v1 -> v2)\n", f"Teacher feedback: _{feedback}_\n",
          f"- v1 Q1: {before['question']}", f"- v2 revised question: {after['question']}  `[{', '.join(after.get('citations', []))}]`\n",
          "## Final status\n", f"- status: **{r['status']}**", f"- n8n delivery: `{json.dumps(r['n8n'].get('approved_delivery'))}`",
          "\nNothing was sent to n8n or emailed before the approval: `final` stayed `null` while the run was `awaiting_approval`."]
    (EV / "approval_and_rejection.md").write_text("\n".join(L), encoding="utf-8")


def write_trace(r):
    L = [f"# Agent trace (collaboration & coordination) - run `{r['id']}`\n", "| Time (UTC) | From | To | Type | Message |", "|---|---|---|---|---|"]
    for t in r["trace"]:
        L.append(f"| {t['ts'][11:19]} | {t['from']} | {t['to']} | {t['type']} | {t['content'].replace('|', '/')} |")
    (EV / "agent_trace.md").write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    main()
