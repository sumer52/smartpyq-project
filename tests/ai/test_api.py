"""Integration tests for /api/v1/ai endpoints."""

import pytest

from app.models.paper import ExamType, Paper, PaperStatus, ProcessingStatus
from app.models.question import Question
from app.services.question_extractor import guess_topic


async def _add_question(db, paper, number, text, marks=10):
    question = Question(
        paper_id=paper.id,
        question_number=number,
        question_text=text,
        original_question_text=text,
        normalized_question_text=text.lower(),
        marks=marks,
        subject=paper.subject,
        topic=guess_topic(text),
    )
    db.add(question)
    return question


@pytest.mark.asyncio
async def test_ai_search_repeats_topics_and_ask(client, db_session, sample_paper, test_user, tenant):
    await _add_question(db_session, sample_paper, "1", "Explain normalization in DBMS.")
    await _add_question(db_session, sample_paper, "2", "Define a binary search tree.")

    second = Paper(
        title="DBMS Final Exam 2023",
        subject="Database Management Systems",
        university="Test University",
        stream="bca",
        specialization="General",
        year=2023,
        semester="6",
        exam_type=ExamType.FINAL,
        status=PaperStatus.APPROVED,
        processing_status=ProcessingStatus.COMPLETED,
        tenant_id=tenant.id,
        uploader_id=test_user.id,
        tags=["dbms"],
    )
    db_session.add(second)
    await db_session.commit()
    await db_session.refresh(second)
    await _add_question(db_session, second, "1", "Explain normalization in DBMS.")
    await _add_question(db_session, second, "2", "Differentiate x^2.")
    await _add_question(db_session, second, "3", "Integrate x^2.")
    await db_session.commit()

    # Keyword search
    response = await client.get("/api/v1/ai/questions/search", params={"q": "normalization DBMS"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["results"]
    assert payload["model"]["model_id"]

    # Repeat groups across two papers
    response = await client.get("/api/v1/ai/repeats", params={"subject": "Database"})
    assert response.status_code == 200
    repeats = response.json()
    assert repeats["groups"]
    group = repeats["groups"][0]
    assert group["distinct_paper_count"] >= 2
    assert group["occurrence_count"] >= 2
    assert "Based on available" in group["coverage_note"]

    # Topic coverage
    response = await client.get("/api/v1/ai/topics/coverage", params={"subject": "Database"})
    assert response.status_code == 200
    assert response.json()["total_questions"] >= 4

    # Historical summary
    response = await client.post("/api/v1/ai/analysis/summary",
                                 json={"subject": "Database"})
    assert response.status_code == 200
    summary = response.json()
    assert summary["question_count"] >= 4
    assert summary["source_refs"]

    # Grounded abstention for an out-of-corpus question
    response = await client.post("/api/v1/ai/ask",
                                 json={"question": "Explain photosynthesis in plants."})
    assert response.status_code == 200
    assert response.json()["answer_status"] == "insufficient_evidence"


@pytest.mark.asyncio
async def test_ai_endpoints_return_explicit_empty_state(client):
    response = await client.get("/api/v1/ai/repeats", params={"subject": "No Such Subject"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["empty"] is True
    assert payload["groups"] == []
    assert "No reviewed questions" in payload["coverage_note"]

    response = await client.post("/api/v1/ai/ask", json={"question": "What is a binary tree?"})
    assert response.status_code == 200
    assert response.json()["answer_status"] == "insufficient_evidence"


@pytest.mark.asyncio
async def test_similar_questions_stay_in_the_same_subject(
    client, db_session, sample_paper, test_user, tenant
):
    """A maths/DBMS question must not return another subject's questions."""
    dbms_question = await _add_question(db_session, sample_paper, "1", "Define normalization in DBMS.")
    await db_session.commit()

    physics = Paper(
        title="Physics Final Exam 2024",
        subject="Physics",
        university="Test University",
        stream="bsc",
        specialization="MPC",
        year=2024,
        semester="6",
        exam_type=ExamType.FINAL,
        status=PaperStatus.APPROVED,
        processing_status=ProcessingStatus.COMPLETED,
        tenant_id=tenant.id,
        uploader_id=test_user.id,
        tags=["physics"],
    )
    db_session.add(physics)
    await db_session.commit()
    await db_session.refresh(physics)
    # Identical text on purpose: without a subject filter it would match.
    await _add_question(db_session, physics, "1", "Define normalization in DBMS.")
    await _add_question(db_session, physics, "2", "State Newton's second law.")
    await db_session.commit()

    response = await client.get(f"/api/v1/ai/questions/{dbms_question.id}/similar")
    assert response.status_code == 200
    payload = response.json()
    assert payload["question"]["subject"] == "Database Management Systems"
    assert all(item["subject"] == "Database Management Systems" for item in payload["results"])
    assert "newton" not in response.text.lower()


@pytest.mark.asyncio
async def test_ai_search_rejects_unknown_strategy(client):
    response = await client.get("/api/v1/ai/questions/search",
                                params={"q": "normalization", "strategy": "magic"})
    assert response.status_code == 422
