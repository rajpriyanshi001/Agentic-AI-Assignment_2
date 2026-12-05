"""Pedagogy Specialist logic: Bloom's-taxonomy level + difficulty calibration
+ question-quality flags for multiple-choice questions.

This agent is independent of the main app: it only receives questions
through the A2A protocol and sends back ratings.

Author: Priyanshi Raj
"""
from __future__ import annotations

import re
from collections import Counter

BLOOM_ORDER = ["remember", "understand", "apply", "analyze", "evaluate", "create"]

BLOOM_PATTERNS = [
    ("create", r"\b(design|propose|construct|formulate|devise|create)\b"),
    ("evaluate", r"\b(evaluate|justify|best argument|most appropriate|assess|which .* better)\b"),
    ("analyze", r"\b(compare|contrast|differen\w*|distinguish|analy[sz]e|relationship between)\b"),
    ("apply", r"\b(calculate|compute|predict|what would happen|if .* then|solve|apply|estimate|how many)\b"),
    ("understand", r"\b(explain|why|how does|describe how|summari[sz]e|what happens|purpose of|role of|main function|because)\b"),
    ("remember", r"\b(define|what is|which of the following best describes|fill in the blank|identify|name|which term|called|list)\b"),
]

BASE_DIFFICULTY = {"remember": 1, "understand": 2, "apply": 3, "analyze": 3, "evaluate": 4, "create": 4}
LABELS = {1: "easy", 2: "medium", 3: "medium", 4: "hard"}


def _words(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]{3,}", s.lower())}


def bloom_level(question: str) -> str:
    for level, pat in BLOOM_PATTERNS:  # highest level first
        if level == "analyze" and re.search(r"\b(NOT|EXCEPT)\b", question):  # case-sensitive on purpose
            return level
        if re.search(pat, question, flags=re.IGNORECASE):
            return level
    return "understand"


def rate(q: dict) -> dict:
    question = str(q.get("question", ""))
    options = [str(o) for o in q.get("options", [])]
    ai = q.get("answer_index", 0) if isinstance(q.get("answer_index"), int) else 0
    level = bloom_level(question)
    score = BASE_DIFFICULTY[level]
    reasons = [f"Bloom level '{level}' (base difficulty {score})"]
    flags = []

    if len(question.split()) > 30:
        score += 1
        reasons.append("long stem (+1)")
    if re.search(r"\b(NOT|EXCEPT)\b", question):
        score += 1
        flags.append("negative_phrasing")
        reasons.append("negative phrasing (+1)")
    if any(o.strip().lower() in {"all of the above", "none of the above"} for o in options):
        flags.append("all_or_none_of_the_above")
    if len({o.strip().lower() for o in options}) < len(options):
        flags.append("duplicate_options")
    if options and 0 <= ai < len(options):
        lens = [len(o) for o in options]
        others = [l for i, l in enumerate(lens) if i != ai] or [1]
        if lens[ai] > 1.8 * (sum(others) / len(others)):
            flags.append("answer_noticeably_longer_than_distractors")
            score -= 1
            reasons.append("correct option stands out by length (-1)")
        # very similar options are harder to tell apart
        sims = []
        for i in range(len(options)):
            for j in range(i + 1, len(options)):
                a, b = _words(options[i]), _words(options[j])
                if a and b:
                    sims.append(len(a & b) / len(a | b))
        if sims and sum(sims) / len(sims) > 0.35:
            score += 1
            reasons.append("options are very similar (+1)")
    score = max(1, min(4, score))
    return {
        "id": q.get("id"),
        "bloom_level": level,
        "difficulty": LABELS[score],
        "difficulty_score": score,
        "flags": flags,
        "rationale": "; ".join(reasons),
    }


def calibrate(questions: list[dict]) -> dict:
    ratings = [rate(q) for q in questions]
    blooms = Counter(r["bloom_level"] for r in ratings)
    diffs = Counter(r["difficulty"] for r in ratings)
    recs = []
    if ratings and blooms["remember"] / len(ratings) > 0.6:
        recs.append("More than 60% of questions are pure recall; consider adding 'why/how' or comparison questions.")
    if ratings and diffs["hard"] == 0:
        recs.append("No hard questions; consider one analysis-level question.")
    flagged = [r["id"] for r in ratings if r["flags"]]
    if flagged:
        recs.append(f"Check item-writing flags on: {', '.join(map(str, flagged))}.")
    return {
        "ratings": ratings,
        "distribution": {"bloom": dict(blooms), "difficulty": dict(diffs)},
        "recommendations": recs,
    }
