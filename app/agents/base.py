"""Shared pieces for all agents.

``RunContext`` is the team's shared "blackboard": every agent reads the
current run from it and writes messages to its trace, so the coordinator
and the teacher can see exactly who said what to whom.

Author: Priyanshi Raj
"""
from __future__ import annotations

import re

from .. import store


class RunContext:
    def __init__(self, run: dict):
        self.run = run

    def say(self, sender: str, receiver: str, kind: str, content: str, data: dict | None = None) -> None:
        """Record one agent-to-agent (or agent-to-human) message."""
        self.run["trace"].append(
            {
                "ts": store.now(),
                "from": sender,
                "to": receiver,
                "type": kind,
                "content": content,
                **({"data": data} if data else {}),
            }
        )
        store.save(self.run)

    def status(self, status: str) -> None:
        self.run["status"] = status
        store.save(self.run)


class Agent:
    name = "Agent"
    role = ""

    def __init__(self, ctx: RunContext):
        self.ctx = ctx

    def say(self, receiver: str, kind: str, content: str, data: dict | None = None) -> None:
        self.ctx.say(self.name, receiver, kind, content, data)


# ---------- small text helpers used by the offline (rule-based) mode ----------
_sent_re = re.compile(r"(?<=[.!?])\s+")


def clean(text: str) -> str:
    text = re.sub(r"[#*_>`]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def sentences(text: str) -> list[str]:
    out = []
    for s in _sent_re.split(clean(text)):
        s = s.strip()
        if 6 <= len(s.split()) <= 45 and s[-1:] in ".!?" and s[0].isupper():
            out.append(s)
    return out


_def_re = re.compile(
    r"^(?:The |An |A )?(?P<term>[A-Za-z][A-Za-z0-9\-() ]{2,60}?)\s+(?P<verb>is|are|refers to|means)\s+(?P<defn>.{12,})$"
)


_BAD_TERM_START = {"if", "when", "each", "all", "this", "it", "in", "at", "there", "these", "they", "that", "its",
                   "some", "most", "many", "both", "three", "two", "four", "overall", "every"}
_BAD_DEF_START = {"found", "used", "known", "made", "given", "called", "too", "not", "very", "more", "less", "mainly",
                  "mostly", "usually", "also", "often", "written", "designed", "controlled", "removed", "added"}


def definitions(text: str) -> list[tuple[str, str, str]]:
    """Find simple definitional sentences ('X is a ...', 'X refers to ...') -> (term, definition, sentence)."""
    found = []
    for s in sentences(text):
        m = _def_re.match(s)
        if not m:
            continue
        term = m.group("term").strip()
        term = term[0].upper() + term[1:]
        words = term.split()
        if len(words) > 5 or words[0].lower() in _BAD_TERM_START or (len(words) > 1 and words[1].lower() in _BAD_TERM_START):
            continue
        defn = m.group("defn").rstrip(".")
        first = defn.split()[0].lower()
        if first in _BAD_DEF_START or first.endswith("ed") or first[0].isdigit():
            continue
        if m.group("verb") == "is" and first not in {"a", "an", "the", "one"}:
            continue  # 'X is released...' is a statement, not a definition
        found.append((term, defn, s))
    return found
