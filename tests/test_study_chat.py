"""End-to-end grounded study tools: identical service for both chat surfaces."""
import json

import pytest
from sqlalchemy import select, func
from app.models.paper import Paper, PaperStatus, ExamType, ProcessingStatus
from app.models.question import Question, QuestionGroupMember
from app.models.chat import ChatSession, ChatMessage
from app.utils.ai import ai_service


@pytest.fixture(autouse=True)
def no_provider(monkeypatch):
    monkeypatch.setattr(ai_service, "gemini_client", None)
    monkeypatch.setattr(ai_service, "openai_client", None)


@pytest.fixture
async def study_data(db_session, sample_paper, sample_question, test_user, tenant, sample_question_group):
    # An approved repeat and a rejected lookalike must not be confused.
    sample_question.topic = "Normalization"
    sample_question.answer_type = "text"
    sample_question.answer_text = "Normalization reduces redundancy and improves data integrity."
    two = Paper(title="DBMS Final Exam 2023", subject=sample_paper.subject, university=sample_paper.university,
                stream="bca", specialization="General", semester="6", year=2023, exam_type=ExamType.FINAL,
                status=PaperStatus.APPROVED, processing_status=ProcessingStatus.COMPLETED, tenant_id=tenant.id,
                uploader_id=test_user.id)
    private = Paper(title="PRIVATE DBMS exam 2022", subject=sample_paper.subject, university=sample_paper.university,
                    stream="bca", semester="6", year=2022, exam_type=ExamType.FINAL,
                    status=PaperStatus.PENDING, processing_status=ProcessingStatus.COMPLETED, tenant_id=tenant.id,
                    uploader_id=test_user.id)
    db_session.add_all([two, private])
    await db_session.flush()
    for paper in [two, private]:
        q = Question(paper_id=paper.id, question_number="Q1", question_text=sample_question.question_text,
                     original_question_text=sample_question.question_text,
                     normalized_question_text=sample_question.normalized_question_text,
                     section="Part A", marks=10, subject=sample_paper.subject, topic="Normalization",
                     answer_type="text", answer_text="PRIVATE ANSWER" if paper == private else "Compare normal forms.")
        db_session.add(q)
        await db_session.flush()
        db_session.add(QuestionGroupMember(group_id=sample_question_group.id, question_id=q.id,
                                          similarity_score=1.0, is_exact_match=True))
    await db_session.commit()
    return sample_paper.id, two.id, private.id


async def ask(client, query, state=None, mode="auto", stream=False):
    response = await client.post("/api/v1/chat/ask" if stream else "/api/v1/chat/simple", json={
        "message" if stream else "prompt": query, "study_query": query,
        "study_mode": mode, "study_state": state
    })
    assert response.status_code == 200, response.text
    if not stream:
        data = response.json()
        return data["response"], data["study_state"]
    frames = [json.loads(line[5:].strip()) for line in response.text.splitlines() if line.startswith("data:")]
    assert frames[-1]["type"] == "done", frames
    return "".join(f["content"] for f in frames if f["type"] == "content"), frames[-1].get("study_state")


@pytest.mark.asyncio
async def test_analysis_identical_dashboard_evidence(client, study_data, db_session):
    text, state = await ask(client, "Most repeated questions in DBMS sem 6")
    assert state["mode"] == "analysis"
    assert set(state["paper_ids"]) == set(study_data[:2])
    assert "2 occurrences across 2/2 papers" in text
    assert "2023, 2024" in text and "Marks distribution" in text and "Topic priority" in text
    assert "2022" not in text and "PRIVATE" not in text
    stream_text, stream_state = await ask(client, "Most repeated questions in DBMS sem 6", stream=True)
    assert stream_text == text and stream_state == state
    assert (await db_session.execute(select(func.count()).select_from(ChatSession))).scalar() == 0
    assert (await db_session.execute(select(func.count()).select_from(ChatMessage))).scalar() == 0


@pytest.mark.asyncio
async def test_search_same_source_and_transition_into_analysis(client, study_data):
    text, state = await ask(client, "Find DBMS papers 2023")
    assert state["mode"] == "search" and state["paper_ids"] == [study_data[1]]
    assert "DBMS Final Exam 2023" in text and "2024" not in text and "PRIVATE" not in text
    assert f"/paper/{study_data[1]}" in text
    analysis, analysis_state = await ask(client, "Show exam pattern", state)
    assert analysis_state["paper_ids"] == [study_data[1]]
    assert "1 approved paper" in analysis and "Upload multiple" in analysis
    # Newly specified semester and years filter before ranking.
    empty, empty_state = await ask(client, "Search DBMS 2022", mode="search")
    assert "No matching approved" in empty and empty_state["paper_ids"] == []


@pytest.mark.asyncio
async def test_practice_reveal_next_stop(client, study_data, sample_question):
    text, state = await ask(client, "Practice DBMS questions")
    assert state["practice_id"] == f"db:{sample_question.id}"
    assert "Normalization reduces redundancy" not in text
    assert "Source paper" in text
    answer, active = await ask(client, "Show answer", state, stream=True)
    assert "Teacher-provided answer" in answer and sample_question.answer_text in answer
    next_text, next_state = await ask(client, "Next question", active)
    assert next_state["practice_id"] != state["practice_id"]
    assert state["practice_id"] in next_state["seen"] and "Practice question 2" in next_text
    stop, stop_state = await ask(client, "Stop practice", next_state)
    assert stop_state is None and "Practice ended" in stop


@pytest.mark.asyncio
async def test_strict_filters_and_pending_paper_protection(client, study_data):
    text, _ = await ask(client, f"Analyze paper IDs {study_data[0]}, {study_data[2]}")
    assert "unavailable" in text and "PRIVATE" not in text
    text, state = await ask(client, "Practice DBMS semester 1", mode="practice")
    assert "No practice questions" in text and not state["practice_id"]


@pytest.mark.asyncio
async def test_clarification_and_local_bank(client):
    text, state = await ask(client, "Analyze PYQ")
    assert state["awaiting_selection"] and "Choose a subject" in text
    response, practice = await ask(client, "Practice RDBMS")
    assert "Built-in practice bank (not a verified PYQ)" in response
    answer, _ = await ask(client, "Show answer", practice)
    assert "Built-in practice reference answer" in answer


@pytest.mark.asyncio
async def test_explicit_full_analysis_uses_existing_pipeline(client, study_data):
    text, state = await ask(client, f"Analyze paper IDs {study_data[0]}, {study_data[1]}")
    assert "2 occurrences across 2/2 papers" in text
    assert len(state["paper_ids"]) == 2


@pytest.mark.asyncio
async def test_conversation_context_does_not_override_current_intent(client, study_data):
    response = await client.post("/api/v1/chat/simple", json={
        "prompt": "Earlier context: explain Python. New question: search DBMS",
        "study_query": "Search DBMS", "study_mode": "auto",
    })
    assert response.status_code == 200
    assert "Search results" in response.json()["response"]


@pytest.mark.asyncio
async def test_doubt_mode_exact_arithmetic_still_available(client):
    response = await client.post("/api/v1/chat/simple", json={
        "prompt": "calculate 1/3 + 1/6", "study_query": "calculate 1/3 + 1/6", "study_mode": "doubt"
    })
    assert response.status_code == 200
    assert "1/2" in response.json()["response"]


@pytest.mark.asyncio
async def test_practice_progress_and_similarity(client, study_data, sample_question):
    _, state = await ask(client, "Practice DBMS questions")
    _, state = await ask(client, "Show answer", state)
    text, state = await ask(client, "Reviewed", state)
    assert len(state["reviewed"]) == 1 and state["last_attempt_status"] == "reviewed"
    assert "1 reviewed" in text
    stop, _ = await ask(client, "Stop practice", state)
    assert "1 reviewed" in stop
    similarity, _ = await ask(client, f"Similar questions to question ID {sample_question.id}")
    assert "Exact repeat" in similarity and "PRIVATE" not in similarity


@pytest.mark.asyncio
async def test_analysis_followup_targets_requested_metric(client, study_data):
    _, state = await ask(client, "Most repeated questions in DBMS sem 6")
    marks, _ = await ask(client, "Show marks weightage", state)
    assert "Marks distribution" in marks and "Marks by topic" in marks
    assert "Most repeated questions" not in marks


@pytest.mark.asyncio
async def test_demo_paper_is_not_presented_as_original_pyq(client, study_data, db_session):
    paper = await db_session.get(Paper, study_data[0])
    paper.tags = ["demo", "pyq"]
    await db_session.commit()
    search, _ = await ask(client, "Find DBMS papers 2024")
    assert "demo/sample, not an original PYQ" in search
    analysis, _ = await ask(client, f"Analyze paper IDs {paper.id}")
    assert "Demo-data warning" in analysis and "not evidence of real university exams" in analysis
    practice, _ = await ask(client, "Practice DBMS 2024")
    assert "Demo/sample paper" in practice
