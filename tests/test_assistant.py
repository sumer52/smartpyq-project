"""Tests for the SmartPYQ AI Study Assistant (/api/v1/assistant).

Contract:
- Context parsing is deterministic and merges prior context with new text.
- Empty/oversized messages are rejected with 422.
- The stream always frames JSON events; with no AI provider it still returns
  the real library results and an honest notice (no stack traces).
- The report endpoint returns a real PDF (application/pdf, %PDF header).
"""

import json

import pytest

from app.routers.assistant import (
    merge_context,
    parse_count,
    parse_marks,
    parse_semester,
    parse_stream,
    parse_year,
    AssistantContext,
)


def parse_sse_frames(raw_text):
    frames = []
    for frame in raw_text.split("\n\n"):
        for line in frame.split("\n"):
            if line.startswith("data:"):
                frames.append(json.loads(line[5:].strip()))
    return frames


def test_parse_semester_forms():
    assert parse_semester("papers for Semester 3") == "sem3"
    assert parse_semester("sem 5 papers") == "sem5"
    assert parse_semester("2nd semester notes") == "sem2"
    assert parse_semester("no semester here") is None


def test_parse_year_stream_marks_count():
    assert parse_year("the 2025 maths paper") == 2025
    assert parse_stream("give me B.Com papers") == "B.Com"
    assert parse_stream("bsc computer science") == "B.Sc"
    assert parse_marks("give me 8-mark answers") == 8
    assert parse_marks("4 marks each") == 4
    assert parse_count("give me 75 important questions") == 75


def test_merge_context_keeps_prior_and_applies_new_semester():
    provided = AssistantContext(subject="Physics", semester="sem6", year=2025)
    merged = merge_context("same report for semester 4", provided, ["Physics", "Botany"])
    assert merged["subject"] == "Physics"
    assert merged["semester"] == "sem4"
    assert merged["year"] == 2025


def test_merge_context_matches_only_real_subjects():
    provided = AssistantContext()
    merged = merge_context("Botany paper 2024", provided, ["Physics", "Botany"])
    assert merged["subject"] == "Botany"
    assert merged["year"] == 2024

    # A subject the library does not have is kept, not dropped.
    merged_missing = merge_context("Astrology paper", AssistantContext(), ["Physics"])
    assert merged_missing["subject"] == "Astrology"


def test_any_subject_name_is_read():
    """Any subject must be read, not only the ones listed in the app."""
    assert merge_context("Cost Accounting paper 2024", AssistantContext(), [])["subject"] == "Cost Accounting"
    assert merge_context("Microbiology sem 4 important questions", AssistantContext(), [])["subject"] == "Microbiology"
    assert merge_context("I am asking about Machine Learning", AssistantContext(), [])["subject"] == "Machine Learning"
    assert merge_context("subject is Organic Chemistry", AssistantContext(), [])["subject"] == "Organic Chemistry"


def test_subject_phrase_without_a_subject_is_none():
    assert merge_context("show me previous year papers", AssistantContext(), [])["subject"] is None
    assert merge_context("give me question papers for semester 4", AssistantContext(), [])["subject"] is None


def test_merge_context_keeps_subject_missing_from_library():
    """A maths question must stay about maths, not fall back to every subject."""
    merged = merge_context(
        "I am asking Mathematics sem6 important questions",
        AssistantContext(),
        ["Computer Science", "Physics"],
    )
    assert merged["subject"] == "Mathematics"
    assert merged["semester"] == "sem6"

    assert merge_context("maths paper", AssistantContext(), [])["subject"] == "Mathematics"


@pytest.mark.asyncio
async def test_assistant_rejects_empty_and_oversized(client):
    assert (await client.post("/api/v1/assistant/stream", json={"message": ""})).status_code == 422
    big = {"message": "x" * 4001}
    assert (await client.post("/api/v1/assistant/stream", json=big)).status_code == 422


@pytest.mark.asyncio
async def test_assistant_stream_without_ai_returns_real_frames(client, monkeypatch):
    from app.utils.ai import ai_service

    monkeypatch.setattr(ai_service, "gemini_client", None)
    monkeypatch.setattr(ai_service, "openai_client", None)
    monkeypatch.setattr(ai_service, "openrouter_client", None)

    response = await client.post(
        "/api/v1/assistant/stream",
        json={"message": "Show me Physics papers for semester 6"},
    )
    assert response.status_code == 200
    frames = parse_sse_frames(response.text)
    types = [f.get("type") for f in frames]
    assert "context" in types
    assert "papers" in types
    assert "done" in types
    # Honest fallback, no provider internals.
    raw = response.text.lower()
    assert "traceback" not in raw
    assert "gemini" not in raw
    assert "api_key" not in raw


@pytest.mark.asyncio
async def test_assistant_papers_endpoint(client):
    response = await client.get("/api/v1/assistant/papers", params={"subject": "Physics"})
    assert response.status_code == 200
    body = response.json()
    assert "papers" in body
    assert isinstance(body["papers"], list)


@pytest.mark.asyncio
async def test_answers_requires_questions(client):
    assert (await client.post("/api/v1/assistant/answers", json={"questions": []})).status_code == 422
    too_many = {"questions": [{"question": f"q{i}"} for i in range(101)]}
    assert (await client.post("/api/v1/assistant/answers", json=too_many)).status_code == 422


@pytest.mark.asyncio
async def test_answers_without_ai_is_honest(client, monkeypatch):
    from app.utils.ai import ai_service

    monkeypatch.setattr(ai_service, "gemini_client", None)
    monkeypatch.setattr(ai_service, "openai_client", None)
    monkeypatch.setattr(ai_service, "openrouter_client", None)
    response = await client.post(
        "/api/v1/assistant/answers",
        json={"questions": [{"question": "What is DBMS?", "marks": 4}]},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["available"] is False
    assert body["answers"] == []
    assert "not configured" in body["message"].lower()


@pytest.mark.asyncio
async def test_answers_uses_marks_aware_prompt(client, monkeypatch):
    from types import SimpleNamespace
    from app.utils.ai import ai_service

    captured = {}

    async def fake_completion(messages, **kwargs):
        captured["prompt"] = messages[-1].content
        return SimpleNamespace(content="A complete answer.", tokens_used=10)

    monkeypatch.setattr(ai_service, "gemini_client", object())
    monkeypatch.setattr(ai_service, "chat_completion", fake_completion)

    response = await client.post(
        "/api/v1/assistant/answers",
        json={"questions": [{"question": "Explain normalization.", "marks": 4}]},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["available"] is True
    assert body["answers"][0]["answer"] == "A complete answer."
    assert "one A4 page" in captured["prompt"]


@pytest.mark.asyncio
async def test_assistant_report_returns_pdf(client):
    response = await client.post(
        "/api/v1/assistant/report",
        json={
            "title": "Physics Study Report",
            "context": {"subject": "Physics", "semester": "sem6", "year": 2025},
            "questions": [
                {"question": "Explain Newton's second law.", "answer": "Force equals mass times acceleration.", "marks": 4}
            ],
            "notes": ["Study help, not an official answer key."],
        },
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/pdf")
    assert response.content[:4] == b"%PDF"


@pytest.mark.asyncio
async def test_math_question_does_not_use_other_subjects(
    client, sample_paper, sample_question, monkeypatch
):
    """A maths request must not return papers or analysis from another subject."""
    from app.utils.ai import ai_service

    monkeypatch.setattr(ai_service, "gemini_client", None)
    monkeypatch.setattr(ai_service, "openai_client", None)
    monkeypatch.setattr(ai_service, "openrouter_client", None)

    response = await client.post(
        "/api/v1/assistant/stream",
        json={"message": "I am asking Mathematics sem6 important questions"},
    )
    assert response.status_code == 200
    frames = parse_sse_frames(response.text)

    context = next(f for f in frames if f["type"] == "context")["context"]
    assert context["subject"] == "Mathematics"

    papers = next((f for f in frames if f["type"] == "papers"), {"papers": []})
    assert papers["papers"] == []

    analysis = next(f for f in frames if f["type"] == "analysis")["analysis"]
    assert analysis["papers_analyzed"] == 0
    assert analysis["groups"] == []
    # The only paper in the library is DBMS; none of it may appear.
    assert "normalization" not in response.text.lower()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "message, expected",
    [
        ("Cost Accounting sem6 important questions", "Cost Accounting"),
        ("Microbiology previous year papers", "Microbiology"),
        ("subject is Organic Chemistry", "Organic Chemistry"),
    ],
)
async def test_any_subject_stays_isolated(
    client, sample_paper, sample_question, monkeypatch, message, expected
):
    """A subject the library does not have must not use another subject's data."""
    from app.utils.ai import ai_service

    monkeypatch.setattr(ai_service, "gemini_client", None)
    monkeypatch.setattr(ai_service, "openai_client", None)
    monkeypatch.setattr(ai_service, "openrouter_client", None)

    response = await client.post("/api/v1/assistant/stream", json={"message": message})
    assert response.status_code == 200
    frames = parse_sse_frames(response.text)

    context = next(f for f in frames if f["type"] == "context")["context"]
    assert context["subject"] == expected
    assert next((f for f in frames if f["type"] == "papers"), {"papers": []})["papers"] == []

    analysis = next((f for f in frames if f["type"] == "analysis"), {"analysis": {"papers_analyzed": 0}})
    assert analysis["analysis"]["papers_analyzed"] == 0
    assert "normalization" not in response.text.lower()


@pytest.mark.asyncio
async def test_report_writes_missing_answers(client, monkeypatch):
    """A study PDF must contain answers even if the student skipped that step."""
    from types import SimpleNamespace
    from app.utils.ai import ai_service

    async def fake_completion(messages, **kwargs):
        return SimpleNamespace(content="Written answer for the PDF.", tokens_used=5)

    monkeypatch.setattr(ai_service, "gemini_client", object())
    monkeypatch.setattr(ai_service, "chat_completion", fake_completion)

    response = await client.post(
        "/api/v1/assistant/report",
        json={
            "title": "Maths Study Report",
            "context": {"subject": "Mathematics", "semester": "sem6"},
            "questions": [{"question": "State the binomial theorem.", "answer": "", "marks": 2}],
        },
    )
    assert response.status_code == 200
    assert response.content[:4] == b"%PDF"

    import fitz

    text = "".join(page.get_text() for page in fitz.open(stream=response.content, filetype="pdf"))
    assert "Written answer for the PDF." in text
    assert "Answer not generated" not in text


def test_clean_answer_text_removes_markdown_and_latex():
    from app.services.study_report import clean_answer_text

    raw = r"**Bold** answer with \(x^2\) and \frac{1}{2}, plus `code` and $y$."
    cleaned = clean_answer_text(raw)
    assert "**" not in cleaned
    assert r"\(" not in cleaned
    assert r"\)" not in cleaned
    assert r"\frac" not in cleaned
    assert "`" not in cleaned
    assert "$" not in cleaned
    assert "Bold" in cleaned
    assert "x^2" in cleaned
    assert "(1)/(2)" in cleaned
    assert "code" in cleaned


@pytest.mark.asyncio
async def test_assistant_report_cleans_answer_text(client):
    response = await client.post(
        "/api/v1/assistant/report",
        json={
            "title": "Cleaning Test",
            "context": {"subject": "Physics", "semester": "sem6"},
            "questions": [
                {
                    "question": "Explain Newton's second law.",
                    "answer": r"**Force** equals mass times acceleration: \(F = ma\) and \frac{1}{2}mv^2.",
                    "marks": 4,
                }
            ],
        },
    )
    assert response.status_code == 200
    assert response.content[:4] == b"%PDF"

    import fitz

    text = "".join(page.get_text() for page in fitz.open(stream=response.content, filetype="pdf"))
    assert "Force" in text
    assert "**" not in text
    assert r"\(" not in text
    assert r"\)" not in text
    assert r"\frac" not in text


def test_question_number_is_not_a_count():
    from app.routers.assistant import parse_question_number

    assert parse_question_number("Answer question 75") == 75
    assert parse_question_number("explain q. 12") == 12
    assert parse_question_number("give me 75 questions") is None
    assert parse_count("give me 75 questions") == 75
    merged = merge_context("Answer question 75", AssistantContext(), ["Physics"])
    assert merged["question_number"] == 75
    assert merged["count"] is None


def test_verify_answer_flags_missing_subpart_and_short_text():
    from app.services.study_report import verify_answer

    ok = verify_answer(
        "Define DBMS and list two advantages.",
        "A DBMS is software that stores and manages data. Advantages include security and backup.",
        2,
    )
    assert ok["ok"] is True

    bad = verify_answer("Explain (a) ACID and (b) normalization.", "ACID means atomicity.", 8)
    assert bad["ok"] is False
    assert any("sub-question" in flag for flag in bad["flags"])
    assert any("short" in flag for flag in bad["flags"])


@pytest.mark.asyncio
async def test_report_modes_questions_and_analysis(client):
    import fitz

    payload = {
        "title": "Mode Test",
        "context": {"subject": "Computer Science", "semester": "sem5"},
        "questions": [
            {"question": "Define DBMS.", "answer": "SECRET ANSWER TEXT", "marks": 2, "section": "Part A"},
            {"question": "Explain ACID.", "answer": "SECRET ANSWER TEXT", "marks": 8, "section": "Part B"},
        ],
        "notes": ["Historical frequency does not predict a future question."],
    }

    questions_only = await client.post("/api/v1/assistant/report", json={**payload, "mode": "questions"})
    assert questions_only.status_code == 200
    text = "".join(page.get_text() for page in fitz.open(stream=questions_only.content, filetype="pdf"))
    assert "SmartPYQ" in text
    assert "Define DBMS." in text
    assert "SECRET ANSWER TEXT" not in text

    analysis = await client.post("/api/v1/assistant/report", json={**payload, "mode": "analysis"})
    assert analysis.status_code == 200
    text = "".join(page.get_text() for page in fitz.open(stream=analysis.content, filetype="pdf"))
    assert "Previous-year analysis" in text
    assert "Historical frequency" in text
    assert "SECRET ANSWER TEXT" not in text


@pytest.mark.asyncio
async def test_report_section_filter(client):
    import fitz

    response = await client.post(
        "/api/v1/assistant/report",
        json={
            "title": "Section Test",
            "context": {"subject": "Computer Science"},
            "questions": [
                {"question": "Part A question.", "answer": "A", "marks": 2, "section": "Part A"},
                {"question": "Part B question.", "answer": "B", "marks": 8, "section": "Part B"},
            ],
            "mode": "questions",
            "sections": ["Part B"],
        },
    )
    assert response.status_code == 200
    text = "".join(page.get_text() for page in fitz.open(stream=response.content, filetype="pdf"))
    assert "Part B question." in text
    assert "Part A question." not in text
