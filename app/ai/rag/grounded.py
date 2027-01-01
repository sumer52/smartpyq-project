"""Deterministic, source-grounded summaries (no language model required).

The roadmap makes RAG optional and forbids fabricated answers.  This module
returns one of three states from retrieved reviewed questions:

``supported``            at least two relevant questions support the summary
``partial``              one relevant question, or weak retrieval
``insufficient_evidence`` nothing above the relevance floor

The text is extractive: it quotes the retrieved questions and their paper/year
citations.  It never claims that a question-paper text is a correct solution.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Sequence

from app.ai.retrieval.hybrid import HybridIndex

SUPPORTED = "supported"
PARTIAL = "partial"
INSUFFICIENT_EVIDENCE = "insufficient_evidence"

MIN_LEXICAL_SCORE = 0.5
MIN_COSINE = 0.20

# Task words do not identify a subject. "Explain the causes of the French
# Revolution" must not retrieve every question that starts with "Explain".
_TASK_WORDS = {
    "explain", "describe", "discuss", "define", "compare", "contrast",
    "state", "write", "list", "what", "which", "how", "why", "does",
    "did", "the", "and", "for", "with", "about", "from", "that",
    "this", "are", "was", "were", "give", "show", "tell", "paper",
    "question", "questions", "asked", "say", "says", "mention", "mentioned",
    "of", "in", "on", "to", "for", "with", "by", "at", "as", "its",
    "it", "is", "be", "an", "a", "if", "or", "nor", "can", "could",
    "should", "would", "do", "does", "any", "all", "there", "their",
}


@dataclass
class GroundedAnswer:
    answer_status: str
    summary: str
    supporting_question_ids: List[str] = field(default_factory=list)
    source_refs: List[dict] = field(default_factory=list)
    limitations: List[str] = field(default_factory=list)
    retrieved: List[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "answer_status": self.answer_status,
            "summary": self.summary,
            "supporting_question_ids": self.supporting_question_ids,
            "source_refs": self.source_refs,
            "limitations": self.limitations,
            "retrieved": self.retrieved,
        }


def _limitations(papers: int) -> List[str]:
    return [
        f"Available corpus covers {papers} paper{'s' if papers != 1 else ''}.",
        "A question paper proves a question was asked; it does not prove an answer is correct.",
        "No teacher-reviewed answer material is used in this response.",
    ]


def ask_grounded(
    documents: Sequence[dict],
    question: str,
    papers_analyzed: int = 0,
    k: int = 5,
    index=None,
) -> GroundedAnswer:
    """Retrieve evidence and answer extractively, or abstain."""
    query = (question or "").strip()
    if not query or not documents:
        return GroundedAnswer(
            INSUFFICIENT_EVIDENCE,
            "There is not enough reviewed question material in the available corpus to answer this.",
            limitations=_limitations(papers_analyzed),
        )

    by_id = {str(d.get("question_id")): d for d in documents}
    index = index or HybridIndex(documents)
    lexical = index.keyword.search(query, k)
    dense = index.semantic.search(query, max(k, 10))

    # A retrieved question is evidence only when it shares a *subject* word
    # with the query. Task words alone ("explain", "what") are not evidence,
    # otherwise every question would support every request.
    query_terms = {
        token.strip(".,?!;:'\"()[]").lower()
        for token in query.split()
        if token.strip(".,?!;:'\"()[]").lower() not in _TASK_WORDS
        and len(token.strip(".,?!;:'\"()[]")) >= 2
    }
    evidence = []
    for row in lexical:
        doc_text = str(by_id.get(row.doc_id, {}).get("text", "")).lower()
        if row.score > 0 and any(term in doc_text for term in query_terms):
            evidence.append((row.doc_id, row, "keyword"))
    if len(evidence) < 2:
        for row in dense:
            doc_text = str(by_id.get(row["question_id"], {}).get("text", "")).lower()
            if (row["score"] >= MIN_COSINE
                    and row["question_id"] not in {e[0] for e in evidence}
                    and any(term in doc_text for term in query_terms)):
                evidence.append((row["question_id"], None, "semantic"))

    if not evidence:
        return GroundedAnswer(
            INSUFFICIENT_EVIDENCE,
            "No reviewed question in the available papers is close enough to support an answer. "
            "The corpus may not cover this topic.",
            limitations=_limitations(papers_analyzed),
        )

    refs = []
    texts = []
    for doc_id, row, source in evidence[:k]:
        doc = by_id.get(doc_id)
        if doc is None:
            continue
        refs.append({
            "question_id": doc_id,
            "paper_key": doc.get("paper_key"),
            "paper_id": doc.get("paper_id"),
            "paper_title": doc.get("paper_title"),
            "page": doc.get("page"),
            "year": doc.get("year"),
            "retrieval": source,
        })
        texts.append((doc.get("text", ""), doc.get("year"), doc.get("paper_title")))

    if not refs:
        return GroundedAnswer(
            INSUFFICIENT_EVIDENCE,
            "Retrieval found no resolvable source for this question.",
            limitations=_limitations(papers_analyzed),
        )

    status = SUPPORTED if len(refs) >= 2 else PARTIAL
    quoted = "; ".join(
        f'"{text[:220]}" ({year or "year not recorded"} — {title or "paper"})'
        for text, year, title in texts[:3]
    )
    summary = (
        f"{len(refs)} related question{'s' if len(refs) != 1 else ''} found in the available papers: "
        f"{quoted}. These are historical question records, not verified model answers."
    )
    limitations = _limitations(papers_analyzed)
    if len(refs) < 2:
        limitations.append("Only one supporting question was found, so the answer is partial.")
    return GroundedAnswer(
        status,
        summary,
        supporting_question_ids=[ref["question_id"] for ref in refs],
        source_refs=refs,
        limitations=limitations,
        retrieved=[row.to_dict() if row is not None else {"question_id": doc_id}
                   for doc_id, row, _source in evidence[:k]],
    )


def historical_summary(documents: Sequence[dict], papers_analyzed: int, subject: Optional[str] = None) -> dict:
    """Evidence-backed pattern summary over the verified corpus slice."""
    if not documents:
        return {
            "answer_status": INSUFFICIENT_EVIDENCE,
            "summary": "No reviewed questions are available for this selection.",
            "supporting_question_ids": [],
            "source_refs": [],
            "limitations": _limitations(papers_analyzed),
        }
    years = sorted({d.get("year") for d in documents if d.get("year")})
    topics = {}
    for doc in documents:
        topic = doc.get("topic") or "Not detected"
        topics[topic] = topics.get(topic, 0) + 1
    ordered = sorted(topics.items(), key=lambda item: (-item[1], item[0]))
    topic_text = ", ".join(f"{name} ({count})" for name, count in ordered[:6])
    summary = (
        f"{len(documents)} reviewed questions across {papers_analyzed} paper"
        f"{'s' if papers_analyzed != 1 else ''} and {len(years)} observed year"
        f"{'s' if len(years) != 1 else ''} ({', '.join(str(y) for y in years) or 'years not recorded'}). "
        f"Most observed topics: {topic_text}."
    )
    return {
        "answer_status": SUPPORTED if len(documents) >= 3 else PARTIAL,
        "summary": summary,
        "supporting_question_ids": [str(d.get("question_id")) for d in documents[:20]],
        "source_refs": [
            {"question_id": d.get("question_id"), "paper_id": d.get("paper_id"),
             "paper_key": d.get("paper_key"), "year": d.get("year"), "page": d.get("page")}
            for d in documents[:20]
        ],
        "limitations": _limitations(papers_analyzed),
    }
