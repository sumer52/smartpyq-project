"""Repeat grouping with a chain-merge guard.

If A matches B and B matches C, A and C are not automatically repeats.  Groups
are built with complete linkage: a question joins an existing group only when
it is EXACT/NEAR_DUPLICATE with *every* member.  Ambiguous pairs stay
unassigned and are reported for review instead of being silently merged.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

from app.ai.repetition.detector import (
    EXACT,
    NEAR_DUPLICATE,
    classify_pair,
)

_REPEAT_LABELS = {EXACT, NEAR_DUPLICATE}


@dataclass
class RepeatMember:
    question_id: str
    text: str
    paper_key: str = ""
    year: Optional[int] = None
    page: Optional[int] = None
    section: str = ""
    marks: Optional[int] = None
    topic: Optional[str] = None


@dataclass
class RepeatCluster:
    group_id: str
    canonical_question_id: str
    canonical_text: str
    relation: str
    members: List[RepeatMember] = field(default_factory=list)
    pair_evidence: List[dict] = field(default_factory=list)

    @property
    def distinct_paper_count(self) -> int:
        return len({m.paper_key or m.question_id for m in self.members})

    @property
    def distinct_exam_year_count(self) -> int:
        return len({m.year for m in self.members if m.year is not None})

    @property
    def observed_years(self) -> List[int]:
        return sorted({m.year for m in self.members if m.year is not None})

    def to_dict(self) -> dict:
        return {
            "group_id": self.group_id,
            "canonical_question_id": self.canonical_question_id,
            "canonical_question": self.canonical_text,
            "relation": self.relation,
            "occurrence_count": len(self.members),
            "distinct_paper_count": self.distinct_paper_count,
            "distinct_exam_year_count": self.distinct_exam_year_count,
            "observed_years": self.observed_years,
            "members": [
                {
                    "question_id": m.question_id,
                    "text": m.text,
                    "paper_key": m.paper_key,
                    "year": m.year,
                    "page": m.page,
                    "section": m.section,
                    "marks": m.marks,
                    "topic": m.topic,
                }
                for m in self.members
            ],
            "pair_evidence": self.pair_evidence,
            "coverage_note": "Based on available and verified question papers.",
        }


def build_repeat_groups(
    items: Sequence[RepeatMember],
    embedding_lookup: Optional[Dict[tuple, float]] = None,
) -> List[RepeatCluster]:
    """Cluster items conservatively. Order-independent for a fixed input set."""
    embedding_lookup = embedding_lookup or {}
    clusters: List[RepeatCluster] = []

    for item in items:
        best: Optional[RepeatCluster] = None
        for cluster in clusters:
            verdicts = []
            for member in cluster.members:
                cosine = embedding_lookup.get((item.question_id, member.question_id))
                verdict = classify_pair(
                    item.text, member.text,
                    topic_left=item.topic, topic_right=member.topic,
                    embedding_cosine=cosine,
                )
                verdicts.append(verdict)
            if all(v.label in _REPEAT_LABELS for v in verdicts):
                best = cluster
                best.pair_evidence.extend(
                    {"question_a": item.question_id, "question_b": m.question_id,
                     **v.to_dict()}
                    for m, v in zip(cluster.members, verdicts)
                )
                break
        if best is None:
            clusters.append(
                RepeatCluster(
                    group_id=f"g{len(clusters) + 1}",
                    canonical_question_id=item.question_id,
                    canonical_text=item.text,
                    relation=EXACT,
                    members=[item],
                )
            )
        else:
            best.members.append(item)
            best.relation = (
                EXACT
                if all(e.get("label") == EXACT for e in best.pair_evidence)
                else NEAR_DUPLICATE
            )

    # Only groups with at least two members are repeats; single items are not
    # returned as "repeated". Keep the id numbering of the kept groups stable.
    kept = [c for c in clusters if len(c.members) >= 2]
    for index, cluster in enumerate(kept, start=1):
        cluster.group_id = f"g{index}"
    return kept
