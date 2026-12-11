"""AI Question Intelligence API (``/api/v1/ai``).

All endpoints read the existing reviewed corpus (APPROVED papers + their
extracted questions). No endpoint invents data; an empty selection returns an
explanatory empty result. Search outputs are deterministic for a fixed corpus
and query.
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.analytics.repetition import (
    corpus_documents,
    load_corpus,
    pair_matrix,
    repeat_groups,
    topic_coverage,
    year_comparison,
)
from app.ai.rag.grounded import ask_grounded, historical_summary
from app.ai.repetition.detector import classify_pair
from app.ai.retrieval.hybrid import HybridIndex
from app.ai.retrieval.lexical import BM25Index
from app.ai.retrieval.semantic import SemanticIndex
from app.ai.schemas.api import AskRequest, SummaryRequest
from app.core.database import get_db

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/ai", tags=["ai"])

REPORT_DIR = Path("reports/ai")
VALID_STRATEGIES = {"keyword", "semantic", "hybrid"}


def _empty_corpus(subject: Optional[str], semester: Optional[str]) -> dict:
    return {
        "empty": True,
        "coverage_note": (
            "No reviewed questions are available for this selection. "
            "Upload papers or choose another subject/semester."
        ),
        "filters": {"subject": subject, "semester": semester},
    }


def _source_ids(corpus) -> dict:
    return {
        q.question_id: {
            "question_id": q.question_id,
            "id": q.db_id,
            "paper_id": q.paper_id,
            "paper_title": q.paper_title,
            "year": q.year,
            "page": None,
        }
        for q in corpus.questions
    }


@router.get("/questions/search")
async def search_questions(
    q: str = Query(..., min_length=2, max_length=300),
    subject: Optional[str] = Query(None),
    semester: Optional[str] = Query(None),
    k: int = Query(10, ge=1, le=50),
    strategy: str = Query("hybrid"),
    db: AsyncSession = Depends(get_db),
):
    """Ranked reviewed questions with source references.

    ``strategy`` is keyword (BM25), semantic (dense index) or hybrid (RRF).
    The response records the model actually used.
    """
    strategy = (strategy or "hybrid").lower()
    if strategy not in VALID_STRATEGIES:
        raise HTTPException(status_code=422, detail=f"strategy must be one of {sorted(VALID_STRATEGIES)}")

    started = time.perf_counter()
    corpus = await load_corpus(db, subject=subject, semester=semester)
    if corpus.empty:
        return {**_empty_corpus(subject, semester), "strategy": strategy, "results": [], "took_ms": 0}

    documents = corpus_documents(corpus)
    source = _source_ids(corpus)
    model_info = {}
    if strategy == "keyword":
        results = [r.to_dict() for r in BM25Index(documents).search(q, k)]
        model_info = {"model_id": BM25Index.model_id, "backend": "bm25"}
    elif strategy == "semantic":
        index = SemanticIndex(documents)
        info = index.info()
        results = index.search(q, k)
        model_info = {"model_id": info.model_id, "backend": info.backend,
                      "available": index.available, "embedding_dim": info.embedding_dim}
    else:
        index = HybridIndex(documents)
        info = index.semantic.info()
        results = index.search(q, k)
        model_info = {"model_id": f"rrf({BM25Index.model_id}+{info.model_id})",
                      "backend": f"bm25+{info.backend}",
                      "semantic_available": index.semantic.available}

    for row in results:
        meta = row.pop("meta", {}) or {}
        ref = source.get(row.get("question_id"), {})
        row["source"] = {
            "id": ref.get("id"),
            "paper_id": meta.get("paper_id", ref.get("paper_id")),
            "paper_title": meta.get("paper_title", ref.get("paper_title")),
            "year": meta.get("year", ref.get("year")),
            "page": meta.get("page"),
            "section": meta.get("section"),
            "marks": meta.get("marks"),
        }
        row["note"] = "Ranking score only; not a probability."

    return {
        "query": q,
        "strategy": strategy,
        "model": model_info,
        "results": results,
        "papers_searched": corpus.papers_total,
        "questions_searched": len(corpus.questions),
        "corpus_truncated": corpus.truncated,
        "coverage_note": "Based on available and verified question papers.",
        "took_ms": int((time.perf_counter() - started) * 1000),
    }


@router.get("/questions/{question_id}/similar")
async def similar_questions(
    question_id: int,
    limit: int = Query(8, ge=1, le=30),
    db: AsyncSession = Depends(get_db),
):
    """Related questions with relation labels, explanations and sources.

    Similar questions stay inside the source question's subject. Searching the
    whole library returned Computer Science questions under a Physics question.
    """
    from sqlalchemy import select as _select

    from app.models.paper import Paper
    from app.models.question import Question

    source = (await db.execute(
        _select(Question, Paper)
        .join(Paper, Question.paper_id == Paper.id)
        .where(Question.id == question_id)
    )).first()
    if source is None:
        raise HTTPException(status_code=404, detail="Question not found in the reviewed corpus")

    source_question, source_paper = source
    subject = (source_paper.subject or source_question.subject or "").strip()
    corpus = await load_corpus(db, subject=subject) if subject else await load_corpus(db)
    target = next((q for q in corpus.questions if q.db_id == question_id), None)
    if target is None:
        raise HTTPException(status_code=404, detail="Question not found in the reviewed corpus")

    documents = corpus_documents(corpus)
    semantic = SemanticIndex(documents)
    vectors = semantic._vectors
    index_of = {q.question_id: i for i, q in enumerate(corpus.questions)}
    target_index = index_of.get(target.question_id)

    candidates = []
    for question in corpus.questions:
        if question.question_id == target.question_id:
            continue
        cosine = None
        if vectors is not None and target_index is not None:
            other = index_of.get(question.question_id)
            if other is not None:
                cosine = float(vectors[target_index] @ vectors[other])
        verdict = classify_pair(
            target.text, question.text,
            topic_left=target.topic, topic_right=question.topic,
            embedding_cosine=cosine,
        )
        candidates.append((verdict, question))
    candidates.sort(key=lambda item: (
        item[0].label != "EXACT", item[0].label != "NEAR_DUPLICATE",
        -(item[0].embedding_cosine or 0.0), -item[0].char_similarity,
    ))

    return {
        "question": target.to_dict(),
        "model": semantic.info().__dict__,
        "results": [
            {
                **question.to_dict(),
                "relation": verdict.label,
                "match": verdict.to_dict(),
            }
            for verdict, question in candidates[:limit]
        ],
        "coverage_note": "Based on available and verified question papers.",
    }


@router.get("/repeats")
async def repeats(
    subject: Optional[str] = Query(None),
    semester: Optional[str] = Query(None),
    years: Optional[str] = Query(None, description="Comma-separated years"),
    min_papers: int = Query(2, ge=2, le=100),
    db: AsyncSession = Depends(get_db),
):
    """Most repeated question groups with distinct paper/year evidence."""
    year_list: Optional[List[int]] = None
    if years:
        try:
            year_list = [int(y) for y in years.split(",") if y.strip()]
        except ValueError:
            raise HTTPException(status_code=422, detail="years must be comma-separated integers")

    corpus = await load_corpus(db, subject=subject, semester=semester, years=year_list)
    if corpus.empty:
        return {**_empty_corpus(subject, semester), "groups": []}

    groups = [g for g in repeat_groups(corpus) if g["distinct_paper_count"] >= min_papers]
    return {
        "subject": subject,
        "semester": semester,
        "papers_analyzed": corpus.papers_total,
        "groups": groups,
        "group_count": len(groups),
        "relation_counts": pair_matrix(corpus),
        "coverage_note": (
            "Based on available and verified question papers. "
            "Historical frequency does not predict a future exam question."
        ),
        "corpus_truncated": corpus.truncated,
    }


@router.get("/topics/coverage")
async def topics_coverage(
    subject: Optional[str] = Query(None),
    semester: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """Observed topic counts, task distribution and coverage limits."""
    corpus = await load_corpus(db, subject=subject, semester=semester)
    if corpus.empty:
        return {**_empty_corpus(subject, semester), "topics": [], "question_tasks": []}
    return topic_coverage(corpus)


@router.post("/analysis/summary")
async def analysis_summary(body: SummaryRequest, db: AsyncSession = Depends(get_db)):
    """Structured historical summary plus optional two-year comparison."""
    corpus = await load_corpus(
        db,
        subject=body.subject,
        semester=body.semester,
        years=body.years,
        paper_ids=body.paper_ids,
    )
    if corpus.empty:
        return {
            **_empty_corpus(body.subject, body.semester),
            "answer_status": "insufficient_evidence",
            "summary": "No reviewed questions are available for this selection.",
            "source_refs": [],
            "limitations": [],
        }

    documents = corpus_documents(corpus)
    payload = historical_summary(documents, corpus.papers_total, subject=body.subject)
    payload["paper_count"] = corpus.papers_total
    payload["question_count"] = len(corpus.questions)
    payload["observed_years"] = sorted({q.year for q in corpus.questions if q.year is not None})
    payload["repeat_groups"] = len(repeat_groups(corpus))
    if body.year_a and body.year_b:
        payload["year_comparison"] = year_comparison(corpus, body.year_a, body.year_b)
    return payload


@router.post("/ask")
async def ask(body: AskRequest, db: AsyncSession = Depends(get_db)):
    """Source-grounded extractive answer, or an explicit abstention."""
    corpus = await load_corpus(
        db,
        subject=body.subject,
        semester=body.semester,
        years=body.years,
        paper_ids=body.paper_ids,
    )
    if corpus.empty:
        return {
            "answer_status": "insufficient_evidence",
            "summary": "No reviewed questions are available for this selection.",
            "supporting_question_ids": [],
            "source_refs": [],
            "limitations": ["The selected corpus is empty."],
        }
    answer = ask_grounded(
        corpus_documents(corpus), body.question, papers_analyzed=corpus.papers_total
    )
    payload = answer.to_dict()
    # Citation validity: every id must exist in the retrieval set.
    ids = {q.question_id for q in corpus.questions}
    payload["source_refs"] = [ref for ref in payload["source_refs"] if ref["question_id"] in ids]
    payload["supporting_question_ids"] = [
        qid for qid in payload["supporting_question_ids"] if qid in ids
    ]
    return payload


@router.get("/evaluation/latest")
async def evaluation_latest():
    """Latest recorded benchmark report (or an honest not-run response)."""
    path = REPORT_DIR / "latest.json"
    if not path.exists():
        return {
            "status": "not_run",
            "command": "python -m app.ai.evaluation.run_benchmarks",
            "message": "No benchmark report has been recorded in this deployment.",
        }
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=500, detail=f"Could not read the benchmark report: {type(exc).__name__}")
    payload["status"] = "available"
    return payload


@router.get("/corpus/coverage")
async def corpus_coverage(
    subject: Optional[str] = Query(None),
    semester: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """Visible corpus limits for the AI page header."""
    corpus = await load_corpus(db, subject=subject, semester=semester)
    return {
        "papers": corpus.papers_total,
        "questions": len(corpus.questions),
        "observed_years": sorted({q.year for q in corpus.questions if q.year is not None}),
        "subjects": sorted({q.subject for q in corpus.questions if q.subject}),
        "corpus_truncated": corpus.truncated,
        "note": "AI answers and counts use only these reviewed papers.",
    }
