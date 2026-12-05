"""Content Analyst agent - turns retrieved course material into cited study notes.

Author: Priyanshi Raj
"""
from __future__ import annotations

from collections import Counter

from .. import llm
from ..rag import Chunk, format_context, index, tokenize
from .base import Agent, clean, definitions, sentences

SYSTEM = """You are the CONTENT ANALYST agent in a multi-agent study assistant.
Write clear study notes for students using ONLY the course material given to you.
Rules:
- Every point and every key concept MUST cite the chunk ids it came from, exactly as
  they appear in square brackets, e.g. "photosynthesis.md#c2".
- Never add facts that are not in the material. If something is missing, leave it out.
- Keep language simple."""

SCHEMA = """Return JSON:
{"title": str,
 "summary": str,                        // 2-3 sentences
 "learning_objectives": [str],          // 3-5 items
 "key_concepts": [{"term": str, "definition": str, "citations": [chunk_id]}],
 "sections": [{"heading": str, "points": [{"text": str, "citations": [chunk_id]}]}]}"""


class ContentAnalyst(Agent):
    name = "Content Analyst"
    role = "Reads the uploaded material (via RAG) and writes cited study notes + key concepts."

    def gather(self, topic: str, docs: list[str] | None) -> list[Chunk]:
        if topic.strip():
            hits = [c for c, _ in index.retrieve(topic, k=10, doc_filter=docs)]
            # add neighbouring overview chunks so notes are not too narrow
            hit_docs = sorted({c.doc for c in hits[:3]}) or docs  # stay inside the documents that match the topic
            extra = [c for c in index.overview_chunks(per_doc=6, doc_filter=hit_docs) if c not in hits]
            chunks = hits + extra[: max(0, 12 - len(hits))]
        else:
            chunks = index.overview_chunks(per_doc=6, doc_filter=docs)
        self.say(
            "RAG index",
            "retrieval",
            f"Retrieved {len(chunks)} chunks for topic '{topic or '(whole material)'}'",
            {"chunk_ids": [c.id for c in chunks]},
        )
        return chunks

    def analyse(self, topic: str, docs: list[str] | None) -> tuple[dict, list[Chunk]]:
        chunks = self.gather(topic, docs)
        if not chunks:
            raise RuntimeError("No course material indexed. Upload documents first.")
        try:
            notes = llm.chat_json(SYSTEM, f"Topic: {topic or 'whole material'}\n\nCOURSE MATERIAL:\n{format_context(chunks)}\n\n{SCHEMA}")
            notes = self._normalise(notes)
            how = "LLM"
        except llm.LLMUnavailable as e:
            notes = self._offline_notes(topic, chunks)
            how = f"rule-based ({e})"
        n_points = sum(len(s["points"]) for s in notes["sections"])
        self.say(
            "Coordinator",
            "notes_draft",
            f"Drafted notes ({how}): {len(notes['key_concepts'])} key concepts, {n_points} points, all with citations.",
        )
        return notes, chunks

    @staticmethod
    def _normalise(n: dict) -> dict:
        n.setdefault("title", "Study notes")
        n.setdefault("summary", "")
        n.setdefault("learning_objectives", [])
        n["key_concepts"] = [k for k in n.get("key_concepts", []) if isinstance(k, dict) and k.get("term")]
        for k in n["key_concepts"]:
            k["citations"] = [str(c).strip("[] ") for c in k.get("citations", [])]
        secs = []
        for s in n.get("sections", []):
            pts = []
            for p in s.get("points", []):
                if isinstance(p, str):
                    p = {"text": p, "citations": []}
                p["citations"] = [str(c).strip("[] ") for c in p.get("citations", [])]
                pts.append(p)
            secs.append({"heading": s.get("heading", "Notes"), "points": pts})
        n["sections"] = secs
        return n

    # ---------------- offline / rule-based fallback ----------------
    def _offline_notes(self, topic: str, chunks: list[Chunk]) -> dict:
        all_tokens = Counter(t for c in chunks for t in tokenize(c.text))
        concepts, seen = [], set()
        for c in chunks:
            for term, defn, _ in definitions(c.text):
                if term.lower() in seen:
                    continue
                seen.add(term.lower())
                concepts.append({"term": term, "definition": defn, "citations": [c.id]})
        sections, used = [], set()
        for c in sorted(chunks[:8], key=lambda c: (c.doc, c.index)):
            sents = [s for s in sentences(c.text) if s not in used]
            ranked = sorted(sents, key=lambda s: -sum(all_tokens[t] for t in set(tokenize(s))) / (len(s.split()) ** 0.5))
            pts = [{"text": s, "citations": [c.id]} for s in ranked[:3]]
            used.update(p["text"] for p in pts)
            if pts:
                first = sents[0] if sents else clean(c.text)
                heading = first if len(first) <= 70 else first[:67].rsplit(" ", 1)[0] + "..."
                page = f", p.{c.page}" if c.page else ""
                sections.append({"heading": f"{heading} ({c.doc}{page})", "points": pts})
        docs = sorted({c.doc for c in chunks})
        return {
            "title": f"Study notes: {topic or ', '.join(docs)}",
            "summary": f"Notes built from {len(chunks)} retrieved passages of {', '.join(docs)}.",
            "learning_objectives": [f"Explain {k['term']}" for k in concepts[:4]],
            "key_concepts": concepts[:12],
            "sections": sections,
        }
