"""Keyword, semantic and hybrid retrieval behaviour."""

from app.ai.retrieval.hybrid import HybridIndex
from app.ai.retrieval.lexical import BM25Index
from app.ai.retrieval.semantic import SemanticIndex

DOCS = [
    {"question_id": "q1", "text": "Explain insertion into a binary search tree."},
    {"question_id": "q2", "text": "Explain the themes in the story Romance of a Busy Broker."},
    {"question_id": "q3", "text": "Explain traversal of a binary tree."},
]


def test_keyword_search_ranks_the_matching_question_first():
    results = BM25Index(DOCS).search("binary search tree insertion", 3)
    assert results[0].doc_id == "q1"


def test_semantic_index_is_available_and_ranked():
    index = SemanticIndex(DOCS)
    assert index.available
    results = index.search("binary search tree", 2)
    assert results and results[0]["question_id"] in {"q1", "q3"}
    assert 0.0 <= results[0]["score"] <= 1.0


def test_hybrid_returns_unique_ids():
    results = HybridIndex(DOCS).search("busy broker themes", 3)
    ids = [row["question_id"] for row in results]
    assert len(ids) == len(set(ids))
    assert ids[0] == "q2"


def test_out_of_corpus_query_returns_nothing():
    assert BM25Index(DOCS).search("photosynthesis chlorophyll", 5) == []
