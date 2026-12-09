"""Hybrid retrieval via Reciprocal Rank Fusion (RRF).

RRF combines rank positions only, so raw BM25 and cosine scores are never
treated as comparable or as probabilities. Formula: sum(1 / (k + rank)),
with k = 60 as documented in the roadmap's example.
"""

from __future__ import annotations

from typing import Dict, List, Sequence

from app.ai.retrieval.lexical import BM25Index
from app.ai.retrieval.semantic import SemanticIndex

RRF_K = 60


def reciprocal_rank_fusion(
    ranked_lists: Sequence[Sequence[str]], k: int = RRF_K
) -> List[tuple]:
    """Return [(doc_id, rrf_score)] sorted best first."""
    scores: Dict[str, float] = {}
    for ranked in ranked_lists:
        for rank, doc_id in enumerate(ranked, start=1):
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda item: (-item[1], item[0]))


class HybridIndex:
    def __init__(self, documents: Sequence[dict]):
        self.documents = list(documents)
        self.keyword = BM25Index(self.documents)
        self.semantic = SemanticIndex(self.documents)
        self.by_id = {str(d.get("question_id")): d for d in self.documents}

    def search(self, query: str, k: int = 10) -> List[dict]:
        lexical = [r.doc_id for r in self.keyword.search(query, max(k * 3, 30))]
        dense = [r["question_id"] for r in self.semantic.search(query, max(k * 3, 30))]
        fused = reciprocal_rank_fusion([lexical, dense])[:k]
        out = []
        for doc_id, score in fused:
            doc = self.by_id.get(doc_id, {})
            out.append({
                "question_id": doc_id,
                "text": doc.get("text", ""),
                "score": round(score, 6),
                "meta": {key: value for key, value in doc.items()
                         if key not in ("text", "question_id")},
            })
        return out
