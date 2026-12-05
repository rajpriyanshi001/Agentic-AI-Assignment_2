"""Accuracy Reviewer agent - fact-checks notes and questions against the
course material (RAG) and flags anything that is not supported.

Two independent signals are combined:
  1. grounding score  - share of the claim's key words found in the evidence (always on)
  2. LLM judge        - reads question + evidence and gives a verdict (when an LLM is configured)

Author: Priyanshi Raj
"""
from __future__ import annotations

import json

from .. import llm
from ..config import settings
from ..rag import Chunk, format_context, index, support_score
from .base import Agent

SYSTEM = """You are the ACCURACY REVIEWER agent. You are strict and independent.
Decide whether a quiz question and its marked answer are SUPPORTED by the evidence from the course material.
- "supported": the evidence directly states the correct answer and only one option is correct.
- "partially_supported": related but the evidence does not fully confirm the answer, or two options could be right.
- "unsupported": the evidence does not contain the answer (e.g. outside knowledge), or the marked answer is wrong.
Judge ONLY with the evidence, not your own knowledge."""

SCHEMA = """Return JSON: {"verdict": "supported"|"partially_supported"|"unsupported",
 "reason": str, "evidence_ids": [chunk_id], "suggested_fix": str}"""


class AccuracyReviewer(Agent):
    name = "Accuracy Reviewer"
    role = "Checks every note and question against retrieved evidence; flags and explains unsupported items."

    # ---------- evidence ----------
    def evidence_for(self, q: dict, k: int = 4) -> list[Chunk]:
        cited = [c for c in (index.get(cid) for cid in q.get("citations", [])) if c]
        answer = q["options"][q["answer_index"]] if q.get("options") else ""
        retrieved = [c for c, _ in index.retrieve(f"{q.get('question', '')} {answer}", k=k)]
        out = []
        for c in cited + retrieved:
            if c not in out:
                out.append(c)
        return out[: k + len(cited)]

    @staticmethod
    def _claim(q: dict) -> str:
        answer = q["options"][q["answer_index"]] if q.get("options") else ""
        return f"{q.get('question', '').replace('Fill in the blank:', '').replace('_____', '')} {answer}"

    def grounding(self, q: dict, evidence: list[Chunk]) -> tuple[float, str | None]:
        """Best grounding score over the cited chunks (joined) and each single evidence chunk."""
        claim = self._claim(q)
        cited = [c for c in evidence if c.id in q.get("citations", [])]
        best, best_id = 0.0, None
        if cited:
            best = support_score(claim, " ".join(c.text for c in cited))
            best_id = cited[0].id
        for c in evidence:
            s = support_score(claim, c.text)
            if s > best:
                best, best_id = s, c.id
        return best, best_id

    # ---------- question review ----------
    def review_question(self, q: dict, round_no: int, defense: str = "") -> dict:
        evidence = self.evidence_for(q)
        missing = [cid for cid in q.get("citations", []) if not index.get(cid)]
        score, best_id = self.grounding(q, evidence)
        cited_score = support_score(self._claim(q), " ".join(c.text for c in evidence if c.id in q.get("citations", []))) if q.get("citations") else 0.0

        verdict, reason, fix, how = None, "", "", "grounding score"
        try:
            out = llm.chat_json(
                SYSTEM,
                f"QUESTION:\n{json.dumps({k: q[k] for k in ('question', 'options', 'answer_index', 'citations')}, ensure_ascii=False)}\n"
                + (f"\nAUTHOR'S DEFENSE: {defense}\n" if defense else "")
                + f"\nEVIDENCE:\n{format_context(evidence)}\n\n{SCHEMA}",
                temperature=0.0,
            )
            verdict = out.get("verdict")
            reason, fix, how = out.get("reason", ""), out.get("suggested_fix", ""), "LLM judge + grounding score"
        except llm.LLMUnavailable:
            pass

        thr = settings.SUPPORT_THRESHOLD
        if verdict not in {"supported", "partially_supported", "unsupported"}:
            if not q.get("citations") or missing:
                verdict = "unsupported"
                reason = "No valid citation to the course material." if not missing else f"Cited chunks do not exist: {missing}"
            elif cited_score >= thr:
                verdict, reason = "supported", f"Answer found in cited chunk(s) (grounding {cited_score:.2f} >= {thr})."
            elif score >= thr:
                verdict, reason = "partially_supported", f"Answer is in {best_id}, but the question cites the wrong chunk."
            else:
                verdict = "unsupported"
                reason = f"Key facts of the answer are not in the material (best grounding {score:.2f} < {thr})."
            if defense and verdict != "supported":
                reason = "Defense rejected: it relies on outside knowledge, not on the course material. " + reason
            fix = "Rewrite the question so the answer is stated in the course material." if verdict != "supported" else ""
        # safety net: the LLM may not override a clearly missing citation
        if verdict == "supported" and (missing or not q.get("citations")):
            verdict, reason = "partially_supported", reason + " (but citations are missing/invalid)"

        result = {
            "question_id": q["id"], "round": round_no, "verdict": verdict, "reason": reason,
            "suggested_fix": fix, "grounding_score": score, "cited_grounding": cited_score,
            "best_evidence": best_id, "evidence_ids": [c.id for c in evidence], "method": how,
        }
        self.say("Quiz Creator" if verdict != "supported" else "Coordinator", "review",
                 f"{q['id']} round {round_no}: {verdict.upper()} - {reason}", {"grounding": score})
        return result

    # ---------- notes review ----------
    def review_notes(self, notes: dict) -> tuple[dict, list[dict]]:
        """Fix wrong citations, drop points that the material does not support."""
        changes = []
        thr = settings.SUPPORT_THRESHOLD
        for sec in notes["sections"]:
            kept = []
            for p in sec["points"]:
                cited = [c for c in (index.get(cid) for cid in p.get("citations", [])) if c]
                s = support_score(p["text"], " ".join(c.text for c in cited)) if cited else 0.0
                if s >= thr:
                    kept.append(p)
                    continue
                hits = index.retrieve(p["text"], k=3)
                best = max(hits, key=lambda h: support_score(p["text"], h[0].text), default=None)
                if best and support_score(p["text"], best[0].text) >= thr:
                    changes.append({"point": p["text"], "action": "citation_corrected",
                                    "from": p.get("citations", []), "to": [best[0].id]})
                    p["citations"] = [best[0].id]
                    kept.append(p)
                else:
                    changes.append({"point": p["text"], "action": "removed_unsupported", "from": p.get("citations", [])})
            sec["points"] = kept
        notes["sections"] = [s for s in notes["sections"] if s["points"]]
        valid_concepts = []
        for k in notes["key_concepts"]:
            if any(index.get(c) for c in k.get("citations", [])):
                valid_concepts.append(k)
            else:
                changes.append({"point": k["term"], "action": "concept_removed_no_citation"})
        notes["key_concepts"] = valid_concepts
        self.say("Content Analyst", "notes_review",
                 f"Checked every note against its citation: {len(changes)} change(s) "
                 f"({sum(c['action'] == 'citation_corrected' for c in changes)} citation fixes, "
                 f"{sum(c['action'] != 'citation_corrected' for c in changes)} removals).", {"changes": changes})
        return notes, changes
