"""Retrieval-Augmented Generation (RAG) layer.

* Loads course material (.txt, .md, .pdf)
* Splits it into overlapping word chunks, each with a stable citation id
  such as ``photosynthesis.md#c3`` (and the PDF page when known)
* Builds a BM25 keyword index (pure Python, no GPU / no API key needed)
* ``retrieve()`` returns the best chunks for a query  -> used by every agent
* ``support_score()`` measures how well a claim is backed by evidence text
  -> used by the Accuracy Reviewer to spot unsupported questions

Author: Priyanshi Raj
"""
from __future__ import annotations

import math
import re
import threading
from collections import Counter
from dataclasses import dataclass, asdict
from pathlib import Path

from pypdf import PdfReader

from .config import settings

STOPWORDS = set(
    """a an the and or but if then else of to in on at by for with from into over under about as is are was were be been
    being this that these those it its it's their there they them he she his her we our you your i me my which who whom
    whose what when where why how all any both each few more most other some such no nor not only own same so than too
    very can will just should would could may might must do does did doing have has had having also than per via e.g
    i.e etc following best describes statement true false correct incorrect according material course question answer
    one two used use uses using called known""".split()
)

_word_re = re.compile(r"[A-Za-z][A-Za-z0-9\-]+|\d+(?:\.\d+)?")


def _stem(w: str) -> str:
    for suf in ("ization", "ations", "ation", "ments", "ment", "ness", "ings", "ing", "ies", "ied", "ers", "ed", "es", "ly", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            if suf in ("ies", "ied"):
                return w[: -len(suf)] + "y"
            return w[: -len(suf)]
    return w


def tokenize(text: str, keep_stopwords: bool = False) -> list[str]:
    toks = [t.lower() for t in _word_re.findall(text)]
    if not keep_stopwords:
        toks = [t for t in toks if t not in STOPWORDS and len(t) > 1]
    return [_stem(t) for t in toks]


@dataclass
class Chunk:
    id: str           # citation id, e.g. "photosynthesis.md#c3"
    doc: str          # file name
    index: int        # chunk number inside the doc
    text: str
    page: int | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def _read_document(path: Path) -> list[tuple[str, int | None]]:
    """Return list of (text, page_number) blocks."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        reader = PdfReader(str(path))
        return [((p.extract_text() or ""), i + 1) for i, p in enumerate(reader.pages)]
    if suffix in {".txt", ".md", ".markdown"}:
        text = path.read_text(encoding="utf-8", errors="ignore")
        # turn markdown headings into short sentences so they do not glue onto the next sentence
        text = re.sub(r"^#+\s*(.+?)\s*$", lambda m: m.group(1).rstrip(".:") + ".", text, flags=re.MULTILINE)
        return [(text, None)]
    raise ValueError(f"Unsupported file type: {path.suffix} (use .pdf, .txt or .md)")


def chunk_text(text: str, size: int, overlap: int) -> list[str]:
    # keep paragraph boundaries where possible, then window by words
    words = text.split()
    if not words:
        return []
    step = max(1, size - overlap)
    out = []
    for start in range(0, len(words), step):
        piece = words[start : start + size]
        if len(piece) < 15 and out:  # tiny tail -> merge into previous
            out[-1] = out[-1] + " " + " ".join(piece)
            break
        out.append(" ".join(piece))
        if start + size >= len(words):
            break
    return out


class RAGIndex:
    """Thread-safe in-memory BM25 index over all uploaded documents."""

    k1 = 1.5
    b = 0.75

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.chunks: list[Chunk] = []
        self._tfs: list[Counter] = []
        self._df: Counter = Counter()
        self._avgdl = 0.0

    # ---------- building ----------
    def rebuild(self, folder: Path | None = None) -> None:
        folder = folder or settings.UPLOAD_DIR
        chunks: list[Chunk] = []
        for path in sorted(folder.glob("*")):
            if path.suffix.lower() not in {".pdf", ".txt", ".md", ".markdown"}:
                continue
            n = 0
            for block, page in _read_document(path):
                for piece in chunk_text(block, settings.CHUNK_SIZE_WORDS, settings.CHUNK_OVERLAP_WORDS):
                    chunks.append(Chunk(id=f"{path.name}#c{n}", doc=path.name, index=n, text=piece, page=page))
                    n += 1
        self._set(chunks)

    def _set(self, chunks: list[Chunk]) -> None:
        tfs = [Counter(tokenize(c.text)) for c in chunks]
        df: Counter = Counter()
        for tf in tfs:
            df.update(tf.keys())
        avgdl = (sum(sum(tf.values()) for tf in tfs) / len(tfs)) if tfs else 0.0
        with self._lock:
            self.chunks, self._tfs, self._df, self._avgdl = chunks, tfs, df, avgdl

    # ---------- querying ----------
    def documents(self) -> list[dict]:
        docs: dict[str, int] = {}
        for c in self.chunks:
            docs[c.doc] = docs.get(c.doc, 0) + 1
        return [{"name": k, "chunks": v} for k, v in docs.items()]

    def get(self, chunk_id: str) -> Chunk | None:
        for c in self.chunks:
            if c.id == chunk_id:
                return c
        return None

    def retrieve(self, query: str, k: int | None = None, doc_filter: list[str] | None = None) -> list[tuple[Chunk, float]]:
        k = k or settings.TOP_K
        q = tokenize(query)
        n = len(self.chunks)
        if not q or n == 0:
            return []
        scored = []
        with self._lock:
            for c, tf in zip(self.chunks, self._tfs):
                if doc_filter and c.doc not in doc_filter:
                    continue
                dl = sum(tf.values()) or 1
                s = 0.0
                for t in q:
                    if t not in tf:
                        continue
                    idf = math.log(1 + (n - self._df[t] + 0.5) / (self._df[t] + 0.5))
                    f = tf[t]
                    s += idf * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * dl / (self._avgdl or 1)))
                if s > 0:
                    scored.append((c, round(s, 4)))
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:k]

    def overview_chunks(self, per_doc: int = 4, doc_filter: list[str] | None = None) -> list[Chunk]:
        """First few chunks of each doc - used when no topic is given."""
        out, seen = [], Counter()
        for c in self.chunks:
            if doc_filter and c.doc not in doc_filter:
                continue
            if seen[c.doc] < per_doc:
                out.append(c)
                seen[c.doc] += 1
        return out


def support_score(claim: str, evidence: str) -> float:
    """Share of the claim's content words that appear in the evidence (0..1).

    A cheap, explainable grounding check. 1.0 = every key word of the claim
    is found in the source text; ~0 = the claim talks about things the
    course material never mentions.
    """
    c = set(tokenize(claim))
    if not c:
        return 0.0
    e = set(tokenize(evidence))
    return round(len(c & e) / len(c), 3)


def format_context(chunks: list[Chunk]) -> str:
    """Render chunks for an LLM prompt, each tagged with its citation id."""
    parts = []
    for c in chunks:
        page = f", page {c.page}" if c.page else ""
        parts.append(f"[{c.id}{page}]\n{c.text}")
    return "\n\n".join(parts)


index = RAGIndex()
