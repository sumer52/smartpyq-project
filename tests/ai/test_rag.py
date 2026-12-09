"""Grounded answers: support, partial support and abstention."""

from app.ai.rag.grounded import (
    INSUFFICIENT_EVIDENCE,
    PARTIAL,
    SUPPORTED,
    ask_grounded,
    historical_summary,
)

DOCS = [
    {"question_id": "q1", "text": "Significance of the statue in Lawley Road", "paper_key": "p1",
     "paper_id": 1, "paper_title": "OU 2025", "year": 2025, "page": 1, "topic": "english literature"},
    {"question_id": "q2", "text": "How does R.K. Narayan use satire in Lawley Road?", "paper_key": "p1",
     "paper_id": 1, "paper_title": "OU 2025", "year": 2025, "page": 1, "topic": "english literature"},
]


def test_supported_answer_has_valid_citations():
    answer = ask_grounded(DOCS, "What does Lawley Road say about the statue?", papers_analyzed=1)
    assert answer.answer_status in (SUPPORTED, PARTIAL)
    assert answer.source_refs
    valid = {d["question_id"] for d in DOCS}
    assert all(ref["question_id"] in valid for ref in answer.source_refs)


def test_unrelated_question_abstains():
    answer = ask_grounded(DOCS, "Explain photosynthesis in plants.", papers_analyzed=1)
    assert answer.answer_status == INSUFFICIENT_EVIDENCE
    assert answer.source_refs == []


def test_empty_corpus_abstains():
    answer = ask_grounded([], "What is a binary tree?", papers_analyzed=0)
    assert answer.answer_status == INSUFFICIENT_EVIDENCE


def test_summary_lists_limitations():
    summary = historical_summary(DOCS, papers_analyzed=1)
    assert summary["answer_status"] in (SUPPORTED, PARTIAL)
    assert any("does not prove" in text for text in summary["limitations"])
