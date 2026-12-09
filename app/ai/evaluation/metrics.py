"""Evaluation metrics with no heavy dependencies.

Character/word error rate use Levenshtein edit distance; retrieval uses
Recall@K, MRR@10 and graded nDCG@10.
"""

from __future__ import annotations

import math
from typing import Dict, Iterable, List, Optional, Sequence


def edit_distance(reference: Sequence, hypothesis: Sequence) -> int:
    """Levenshtein distance over any sequence (characters or words)."""
    if not reference:
        return len(hypothesis)
    if not hypothesis:
        return len(reference)
    previous = list(range(len(hypothesis) + 1))
    for i, ref in enumerate(reference, start=1):
        current = [i]
        for j, hyp in enumerate(hypothesis, start=1):
            cost = 0 if ref == hyp else 1
            current.append(min(
                previous[j] + 1,       # deletion
                current[j - 1] + 1,    # insertion
                previous[j - 1] + cost  # substitution
            ))
        previous = current
    return previous[-1]


def character_error_rate(reference: str, hypothesis: str) -> float:
    ref = reference or ""
    return edit_distance(ref, hypothesis or "") / max(1, len(ref))


def word_error_rate(reference: str, hypothesis: str) -> float:
    ref = (reference or "").split()
    return edit_distance(ref, (hypothesis or "").split()) / max(1, len(ref))


def question_detection_recall(gold: Sequence[str], extracted: Sequence[str],
                              threshold: float = 0.82) -> Dict[str, float]:
    """Greedy one-to-one matching: a gold question is found when a distinct
    extracted question is at least ``threshold`` similar."""
    import difflib

    used = set()
    found = 0
    for reference in gold:
        best_index, best_score = None, 0.0
        for index, candidate in enumerate(extracted):
            if index in used:
                continue
            score = difflib.SequenceMatcher(None, reference.lower(), candidate.lower()).ratio()
            if score > best_score:
                best_index, best_score = index, score
        if best_index is not None and best_score >= threshold:
            used.add(best_index)
            found += 1
    return {
        "gold_questions": len(gold),
        "extracted_questions": len(extracted),
        "matched_questions": found,
        "recall": round(found / max(1, len(gold)), 4),
        "boundary_accuracy": round(found / max(1, len(extracted)), 4),
    }


def recall_at_k(ranked_ids: Sequence[str], relevant_ids: Iterable[str], k: int = 5) -> float:
    relevant = set(relevant_ids)
    if not relevant:
        return 0.0
    return len(set(ranked_ids[:k]) & relevant) / len(relevant)


def reciprocal_rank(ranked_ids: Sequence[str], relevant_ids: Iterable[str], k: int = 10) -> float:
    relevant = set(relevant_ids)
    for rank, doc_id in enumerate(ranked_ids[:k], start=1):
        if doc_id in relevant:
            return 1.0 / rank
    return 0.0


def ndcg_at_k(ranked_ids: Sequence[str], gains: Dict[str, int], k: int = 10) -> float:
    """Graded nDCG with linear gains (relevance grade 0-3)."""
    def dcg(ids: Sequence[str]) -> float:
        total = 0.0
        for rank, doc_id in enumerate(ids[:k], start=1):
            gain = gains.get(doc_id, 0)
            total += gain / math.log2(rank + 1)
        return total

    ideal = sorted(gains.values(), reverse=True)[:k]
    ideal_dcg = sum(gain / math.log2(rank + 1) for rank, gain in enumerate(ideal, start=1))
    if ideal_dcg == 0:
        return 0.0
    return dcg(ranked_ids) / ideal_dcg


def percentile(values: Sequence[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round((p / 100.0) * (len(ordered) - 1)))))
    return ordered[index]
