"""Quiz Creator agent - writes multiple-choice questions from the notes and
revises (or defends) them when the Accuracy Reviewer or the teacher objects.

Author: Priyanshi Raj
"""
from __future__ import annotations

import json
import random
import re

from .. import llm
from ..rag import Chunk, format_context
from .base import Agent, definitions, sentences

SYSTEM = """You are the QUIZ CREATOR agent in a multi-agent study assistant.
Write multiple-choice questions (4 options, exactly one correct) that test the study notes.
Each question MUST be answerable from the cited course chunks. Cite chunk ids exactly.
Mix difficulties (easy / medium / hard). Keep wording simple and unambiguous."""

SCHEMA = """Return JSON:
{"questions": [{"question": str, "options": [str, str, str, str], "answer_index": int (0-3),
  "explanation": str, "citations": [chunk_id], "proposed_difficulty": "easy"|"medium"|"hard"}]}"""

REVISE_SYSTEM = """You are the QUIZ CREATOR agent. A reviewer (or the teacher) objected to one of your questions.
Either REVISE it so it is fully supported by the evidence, or DEFEND it - but only if you can cite a
chunk that directly states the answer. Use only the evidence given."""

REVISE_SCHEMA = """Return JSON:
{"action": "revise" | "defend",
 "argument": str,   // why you revised / why it is correct
 "question": {"question": str, "options": [4 x str], "answer_index": int, "explanation": str,
              "citations": [chunk_id], "proposed_difficulty": "easy"|"medium"|"hard"}}"""

DEMO_SYSTEM = """You help test a fact-checking agent. Write ONE plausible multiple-choice question about the
topic whose answer is NOT contained in the given course material (e.g. a historical date, a person or a
statistic that the material never mentions). It must look normal."""


def _strip_q(q: dict) -> dict:
    return {k: q.get(k) for k in ("id", "question", "options", "answer_index", "explanation", "citations", "proposed_difficulty")}


class QuizCreator(Agent):
    name = "Quiz Creator"
    role = "Writes MCQs from the notes; revises or defends them when challenged."

    def create(self, notes: dict, chunks: list[Chunk], n: int, teacher_feedback: str = "") -> list[dict]:
        notes_txt = json.dumps({"key_concepts": notes["key_concepts"], "sections": notes["sections"]}, ensure_ascii=False)
        extra = f"\nTeacher feedback to respect: {teacher_feedback}" if teacher_feedback else ""
        try:
            out = llm.chat_json(
                SYSTEM,
                f"Write {n} questions.{extra}\n\nSTUDY NOTES:\n{notes_txt}\n\nCOURSE MATERIAL:\n{format_context(chunks)}\n\n{SCHEMA}",
                temperature=0.4,
            )
            qs = [self._norm(q) for q in out.get("questions", [])][:n]
            how = "LLM"
        except llm.LLMUnavailable as e:
            qs = self._offline_questions(notes, chunks, n)
            how = f"rule-based ({e})"
        for i, q in enumerate(qs, 1):
            q["id"] = f"Q{i}"
            q["origin"] = "material"
        self.say("Accuracy Reviewer", "quiz_draft", f"Here are {len(qs)} draft questions ({how}). Please check them against the material.",
                 {"question_ids": [q["id"] for q in qs]})
        return qs

    def demo_unsupported(self, topic: str, chunks: list[Chunk], qid: str) -> dict:
        """Deliberately off-material question (switched on by the 'inject' checkbox) to prove the reviewer works."""
        try:
            out = llm.chat_json(DEMO_SYSTEM, f"Topic: {topic}\nMaterial:\n{format_context(chunks[:4])}\n\nReturn JSON: {{\"question\": str, \"options\": [4 x str], \"answer_index\": int, \"explanation\": str}}", 0.7)
            q = self._norm(out)
        except llm.LLMUnavailable:
            term = topic or "this topic"
            q = {
                "question": f"In which year was the idea of {term} first published in a scientific journal?",
                "options": ["1779", "1845", "1902", "1961"],
                "answer_index": 0,
                "explanation": "Widely quoted historical date.",
            }
        q.update({"id": qid, "citations": [], "proposed_difficulty": "easy", "origin": "creator_general_knowledge"})
        self.say("Accuracy Reviewer", "quiz_draft", f"{qid} added from my general knowledge (not from the uploaded material).")
        return q

    def respond_to_objection(self, q: dict, objection: str, evidence: list[Chunk], round_no: int,
                             used_stems: set | None = None, must_revise: bool = False) -> dict:
        """Returns {"action": "revise"|"defend", "argument": str, "question": {...}}.

        must_revise=True is used for teacher feedback: the teacher has final authority.
        """
        try:
            out = llm.chat_json(
                REVISE_SYSTEM + ("\nThe objection comes from the TEACHER, who has final authority: you MUST revise." if must_revise else ""),
                f"YOUR QUESTION:\n{json.dumps(_strip_q(q), ensure_ascii=False)}\n\nOBJECTION:\n{objection}\n\n"
                + ("OTHER QUESTIONS ALREADY IN THE QUIZ - if you revise, ask about something DIFFERENT from all of these:\n"
                   + "\n".join(f"- {s}" for s in sorted(used_stems or []) if s != q.get("question")) + "\n\n"
                   if used_stems else "")
                + f"EVIDENCE FROM THE COURSE MATERIAL:\n{format_context(evidence)}\n\n{REVISE_SCHEMA}",
                temperature=0.3,
            )
            action = "revise" if must_revise else out.get("action", "revise")
            newq = self._norm(out.get("question") or q)
            argument = out.get("argument", "")
        except llm.LLMUnavailable:
            # Rule-based behaviour: a general-knowledge question is defended once,
            # then replaced by a question built from the strongest evidence chunk.
            if q.get("origin") == "creator_general_knowledge" and round_no == 1 and not must_revise:
                action, newq = "defend", dict(q)
                argument = "This is a well-known fact related to the topic, so students should know it."
            else:
                action = "revise"
                newq = self._question_from_evidence(evidence, avoid=q.get("question", ""), used=set(used_stems or set())) or dict(q)
                argument = f"Rewrote the question so it is answered directly by {', '.join(newq.get('citations', []))}."
        newq["id"] = q["id"]
        newq["origin"] = "material" if action == "revise" else q.get("origin", "material")
        newq["revision"] = q.get("revision", 0) + (1 if action == "revise" else 0)
        self.say("Accuracy Reviewer", "defend" if action == "defend" else "revision",
                 f"{q['id']}: {action.upper()} - {argument}")
        return {"action": action, "argument": argument, "question": newq}

    # ---------------- helpers ----------------
    @staticmethod
    def _norm(q: dict) -> dict:
        opts = [str(o) for o in (q.get("options") or [])][:4]
        while len(opts) < 4:
            opts.append("None of the above")
        try:
            ai = int(q.get("answer_index", 0))
        except (TypeError, ValueError):
            ai = 0
        ai = ai if 0 <= ai < 4 else 0
        diff = str(q.get("proposed_difficulty", "medium")).lower()
        return {
            "question": str(q.get("question", "")).strip(),
            "options": opts,
            "answer_index": ai,
            "explanation": str(q.get("explanation", "")),
            "citations": [str(c).strip("[] ") for c in (q.get("citations") or [])],
            "proposed_difficulty": diff if diff in {"easy", "medium", "hard"} else "medium",
        }

    def _offline_questions(self, notes: dict, chunks: list[Chunk], n: int) -> list[dict]:
        rng = random.Random(42)
        concepts = notes.get("key_concepts", [])
        defs: list[dict] = []
        for k in concepts:  # 1) definition questions
            others = [o["definition"] for o in concepts if o["term"] != k["term"]]
            if len(others) < 3:
                continue
            correct = _short(k["definition"])
            opts = [correct] + [_short(d) for d in rng.sample(others, 3)]
            rng.shuffle(opts)
            defs.append({
                "question": f"Which of the following best describes {k['term']}?",
                "options": opts, "answer_index": opts.index(correct),
                "explanation": f"The material states: {k['term']} is {k['definition']}.",
                "citations": k["citations"], "proposed_difficulty": "easy",
            })
        qs = defs[: max(1, round(n * 0.6))]  # about 60% definitions
        used = {q["question"] for q in qs}
        terms = [k["term"] for k in concepts]
        for c in chunks:  # 2) fill-in-the-blank questions from key sentences
            if len(qs) >= n:
                break
            q = self._question_from_evidence([c], avoid="", terms=terms, rng=rng, used=used)
            if q:
                used.add(q["question"])
                qs.append(q)
        for q in defs:  # 3) back-fill if still short
            if len(qs) >= n:
                break
            if q["question"] not in used:
                qs.append(q)
        return qs[:n]

    def _question_from_evidence(self, evidence: list[Chunk], avoid: str, terms: list[str] | None = None,
                                rng: random.Random | None = None, used: set | None = None) -> dict | None:
        rng = rng or random.Random(7)
        used = used or set()
        terms = terms or [t for c in evidence for t, _, _ in definitions(c.text)]
        if len(terms) < 4:  # fall back to capitalised / long words as answer candidates
            words = re.findall(r"\b[A-Za-z][a-z]{6,}\b", " ".join(c.text for c in evidence))
            terms = list(dict.fromkeys(terms + words))
        used_text = " ".join(used).lower() + " " + avoid.lower()
        for c in evidence:
            for s in sentences(c.text):
                if len(s.split()) < 8 or ":" in s or "Priyanshi" in s:
                    continue  # skip headings / short fragments
                for t in sorted(terms, key=len, reverse=True):
                    if t.lower() in used_text:
                        continue  # this concept is already tested by another question
                    if re.search(rf"\b{re.escape(t)}\b", s, re.I) and not s.lower().startswith(t.lower()):
                        blank = re.sub(rf"\b{re.escape(t)}\b", "_____", s, count=1, flags=re.I)
                        stem = f"Fill in the blank: {blank}"
                        if stem in used or stem == avoid:
                            continue
                        pool = list({x.lower().rstrip("s"): x for x in terms
                                     if x.lower().rstrip("s") != t.lower().rstrip("s")}.values())
                        if len(pool) < 3:
                            continue
                        opts = [t] + rng.sample(pool, 3)
                        rng.shuffle(opts)
                        return {
                            "question": stem, "options": opts, "answer_index": opts.index(t),
                            "explanation": f"From the material: \"{s}\"", "citations": [c.id],
                            "proposed_difficulty": "medium",
                        }
        return None


def _short(text: str, words: int = 18) -> str:
    w = text.split()
    return " ".join(w[:words]) + ("..." if len(w) > words else "")
