"""BM25 lexical retrieval baseline.

A reproducible BM25 implementation (``k1=1.5``, ``b=0.75``) over reviewed
question text. It exists so the semantic index can be compared against a strong
simple baseline on exactly the same queries. No database, no network.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[a-z])?")
_STOP = {
    "the", "a", "an", "of", "in", "on", "and", "or", "to", "for", "with",
    "is", "are", "was", "were", "be", "by", "from", "as", "at", "that",
    "this", "it", "its", "what", "which", "how", "why", "explain",
}


def tokenize(text: str) -> List[str]:
    return [t for t in _TOKEN_RE.findall((text or "").lower()) if t not in _STOP]


@dataclass
class ScoredDocument:
    doc_id: str
    score: float
    text: str
    meta: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "question_id": self.doc_id,
            "text": self.text,
            "score": round(self.score, 4),
            "meta": self.meta,
        }


class BM25Index:
    model_id = "bm25-k1.5-b0.75"

    def __init__(self, documents: Sequence[dict], text_key: str = "text", id_key: str = "question_id"):
        self.text_key = text_key
        self.id_key = id_key
        self.documents: List[dict] = list(documents)
        self.doc_tokens: List[List[str]] = [tokenize(d.get(text_key, "")) for d in self.documents]
        self.doc_len = [len(tokens) for tokens in self.doc_tokens]
        self.avgdl = (sum(self.doc_len) / len(self.doc_len)) if self.doc_len else 0.0
        self.df: Dict[str, int] = {}
        self.tf: List[Dict[str, int]] = []
        for tokens in self.doc_tokens:
            counts: Dict[str, int] = {}
            for token in tokens:
                counts[token] = counts.get(token, 0) + 1
            self.tf.append(counts)
            for token in counts:
                self.df[token] = self.df.get(token, 0) + 1
        self.n_docs = len(self.documents)

    def _idf(self, term: str) -> float:
        df = self.df.get(term, 0)
        return math.log(1.0 + (self.n_docs - df + 0.5) / (df + 0.5))

    def search(self, query: str, k: int = 10) -> List[ScoredDocument]:
        terms = tokenize(query)
        if not terms or not self.documents:
            return []
        k1, b = 1.5, 0.75
        scored: List[Tuple[float, int]] = []
        for index, counts in enumerate(self.tf):
            score = 0.0
            length = self.doc_len[index] or 1
            for term in terms:
                freq = counts.get(term, 0)
                if not freq:
                    continue
                denom = freq + k1 * (1 - b + b * length / (self.avgdl or 1))
                score += self._idf(term) * (freq * (k1 + 1)) / denom
            if score > 0:
                scored.append((score, index))
        scored.sort(key=lambda item: (-item[0], item[1]))
        results = []
        for score, index in scored[:k]:
            doc = self.documents[index]
            results.append(
                ScoredDocument(
                    doc_id=str(doc.get(self.id_key)),
                    score=score,
                    text=doc.get(self.text_key, ""),
                    meta={key: value for key, value in doc.items()
                          if key not in (self.text_key, self.id_key)},
                )
            )
        return results


def keyword_search(documents: Sequence[dict], query: str, k: int = 10) -> List[dict]:
    return [doc.to_dict() for doc in BM25Index(documents).search(query, k)]
