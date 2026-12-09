"""Repeat-question classification (highest-priority AI capability).

Four labels, in the roadmap's wording:

``EXACT``            same reviewed text after harmless formatting changes
``NEAR_DUPLICATE``   different wording, essentially the same required answer
``SAME_TOPIC``       same subject concept, materially different requested answer
``UNRELATED``        no useful relation

A high embedding similarity is never enough on its own.  Numbers, operators,
negation and the requested task are checked first; a conflict downgrades the
pair to at most ``SAME_TOPIC``.  Thresholds are deliberately conservative and
were chosen on the development split of ``benchmarks/ai/question_pairs.csv``,
then reported on the held-out split.
"""

from __future__ import annotations

import difflib
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence

from app.ai.normalization.core import (
    meaning_conflicts,
    normalize_text,
    token_set,
)

EXACT = "EXACT"
NEAR_DUPLICATE = "NEAR_DUPLICATE"
SAME_TOPIC = "SAME_TOPIC"
UNRELATED = "UNRELATED"
LABELS = (EXACT, NEAR_DUPLICATE, SAME_TOPIC, UNRELATED)

# Development-split thresholds. Do not change without re-running
# `python -m app.ai.evaluation.run_benchmarks`.
NEAR_CHAR_SIMILARITY = 0.86
NEAR_TOKEN_JACCARD = 0.62
NEAR_EMBEDDING_COSINE = 0.92
SAME_TOPIC_EMBEDDING_COSINE = 0.55


@dataclass
class PairVerdict:
    """Explainable result for one question pair."""

    label: str
    char_similarity: float
    token_jaccard: float
    embedding_cosine: Optional[float]
    evidence: List[str] = field(default_factory=list)
    conflicts: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "label": self.label,
            "char_similarity": round(self.char_similarity, 4),
            "token_jaccard": round(self.token_jaccard, 4),
            "embedding_cosine": (
                round(self.embedding_cosine, 4)
                if self.embedding_cosine is not None else None
            ),
            "evidence": list(self.evidence),
            "conflicts": list(self.conflicts),
        }


def _jaccard(a: set, b: set) -> float:
    if not a and not b:
        return 0.0
    return len(a & b) / len(a | b)


def classify_pair(
    left: str,
    right: str,
    topic_left: Optional[str] = None,
    topic_right: Optional[str] = None,
    embedding_cosine: Optional[float] = None,
) -> PairVerdict:
    """Classify one pair. Deterministic for the given inputs."""
    norm_left, norm_right = normalize_text(left), normalize_text(right)
    char_sim = difflib.SequenceMatcher(None, norm_left, norm_right).ratio()
    jaccard = _jaccard(token_set(left), token_set(right))
    conflicts = meaning_conflicts(left, right)
    evidence: List[str] = []

    if norm_left == norm_right:
        return PairVerdict(
            EXACT, char_sim, jaccard, embedding_cosine,
            evidence=["identical text after harmless formatting normalisation"],
        )

    if conflicts:
        # A conflict forbids EXACT/NEAR. The pair can still be a related
        # concept when it shares a real content word or the same subject topic.
        shared = token_set(left) & token_set(right)
        same_topic = bool(
            (topic_left and topic_right and topic_left == topic_right)
            or shared
            or (
                embedding_cosine is not None
                and embedding_cosine >= SAME_TOPIC_EMBEDDING_COSINE
                and jaccard >= 0.20
            )
        )
        return PairVerdict(
            SAME_TOPIC if same_topic else UNRELATED,
            char_sim,
            jaccard,
            embedding_cosine,
            evidence=["meaning-bearing difference detected; repeat label withheld"],
            conflicts=conflicts,
        )

    left_tokens, right_tokens = token_set(left), token_set(right)
    containment = (
        len(left_tokens & right_tokens) / max(1, min(len(left_tokens), len(right_tokens)))
    )
    strong_lexical = (
        char_sim >= NEAR_CHAR_SIMILARITY
        or (char_sim >= 0.78 and jaccard >= NEAR_TOKEN_JACCARD)
        # One text is the other plus a few function words: "Define a binary
        # search tree" / "Define binary search tree". Concept conflicts above
        # already block this when the extra words change the entity.
        or (containment >= 0.95 and abs(len(left_tokens) - len(right_tokens)) <= 2
            and char_sim >= 0.55)
    )
    strong_semantic = (
        embedding_cosine is not None
        and embedding_cosine >= NEAR_EMBEDDING_COSINE
        and jaccard >= 0.35
    )
    if strong_lexical or strong_semantic:
        if char_sim >= NEAR_CHAR_SIMILARITY:
            evidence.append(f"character similarity {char_sim:.2f}")
        if jaccard >= NEAR_TOKEN_JACCARD:
            evidence.append(f"token overlap {jaccard:.2f}")
        if strong_semantic:
            evidence.append(f"embedding similarity {embedding_cosine:.2f}")
        evidence.append("no number/operator/task conflict")
        return PairVerdict(
            NEAR_DUPLICATE, char_sim, jaccard, embedding_cosine, evidence,
        )

    # An identical syllabus/topic label is enough for SAME_TOPIC: it is the
    # weakest relation and is never counted as a repeat. Coarse labels such as
    # "english literature" therefore stay visible without inflating repeats.
    same_topic = bool(topic_left and topic_right and topic_left == topic_right)
    if same_topic:
        return PairVerdict(
            SAME_TOPIC, char_sim, jaccard, embedding_cosine,
            evidence=[f"shared topic '{topic_left}', different wording/task"],
        )

    if (
        embedding_cosine is not None
        and embedding_cosine >= 0.75
        and jaccard >= 0.30
    ):
        return PairVerdict(
            SAME_TOPIC, char_sim, jaccard, embedding_cosine,
            evidence=[f"semantic similarity {embedding_cosine:.2f} but weak lexical overlap"],
        )

    return PairVerdict(
        UNRELATED, char_sim, jaccard, embedding_cosine,
        evidence=["no exact, near-duplicate or topic evidence"],
    )


def repeat_precision(predicted: Sequence[str], gold: Sequence[str]) -> Dict[str, float]:
    """Repeat-vs-not-repeat precision/recall (the safety-critical view)."""
    repeat_labels = {EXACT, NEAR_DUPLICATE}
    tp = sum(1 for p, g in zip(predicted, gold) if p in repeat_labels and g in repeat_labels)
    fp = sum(1 for p, g in zip(predicted, gold) if p in repeat_labels and g not in repeat_labels)
    fn = sum(1 for p, g in zip(predicted, gold) if p not in repeat_labels and g in repeat_labels)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "tp": tp,
        "fp": fp,
        "fn": fn,
    }


def confusion_matrix(
    predicted: Sequence[str], gold: Sequence[str], labels: Iterable[str] = LABELS
) -> Dict[str, Dict[str, int]]:
    labels = list(labels)
    matrix = {g: {p: 0 for p in labels} for g in labels}
    for p, g in zip(predicted, gold):
        if g in matrix and p in matrix[g]:
            matrix[g][p] += 1
    return matrix


def per_label_scores(
    predicted: Sequence[str], gold: Sequence[str], labels: Iterable[str] = LABELS
) -> Dict[str, Dict[str, float]]:
    scores: Dict[str, Dict[str, float]] = {}
    total = len(gold) or 1
    for label in labels:
        tp = sum(1 for p, g in zip(predicted, gold) if p == label and g == label)
        fp = sum(1 for p, g in zip(predicted, gold) if p == label and g != label)
        fn = sum(1 for p, g in zip(predicted, gold) if p != label and g == label)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        scores[label] = {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "support": sum(1 for g in gold if g == label),
            "accuracy": round(tp / total, 4),
        }
    return scores
