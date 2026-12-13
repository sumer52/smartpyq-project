"""Tests for native LLM tool calling in the assistant.

No test calls a real model. A fake provider drives the loop and the dispatcher
runs against the real test database.
"""

import json

import pytest

from app.services.assistant_tools import (
    TOOL_DEFINITIONS,
    TOOL_MODELS,
    ToolContext,
    dispatch_tool,
)
from app.services.tool_calling import (
    ProviderTurn,
    ToolCall,
    ToolLoopOutcome,
    ToolProviderError,
    ToolUnsupported,
    _gemini_contents,
    run_tool_loop,
)

pytestmark = pytest.mark.asyncio


EXPECTED_TOOLS = {
    "search_papers",
    "get_paper_details",
    "download_paper",
    "extract_questions",
    "analyze_repeated_questions",
    "analyze_topics",
    "generate_answers",
    "verify_answers",
    "generate_pdf",
    "start_practice",
    "get_student_context",
    "update_session_context",
}


def context_for(db, **extra):
    base = {
        "subject": "Database Management Systems",
        "semester": "6",
        "university": "Test University",
    }
    base.update(extra)
    return ToolContext(db=db, context=base, subjects=["Database Management Systems"])


class FakeProvider:
    """Returns prepared turns; records the messages it receives."""

    name = "fake"

    def __init__(self, turns):
        self.turns = list(turns)
        self.seen = []

    async def turn(self, system, messages, tools):
        self.seen.append({"system": system, "messages": list(messages), "tools": tools})
        if self.turns:
            return self.turns.pop(0)
        return ProviderTurn(text="Done.")


class ExplodingProvider:
    name = "exploding"

    def __init__(self, error):
        self.error = error

    async def turn(self, system, messages, tools):
        raise self.error


# ---------------------------------------------------------------------------
# Schemas and validation
# ---------------------------------------------------------------------------

def test_every_required_tool_has_a_schema_and_model():
    names = {tool["name"] for tool in TOOL_DEFINITIONS}
    assert names == EXPECTED_TOOLS
    assert set(TOOL_MODELS) == EXPECTED_TOOLS
    for tool in TOOL_DEFINITIONS:
        assert tool["description"]
        assert tool["parameters"]["type"] == "object"
        assert "properties" in tool["parameters"]


async def test_dispatch_rejects_invalid_arguments(db_session):
    ctx = context_for(db_session)
    result = await dispatch_tool("search_papers", {"limit": 0}, ctx)
    assert "error" in result
    assert "Invalid tool arguments" in result["error"]
    assert result["details"][0]["field"] == "limit"


async def test_dispatch_rejects_unknown_tool(db_session):
    result = await dispatch_tool("delete_database", {}, context_for(db_session))
    assert "error" in result
    assert "Unknown tool" in result["error"]


async def test_dispatch_rejects_extra_arguments(db_session):
    result = await dispatch_tool("search_papers", {"limit": 5, "admin": True}, context_for(db_session))
    assert "error" in result


# ---------------------------------------------------------------------------
# Real database results
# ---------------------------------------------------------------------------

async def test_search_and_extract_real_library_data(db_session, sample_question):
    ctx = context_for(db_session)

    papers = await dispatch_tool("search_papers", {"subject": "Database", "limit": 5}, ctx)
    assert papers["count"] == 1
    paper_id = papers["papers"][0]["id"]

    details = await dispatch_tool("get_paper_details", {"paper_id": paper_id}, ctx)
    assert details["paper"]["question_count"] == 1
    assert details["paper"]["questions"][0]["question"] == "Explain normalization in DBMS."

    questions = await dispatch_tool("extract_questions", {"subject": "Database", "limit": 10}, ctx)
    assert questions["count"] == 1
    assert questions["questions"][0]["id"] == sample_question.id

    missing = await dispatch_tool(
        "extract_questions", {"subject": "Database", "question_number": 75}, ctx
    )
    assert missing["count"] == 0
    assert "not found" in missing["note"]


async def test_fabricated_paper_id_is_not_invented(db_session):
    result = await dispatch_tool("get_paper_details", {"paper_id": 999999}, context_for(db_session))
    assert "error" in result
    assert "not found" in result["error"].lower()

    download = await dispatch_tool("download_paper", {"paper_id": 999999}, context_for(db_session))
    assert "error" in download


async def test_download_paper_returns_real_link(db_session, sample_paper):
    result = await dispatch_tool("download_paper", {"paper_id": sample_paper.id}, context_for(db_session))
    assert result["download_url"] == f"/api/v1/papers/{sample_paper.id}/download"


async def test_repeated_questions_use_real_groups(db_session, sample_paper, sample_question, tenant, test_user):
    from app.models.paper import ExamType, Paper, PaperStatus, ProcessingStatus
    from app.models.question import Question

    # The same question in a second approved paper makes a real repeat group.
    second = Paper(
        title="DBMS Final Exam 2023",
        subject="Database Management Systems",
        university="Test University",
        stream="bca",
        year=2023,
        semester="6",
        exam_type=ExamType.FINAL,
        status=PaperStatus.APPROVED,
        processing_status=ProcessingStatus.COMPLETED,
        tenant_id=tenant.id,
        uploader_id=test_user.id,
        file_url="/files/papers/2/test.pdf",
        file_name="test.pdf",
        file_size=1024,
    )
    db_session.add(second)
    await db_session.commit()
    await db_session.refresh(second)
    db_session.add(
        Question(
            paper_id=second.id,
            question_number="Q1",
            question_text="Explain normalization in DBMS.",
            original_question_text="Explain normalization in DBMS.",
            normalized_question_text="explain normalization in dbms",
            section="Part A",
            marks=10,
            question_type="descriptive",
            subject="Database Management Systems",
        )
    )
    await db_session.commit()

    result = await dispatch_tool(
        "analyze_repeated_questions", {"subject": "Database", "min_papers": 2}, context_for(db_session)
    )
    assert result["papers_analyzed"] >= 2
    assert any("normalization" in group["question"].lower() for group in result["groups"])
    assert result["groups"][0]["distinct_papers"] >= 2


# ---------------------------------------------------------------------------
# Cost and confirmation gates
# ---------------------------------------------------------------------------

async def test_generate_answers_requires_confirmation(db_session, sample_question):
    ctx = context_for(db_session)
    result = await dispatch_tool(
        "generate_answers",
        {"questions": [{"question": "Explain normalization in DBMS.", "marks": 10}]},
        ctx,
    )
    assert result["needs_confirmation"] is True
    assert ctx.needs_confirmation == ["generate_answers"]


async def test_generate_answers_rejects_unknown_question(db_session, sample_question):
    result = await dispatch_tool(
        "generate_answers",
        {"questions": [{"question": "Explain the history of the Roman Empire."}], "confirm": True},
        context_for(db_session),
    )
    assert "error" in result
    assert result["unknown_indexes"] == [0]
    assert result["note"]


async def test_generate_pdf_requires_confirmation(db_session, sample_question):
    ctx = context_for(db_session)
    result = await dispatch_tool("generate_pdf", {"mode": "questions"}, ctx)
    assert result["needs_confirmation"] is True
    assert ctx.needs_confirmation == ["generate_pdf"]


async def test_generate_pdf_queues_a_job(db_session, sample_question):
    result = await dispatch_tool(
        "generate_pdf",
        {
            "title": "Tool PDF",
            "mode": "questions",
            "questions": [{"question": "Explain normalization in DBMS.", "marks": 10}],
            "confirm": True,
        },
        context_for(db_session),
    )
    assert result["job_id"]
    assert result["status"] in ("queued", "running", "completed")
    assert result["status_url"].startswith("/api/v1/assistant/reports/jobs/")


async def test_verify_answers_flags_bad_text(db_session):
    result = await dispatch_tool(
        "verify_answers",
        {"items": [{"question": "Explain (a) ACID and (b) normalization.", "answer": "ACID.", "marks": 8}]},
        context_for(db_session),
    )
    assert result["flagged"] == 1
    assert any("sub-question" in flag for flag in result["checks"][0]["flags"])


# ---------------------------------------------------------------------------
# Authorization
# ---------------------------------------------------------------------------

async def test_start_practice_requires_a_signed_in_user(db_session, sample_question):
    result = await dispatch_tool("start_practice", {"question_id": sample_question.id}, context_for(db_session))
    assert result.get("auth_required") is True


async def test_start_practice_creates_attempt_for_user(db_session, sample_question, test_user):
    ctx = context_for(db_session)
    ctx.user_id = test_user.id
    result = await dispatch_tool("start_practice", {"question_id": sample_question.id}, ctx)
    assert result["count"] == 1
    assert result["session"][0]["question_id"] == sample_question.id


# ---------------------------------------------------------------------------
# Loop behaviour
# ---------------------------------------------------------------------------

async def test_loop_runs_tools_in_sequence_then_answers(db_session, sample_question):
    provider = FakeProvider(
        [
            ProviderTurn(tool_calls=[ToolCall("1", "search_papers", {"subject": "Database", "limit": 5})]),
            ProviderTurn(tool_calls=[ToolCall("2", "extract_questions", {"subject": "Database", "limit": 5})]),
            ProviderTurn(text="I found one real paper and its question."),
        ]
    )
    outcome = await run_tool_loop(
        "Show me database questions",
        [],
        {"subject": "Database Management Systems"},
        db_session,
        provider=provider,
    )
    assert outcome.used_tools is True
    assert [call["name"] for call in outcome.calls] == ["search_papers", "extract_questions"]
    assert outcome.papers and outcome.questions
    assert outcome.text == "I found one real paper and its question."
    # The model received the real tool result, not just an acknowledgement.
    tool_messages = [m for m in provider.seen[-1]["messages"] if m["role"] == "tool"]
    assert tool_messages and tool_messages[-1]["result"]["count"] == 1


async def test_loop_stops_at_execution_limit(db_session):
    calls = [ProviderTurn(tool_calls=[ToolCall(str(i), "search_papers", {"limit": 1})]) for i in range(10)]

    class EndlessProvider(FakeProvider):
        async def turn(self, system, messages, tools):
            if tools is None:
                return ProviderTurn(text="Stopped at the limit.")
            return ProviderTurn(tool_calls=[ToolCall("x", "search_papers", {"limit": 1})])

    outcome = await run_tool_loop(
        "loop", [], {}, db_session, provider=EndlessProvider(calls), max_steps=4, max_calls=2
    )
    assert len(outcome.calls) == 2
    assert outcome.limit_reached is True
    assert outcome.text == "Stopped at the limit."


async def test_loop_passes_invalid_arguments_back_instead_of_crashing(db_session):
    provider = FakeProvider(
        [
            ProviderTurn(tool_calls=[ToolCall("1", "search_papers", {"limit": 0})]),
            ProviderTurn(text="That request was invalid."),
        ]
    )
    outcome = await run_tool_loop("bad args", [], {}, db_session, provider=provider)
    assert outcome.calls[0]["ok"] is False
    assert outcome.text == "That request was invalid."


async def test_unsupported_provider_falls_back(db_session):
    outcome = await run_tool_loop(
        "hello", [], {}, db_session, provider=ExplodingProvider(ToolUnsupported("no tools"))
    )
    assert outcome.used_tools is False
    assert outcome.text == ""
    assert "does not support tool calling" in outcome.fallback_reason


async def test_provider_outage_falls_back_with_error(db_session):
    outcome = await run_tool_loop(
        "hello", [], {}, db_session, provider=ExplodingProvider(ToolProviderError("down"))
    )
    assert outcome.used_tools is False
    assert outcome.error
    assert "failed" in outcome.fallback_reason


def test_gemini_contents_groups_tool_responses():
    messages = [
        {"role": "user", "content": "hi"},
        {"role": "assistant", "content": "", "tool_calls": [{"id": "1", "name": "search_papers", "arguments": {"limit": 2}}]},
        {"role": "tool", "tool_call_id": "1", "name": "search_papers", "result": {"count": 0}},
        {"role": "tool", "tool_call_id": "2", "name": "analyze_topics", "result": {"topics": []}},
    ]
    contents = _gemini_contents(messages)
    assert contents[0] == {"role": "user", "parts": [{"text": "hi"}]}
    assert contents[1]["parts"][0]["functionCall"]["name"] == "search_papers"
    assert len(contents[2]["parts"]) == 2
    assert contents[2]["parts"][0]["functionResponse"]["name"] == "search_papers"


# ---------------------------------------------------------------------------
# Endpoint integration
# ---------------------------------------------------------------------------

async def test_stream_emits_tool_and_content_frames(client, monkeypatch):
    async def fake_loop(*args, **kwargs):
        return ToolLoopOutcome(
            text="TOOL ANSWER",
            provider="fake",
            used_tools=True,
            calls=[{"name": "search_papers", "ok": True, "error": ""}],
        )

    import app.services.tool_calling as tool_calling

    monkeypatch.setattr(tool_calling, "run_tool_loop", fake_loop)
    response = await client.post(
        "/api/v1/assistant/stream", json={"message": "Show me Physics papers"}
    )
    assert response.status_code == 200
    frames = []
    for line in response.text.splitlines():
        if line.startswith("data:"):
            frames.append(json.loads(line[5:].strip()))
    types = [frame["type"] for frame in frames]
    assert "tool" in types
    assert "content" in types
    assert any(frame.get("content") == "TOOL ANSWER" for frame in frames)
    assert types[-1] == "done"
