"""Approval → indexing → dynamic guided exam plan, with no AI provider."""
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker
from app.models.paper import Paper, PaperStatus, ExamType, ProcessingStatus
from app.models.question import Question
from app.services.approved_index import index_approved_paper, index_missing_approved
from app.utils.ai import ai_service

RAW = """PART A
1. Explain normalization in DBMS. (4 marks)
2. Define primary key with example. (4 marks)
PART B
3. Explain ACID properties of transactions with examples. (8 marks)
4. Discuss the advantages of database management systems. (8 marks)
"""


@pytest.fixture(autouse=True)
def no_provider(monkeypatch):
    monkeypatch.setattr(ai_service, "gemini_client", None)
    monkeypatch.setattr(ai_service, "openai_client", None)


async def turn(client, text, state=None, mode="auto", stream=False):
    r = await client.post("/api/v1/chat/simple", json={"prompt":text,"study_query":text,"study_mode":mode,"study_state":state})
    assert r.status_code == 200, r.text
    data = r.json()
    return data["response"], data["study_state"]


@pytest.fixture
async def catalog(db_session, sample_paper, sample_question, test_user, tenant):
    sample_paper.stream = "BCA"
    sample_paper.specialization = "General"
    sample_paper.semester = "sem6"
    sample_question.section = "Part A"
    sample_question.topic = "Normalization"
    second = Paper(title="Accounting Final Exam 2023", subject="Accounting", university=sample_paper.university,
                   stream="BCA", specialization="General", semester="sem6", year=2023, exam_type=ExamType.FINAL,
                   status=PaperStatus.APPROVED, processing_status=ProcessingStatus.COMPLETED,
                   tenant_id=tenant.id, uploader_id=test_user.id)
    pending = Paper(title="New DBMS Exam 2025", subject=sample_paper.subject, university=sample_paper.university,
                   stream="BCA", specialization="General", semester="sem6", year=2025, exam_type=ExamType.FINAL,
                   status=PaperStatus.PENDING, processing_status=ProcessingStatus.COMPLETED,
                   tenant_id=tenant.id, uploader_id=test_user.id, extracted_text=RAW)
    db_session.add_all([second,pending])
    await db_session.flush()
    db_session.add(Question(paper_id=second.id, question_number="Q1", question_text="Prepare the trial balance.",
        original_question_text="Prepare the trial balance.", normalized_question_text="prepare the trial balance",
        section="Part B", marks=8, subject=second.subject, topic="Trial balance"))
    await db_session.commit()
    return pending.id


@pytest.mark.asyncio
async def test_guided_stream_semester_all_subjects_and_model_paper(client, catalog):
    text, state = await turn(client, "Plan my exam")
    assert "Which stream" in text and "BCA" in state["guide_options"]
    text, state = await turn(client, "BCA", state)
    assert "Which semester" in text and state["guide_options"] == ["Semester 6"]
    text, state = await turn(client, "Semester 6", state)
    assert "Accounting" in text and "Database Management Systems" in text
    assert "Section A" in text and "Section B" in text and "not an official or guaranteed prediction" in text
    assert "2025" not in text
    text, state = await turn(client, "Accounting", state)
    assert "Prepare the trial balance" in text and "model paper / important questions" in text
    assert state["subject"] == "Accounting"
    assert "Database Management Systems" not in text


@pytest.mark.asyncio
async def test_pending_paper_indexes_only_after_approval_and_plan_updates(client, db_session, db_engine, catalog):
    factory = async_sessionmaker(db_engine, expire_on_commit=False)
    assert await index_approved_paper(catalog, raw_text=RAW, session_factory=factory) == 0
    paper = await db_session.get(Paper, catalog)
    assert not (await db_session.execute(select(Question.id).where(Question.paper_id==catalog))).scalars().all()
    paper.status = PaperStatus.APPROVED
    await db_session.commit()
    count = await index_approved_paper(catalog, raw_text=RAW, session_factory=factory)
    assert count >= 3
    assert await index_approved_paper(catalog, raw_text=RAW, session_factory=factory) == 0
    found = (await db_session.execute(select(Question).where(Question.paper_id==catalog))).scalars().all()
    assert len(found) == count
    text, state = await turn(client, "Model paper for BCA semester 6 Database Management Systems")
    assert "2025" in text and "Section A" in text and "Section B" in text
    assert "2/2 papers" in text
    search, _ = await turn(client, "Search ACID 2025")
    assert "ACID" in search and f"/paper/{catalog}" in search


@pytest.mark.asyncio
async def test_index_recovery_sweep_and_hindi_guided_prompt(db_session, db_engine, client, catalog):
    factory = async_sessionmaker(db_engine, expire_on_commit=False)
    paper = await db_session.get(Paper, catalog)
    paper.status = PaperStatus.APPROVED
    await db_session.commit()
    await index_missing_approved(session_factory=factory)
    assert (await db_session.execute(select(Question.id).where(Question.paper_id==catalog))).scalars().all()
    text, state = await turn(client, "मुझे परीक्षा की तैयारी करनी है")
    assert "स्ट्रीम" in text and state["language"] == "hi"


@pytest.mark.asyncio
async def test_source_question_answer_uses_actual_teacher_answer(client, sample_question, db_session):
    sample_question.answer_type = "text"
    sample_question.answer_text = "The reference answer is normalization."
    await db_session.commit()
    text, _ = await turn(client, f"Explain question ID {sample_question.id}")
    assert "Teacher-provided answer" in text
    assert "The reference answer is normalization." in text


@pytest.mark.asyncio
async def test_plan_lets_students_select_unspecified_specialization(client, catalog, db_session, sample_paper):
    sample_paper.specialization = None
    await db_session.commit()
    _, state = await turn(client, "Plan my exam for BCA")
    assert "Unspecified" in state["guide_options"] and "All specializations" in state["guide_options"]
    _, state = await turn(client, "All specializations", state)
    text, _ = await turn(client, "Semester 6", state)
    assert "Accounting" in text and "Database Management Systems" in text
