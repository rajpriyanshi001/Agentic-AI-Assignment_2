"""Coordinator - runs the agent team, resolves conflicts and enforces the
teacher-approval gate.

Pipeline
  1. Content Analyst      -> cited study notes (RAG)
  2. Accuracy Reviewer    -> checks notes (fixes citations / removes unsupported points)
  3. Quiz Creator         -> draft MCQs
  4. Review loop          -> Reviewer flags unsupported questions, Creator revises or defends
                             (conflict resolution: evidence-first rule)
  5. A2A consultation     -> remote Pedagogy Specialist rates difficulty / Bloom level
                             (conflict resolution: domain-authority rule)
  6. HUMAN GATE           -> status 'awaiting_approval'; nothing is final until a teacher approves
  7. Approve -> n8n stores the pack + emails the teacher.  Reject -> revise (or discard).

Author: Priyanshi Raj
"""
from __future__ import annotations

import html
import json
import logging
import threading
import traceback

import httpx

from .. import a2a_client, llm, store
from ..config import settings
from ..rag import index
from .accuracy_reviewer import AccuracyReviewer
from .base import RunContext
from .content_analyst import ContentAnalyst
from .quiz_creator import QuizCreator

log = logging.getLogger("coordinator")
COORD = "Coordinator"

RULES = {
    "evidence_first": "Evidence-first rule: a question the Accuracy Reviewer cannot ground in the course material "
                      f"is revised (max {settings.MAX_REVISION_ROUNDS} rounds); a defense without a citation is not accepted; "
                      "if still unsupported it is removed.",
    "domain_authority": "Domain-authority rule: for difficulty and Bloom level the Pedagogy Specialist (A2A) wins; "
                        "the Quiz Creator's original label is kept in the record.",
    "human_authority": "Human-authority rule: the teacher's decision overrides any agent consensus.",
}


# ----------------------------------------------------------------- pipeline
def start_async(run_id: str) -> None:
    threading.Thread(target=run_pipeline, args=(run_id,), daemon=True).start()


def run_pipeline(run_id: str) -> None:
    run = store.load(run_id)
    ctx = RunContext(run)
    p = run["params"]
    try:
        analyst, creator, reviewer = ContentAnalyst(ctx), QuizCreator(ctx), AccuracyReviewer(ctx)
        ctx.say(COORD, "Team", "plan",
                f"New job (initiated by {run['initiated_by']}): notes + {p['num_questions']} questions on "
                f"'{p.get('topic') or 'whole material'}'. LLM mode: {llm.mode_label()}.")

        ctx.status("analysing")
        notes, chunks = analyst.analyse(p.get("topic", ""), p.get("docs") or None)

        ctx.status("reviewing_notes")
        notes, note_changes = reviewer.review_notes(notes)
        if note_changes:
            run["conflicts"].append({
                "id": f"C{len(run['conflicts']) + 1}", "type": "note_support", "parties": ["Content Analyst", "Accuracy Reviewer"],
                "summary": f"Reviewer challenged {len(note_changes)} note item(s).",
                "details": note_changes, "rule": RULES["evidence_first"],
                "resolution": "Wrong citations corrected to the chunk that really supports the point; unsupported points removed.",
            })
        run["notes"] = notes
        store.save(run)

        ctx.status("creating_quiz")
        questions = creator.create(notes, chunks, int(p["num_questions"]))
        if p.get("inject_unsupported"):
            questions.append(creator.demo_unsupported(p.get("topic", ""), chunks, f"Q{len(questions) + 1}"))

        ctx.status("reviewing_quiz")
        run["questions"] = review_loop(ctx, creator, reviewer, questions, p.get("topic", ""))
        store.save(run)

        ctx.status("consulting_specialist")
        consult_specialist(ctx, run["questions"])

        _await_teacher(ctx)
    except Exception as exc:  # pragma: no cover - surfaced in the UI
        run["errors"].append({"ts": store.now(), "error": str(exc), "trace": traceback.format_exc()[-2000:]})
        ctx.say(COORD, "Teacher", "error", f"Pipeline failed: {exc}")
        ctx.status("failed")


def review_loop(ctx: RunContext, creator: QuizCreator, reviewer: AccuracyReviewer, questions: list[dict],
                topic: str, teacher_note: str = "") -> list[dict]:
    run = ctx.run
    accepted: list[dict] = []
    stems = {q["question"] for q in questions}
    for q in questions:
        current, defense, rounds = q, "", []
        for round_no in range(1, settings.MAX_REVISION_ROUNDS + 2):
            review = reviewer.review_question(current, round_no, defense=defense)
            run["reviews"].append(review)
            current["review"] = review
            if review["verdict"] == "supported":
                if rounds:
                    _conflict(run, "unsupported_question", current["id"], rounds,
                              f"Resolved in round {round_no}: the revised question is supported by "
                              f"{', '.join(current.get('citations', []))}.", "revised")
                accepted.append(current)
                break
            if round_no > settings.MAX_REVISION_ROUNDS:  # no more rounds -> coordinator decides
                if review["verdict"] == "partially_supported":
                    current["warning"] = "Partially supported after max revisions - please check."
                    accepted.append(current)
                    outcome, text = "kept_with_warning", "Kept but flagged for the teacher (partially supported)."
                else:
                    run["removed_questions"].append({**current, "removed_reason": review["reason"]})
                    outcome, text = "removed", "Removed: still unsupported after the maximum number of revision rounds."
                _conflict(run, "unsupported_question", current["id"], rounds, text, outcome)
                ctx.say(COORD, "Team", "decision", f"{current['id']}: {text}")
                break
            # objection -> Quiz Creator must answer (revise or defend)
            evidence = reviewer.evidence_for(current) + [c for c, _ in index.retrieve(topic or current["question"], k=3)]
            evidence = list({c.id: c for c in evidence}.values())
            objection = f"{review['reason']} {review.get('suggested_fix', '')}".strip()
            if teacher_note:
                objection = f"Teacher feedback: {teacher_note}. {objection}"
            answer = creator.respond_to_objection(current, objection, evidence, round_no, used_stems=stems)
            rounds.append({
                "round": round_no,
                "Accuracy Reviewer": f"{review['verdict']}: {review['reason']}",
                "Quiz Creator": f"{answer['action']}: {answer['argument']}",
                "question_before": current["question"],
                "question_after": answer["question"]["question"],
            })
            defense = answer["argument"] if answer["action"] == "defend" else ""
            current = answer["question"]
            stems.add(current["question"])
    ctx.say(COORD, "Team", "decision",
            f"Review finished: {len(accepted)} question(s) accepted, {len(run['removed_questions'])} removed in total.")
    for i, q in enumerate(accepted, 1):  # renumber
        q["id"] = f"Q{i}"
    return accepted


def _conflict(run: dict, ctype: str, qid: str, rounds: list, resolution: str, outcome: str) -> None:
    run["conflicts"].append({
        "id": f"C{len(run['conflicts']) + 1}", "type": ctype, "question_id": qid,
        "parties": ["Quiz Creator", "Accuracy Reviewer"], "rounds": rounds,
        "rule": RULES["evidence_first"], "resolution": resolution, "outcome": outcome,
    })


def consult_specialist(ctx: RunContext, questions: list[dict]) -> None:
    run = ctx.run
    payload = {"questions": [{k: q[k] for k in ("id", "question", "options", "answer_index")} for q in questions]}
    ctx.say(COORD, "Pedagogy Specialist (A2A)", "a2a_request",
            f"message/send -> skill 'calibrate_quiz' with {len(questions)} questions", {"url": settings.A2A_SPECIALIST_URL})
    try:
        res = a2a_client.send_message("calibrate_quiz", "Please rate these quiz questions (Bloom level + difficulty).",
                                      payload, context_id=run["id"])
    except Exception as exc:
        run["a2a"].append({"ts": store.now(), "ok": False, "error": str(exc)})
        ctx.say(COORD, "Teacher", "warning", f"Pedagogy Specialist unreachable ({exc}); kept the Quiz Creator's difficulty labels.")
        for q in questions:
            q["difficulty"] = q.get("proposed_difficulty", "medium")
        store.save(run)
        return
    data = res["result_data"] or {}
    run["a2a"].append({"ts": store.now(), "ok": True, "agent": res["card"]["name"], "endpoint": res["endpoint"],
                       "summary": res["summary"], "request": res["request"], "response": res["response"]})
    ctx.say("Pedagogy Specialist (A2A)", COORD, "a2a_response", res["summary"])
    ratings = {r["id"]: r for r in data.get("ratings", [])}
    disagreements = []
    for q in questions:
        r = ratings.get(q["id"])
        if not r:
            q["difficulty"] = q.get("proposed_difficulty", "medium")
            continue
        q["bloom_level"], q["difficulty"], q["specialist"] = r["bloom_level"], r["difficulty"], r
        if r["difficulty"] != q.get("proposed_difficulty"):
            disagreements.append({"question_id": q["id"], "Quiz Creator": q.get("proposed_difficulty"),
                                  "Pedagogy Specialist": r["difficulty"], "specialist_rationale": r["rationale"]})
    if disagreements:
        run["conflicts"].append({
            "id": f"C{len(run['conflicts']) + 1}", "type": "difficulty_disagreement",
            "parties": ["Quiz Creator", "Pedagogy Specialist (A2A)"], "details": disagreements,
            "rule": RULES["domain_authority"],
            "resolution": f"Adopted the specialist's difficulty for {len(disagreements)} question(s).", "outcome": "specialist_wins",
        })
        ctx.say(COORD, "Quiz Creator", "decision",
                f"Difficulty disagreement on {len(disagreements)} question(s) - specialist's rating adopted (domain-authority rule).")
    run["specialist_recommendations"] = data.get("recommendations", [])
    store.save(run)


def _await_teacher(ctx: RunContext) -> None:
    ctx.say(COORD, "Teacher", "approval_request",
            f"Version {ctx.run['version']} is ready: {len(ctx.run['questions'])} questions, "
            f"{len(ctx.run['conflicts'])} conflict(s) resolved. Waiting for teacher approval - nothing is final yet.")
    ctx.status("awaiting_approval")


# ----------------------------------------------------------------- teacher decisions
def reject(run_id: str, teacher: str, comments: str, mode: str = "revise", question_ids: list[str] | None = None) -> dict:
    run = store.load(run_id)
    if run["status"] != "awaiting_approval":
        raise ValueError(f"Run is '{run['status']}', not awaiting approval")
    ctx = RunContext(run)
    decision = {"ts": store.now(), "version": run["version"], "decision": "rejected", "teacher": teacher,
                "comments": comments, "mode": mode, "question_ids": question_ids or []}
    run["teacher_decisions"].append(decision)
    ctx.say("Teacher", COORD, "rejection", f"Rejected v{run['version']}: {comments or '(no comment)'}")
    run["conflicts"].append({
        "id": f"C{len(run['conflicts']) + 1}", "type": "teacher_override", "parties": ["Teacher", "Agent team"],
        "summary": f"Teacher rejected version {run['version']} that the agents had accepted.",
        "details": [decision], "rule": RULES["human_authority"],
        "resolution": "Revision requested" if mode == "revise" else "Run discarded", "outcome": mode,
    })
    if mode != "revise":
        ctx.status("rejected")
        return run
    ctx.status("revising")
    threading.Thread(target=_revise, args=(run_id, comments, question_ids or []), daemon=True).start()
    return run


def _revise(run_id: str, comments: str, question_ids: list[str]) -> None:
    run = store.load(run_id)
    ctx = RunContext(run)
    try:
        run["history"].append({"version": run["version"], "questions": run["questions"], "notes": run["notes"]})
        run["version"] += 1
        creator, reviewer = QuizCreator(ctx), AccuracyReviewer(ctx)
        topic = run["params"].get("topic", "")
        if question_ids:
            targets = [q for q in run["questions"] if q["id"] in question_ids]
            keep = [q for q in run["questions"] if q["id"] not in question_ids]
            stems = {q["question"] for q in run["questions"]}
            revised = []
            for q in targets:
                evidence = reviewer.evidence_for(q) + [c for c, _ in index.retrieve(topic or q["question"], k=4)]
                evidence = list({c.id: c for c in evidence}.values())
                ans = creator.respond_to_objection(q, f"Teacher feedback: {comments}", evidence, 1, used_stems=stems, must_revise=True)
                stems.add(ans["question"]["question"])
                revised.append(ans["question"])
            checked = review_loop(ctx, creator, reviewer, revised, topic, teacher_note=comments)
            questions = keep + checked
        else:
            chunks = [c for c, _ in index.retrieve(topic, k=10)] if topic else index.overview_chunks(per_doc=6)
            new = creator.create(run["notes"], chunks, int(run["params"]["num_questions"]), teacher_feedback=comments)
            questions = review_loop(ctx, creator, reviewer, new, topic, teacher_note=comments)
        for i, q in enumerate(questions, 1):
            q["id"] = f"Q{i}"
        run["questions"] = questions
        store.save(run)
        ctx.status("consulting_specialist")
        consult_specialist(ctx, run["questions"])
        _await_teacher(ctx)
    except Exception as exc:  # pragma: no cover
        run["errors"].append({"ts": store.now(), "error": str(exc), "trace": traceback.format_exc()[-2000:]})
        ctx.status("failed")


def approve(run_id: str, teacher: str, comments: str) -> dict:
    run = store.load(run_id)
    if run["status"] != "awaiting_approval":
        raise ValueError(f"Run is '{run['status']}', not awaiting approval")
    ctx = RunContext(run)
    run["teacher_decisions"].append({"ts": store.now(), "version": run["version"], "decision": "approved",
                                     "teacher": teacher, "comments": comments})
    ctx.say("Teacher", COORD, "approval", f"Approved v{run['version']}. {comments}")
    run["final"] = build_final_pack(run, teacher, comments)
    (settings.APPROVED_DIR / f"{run_id}.json").write_text(json.dumps(run["final"], indent=2, ensure_ascii=False), encoding="utf-8")
    ctx.status("approved")
    deliver_to_n8n(run_id)
    return store.load(run_id)


def build_final_pack(run: dict, teacher: str, comments: str) -> dict:
    cited = sorted({c for q in run["questions"] for c in q.get("citations", [])}
                   | {c for s in run["notes"]["sections"] for p in s["points"] for c in p.get("citations", [])})
    sources = []
    for cid in cited:
        ch = index.get(cid)
        if ch:
            sources.append({"id": cid, "document": ch.doc, "page": ch.page, "excerpt": ch.text[:240] + "..."})
    return {
        "run_id": run["id"], "version": run["version"], "status": "approved",
        "approved_by": teacher, "approved_at": store.now(), "teacher_comments": comments,
        "topic": run["params"].get("topic", ""), "generated_by": "Study Material & Quiz Generator (Priyanshi Raj)",
        "llm_mode": run["llm_mode"],
        "notes": run["notes"],
        "quiz": [{k: q.get(k) for k in ("id", "question", "options", "answer_index", "explanation", "citations",
                                        "difficulty", "bloom_level", "warning")} for q in run["questions"]],
        "sources": sources,
        "conflicts_resolved": [{k: c.get(k) for k in ("id", "type", "resolution", "outcome")} for c in run["conflicts"]],
        "removed_questions": [{"question": q["question"], "reason": q.get("removed_reason")} for q in run["removed_questions"]],
    }


def email_html(pack: dict) -> str:
    e = html.escape
    rows = []
    for q in pack["quiz"]:
        opts = "".join(f"<li{' style=\"font-weight:bold\"' if i == q['answer_index'] else ''}>{e(o)}</li>"
                       for i, o in enumerate(q["options"]))
        rows.append(f"<h4>{e(q['id'])}. {e(q['question'])}</h4><ol type='A'>{opts}</ol>"
                    f"<p><i>{e(q.get('difficulty') or '')} | {e(q.get('bloom_level') or '')} | sources: "
                    f"{e(', '.join(q.get('citations') or []))}</i></p>")
    notes = "".join(
        f"<h4>{e(s['heading'])}</h4><ul>" + "".join(f"<li>{e(p['text'])} <small>[{e(', '.join(p['citations']))}]</small></li>"
                                                   for p in s["points"]) + "</ul>"
        for s in pack["notes"]["sections"]
    )
    return (f"<h2>Approved study pack: {e(pack['notes'].get('title', ''))}</h2>"
            f"<p>Approved by <b>{e(pack['approved_by'])}</b> at {e(pack['approved_at'])} (run {e(pack['run_id'])}, v{pack['version']}).</p>"
            f"<p>{e(pack['notes'].get('summary', ''))}</p><h3>Study notes</h3>{notes}<h3>Quiz</h3>{''.join(rows)}"
            f"<p>Conflicts resolved by the agent team: {len(pack['conflicts_resolved'])}. "
            f"Questions removed as unsupported: {len(pack['removed_questions'])}.</p>"
            f"<p style='color:#888'>Generated by the multi-agent Study Material &amp; Quiz Generator - Priyanshi Raj</p>")


def deliver_to_n8n(run_id: str) -> dict:
    run = store.load(run_id)
    ctx = RunContext(run)
    pack = run["final"]
    body = {
        "secret": settings.N8N_SHARED_SECRET,
        "run_id": run_id,
        "teacher_email": settings.TEACHER_EMAIL,
        "from_email": settings.EMAIL_FROM,
        "subject": f"[Approved] Study pack: {pack['notes'].get('title', run_id)} (v{pack['version']})",
        "email_html": email_html(pack),
        "pack": pack,
    }
    try:
        with httpx.Client(timeout=60) as c:
            r = c.post(settings.N8N_APPROVED_WEBHOOK_URL, json=body)
            r.raise_for_status()
            try:
                resp = r.json()
            except ValueError:
                resp = {"raw": r.text[:500]}
        run["n8n"]["approved_delivery"] = {"ts": store.now(), "ok": True, "response": resp}
        ctx.say("n8n", COORD, "stored", f"n8n stored the approved pack and emailed {settings.TEACHER_EMAIL}: {json.dumps(resp)[:200]}")
        ctx.status("finalized")
    except Exception as exc:
        run["n8n"]["approved_delivery"] = {"ts": store.now(), "ok": False, "error": str(exc)}
        ctx.say(COORD, "Teacher", "warning", f"Approved and saved locally, but n8n delivery failed: {exc}. Use 'Retry n8n'.")
        store.save(run)
    return run["n8n"]["approved_delivery"]
