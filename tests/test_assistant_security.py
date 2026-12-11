"""Security tests for the AI Study Assistant endpoints.

Contract:
- Each write endpoint has a rate limit and returns 429 after it.
- No response contains a secret value, a stack trace or an internal path.
- Only approved papers are returned by search, stream cards and free text.
"""

import json

import pytest

from app.core.config import settings
from app.models.paper import ExamType, Paper, PaperStatus, ProcessingStatus


def parse_sse_frames(raw_text):
    frames = []
    for frame in raw_text.split("\n\n"):
        for line in frame.split("\n"):
            if line.startswith("data:"):
                frames.append(json.loads(line[5:].strip()))
    return frames


def _secret_values():
    """Configured secrets that must never appear in a response."""
    values = [
        settings.OPENAI_API_KEY,
        settings.OPENROUTER_API_KEY,
        settings.GEMINI_API_KEY,
        settings.SUPABASE_SERVICE_ROLE_KEY,
        settings.SUPABASE_SECRET_KEY,
        settings.JWT_SECRET,
    ]
    return [v for v in values if v and len(v) >= 8]


def assert_no_leak(text: str):
    lowered = text.lower()
    assert "traceback" not in lowered
    assert "file \"" not in lowered
    assert "site-packages" not in lowered
    assert "gsk_" not in text
    assert "sk-or-" not in text
    for secret in _secret_values():
        assert secret not in text


# ---------------------------------------------------------------------------
# Rate limits
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_stream_rate_limit(client, monkeypatch):
    from app.utils.ai import ai_service

    monkeypatch.setattr(ai_service, "gemini_client", None)
    monkeypatch.setattr(ai_service, "openai_client", None)
    monkeypatch.setattr(ai_service, "openrouter_client", None)

    payload = {"message": "Show me Physics papers for semester 6"}
    for _ in range(20):
        response = await client.post("/api/v1/assistant/stream", json=payload)
        assert response.status_code == 200

    blocked = await client.post("/api/v1/assistant/stream", json=payload)
    assert blocked.status_code == 429
    assert_no_leak(blocked.text)


@pytest.mark.asyncio
async def test_answers_rate_limit(client, monkeypatch):
    from app.utils.ai import ai_service

    monkeypatch.setattr(ai_service, "gemini_client", None)
    monkeypatch.setattr(ai_service, "openai_client", None)
    monkeypatch.setattr(ai_service, "openrouter_client", None)

    payload = {"questions": [{"question": "What is DBMS?", "marks": 2}]}
    for _ in range(10):
        response = await client.post("/api/v1/assistant/answers", json=payload)
        assert response.status_code == 200

    blocked = await client.post("/api/v1/assistant/answers", json=payload)
    assert blocked.status_code == 429
    assert_no_leak(blocked.text)


@pytest.mark.asyncio
async def test_report_job_rate_limit(client):
    payload = {
        "title": "Rate limit report",
        "context": {"subject": "Physics"},
        "questions": [{"question": "State Ohm's law.", "marks": 2}],
    }
    for _ in range(5):
        response = await client.post("/api/v1/assistant/reports/jobs", json=payload)
        assert response.status_code == 202

    blocked = await client.post("/api/v1/assistant/reports/jobs", json=payload)
    assert blocked.status_code == 429
    assert_no_leak(blocked.text)


# ---------------------------------------------------------------------------
# No secret or stack-trace leakage
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_stream_internal_error_is_generic(client, monkeypatch):
    async def boom(db):
        raise RuntimeError("db password is hunter2 at C:/secret/path.py")

    monkeypatch.setattr("app.routers.assistant.get_known_subjects", boom)

    response = await client.post(
        "/api/v1/assistant/stream",
        json={"message": "Show me Physics papers"},
    )
    assert response.status_code == 200
    frames = parse_sse_frames(response.text)
    errors = [f for f in frames if f.get("type") == "error"]
    assert errors, "the stream must report a clean error frame"
    assert "hunter2" not in response.text
    assert "secret" not in response.text.lower()
    assert_no_leak(response.text)


@pytest.mark.asyncio
async def test_stream_provider_error_does_not_echo_exception(client, monkeypatch):
    from app.utils.ai import ai_service

    async def boom(*args, **kwargs):
        raise RuntimeError("provider key gsk_live_should_never_leak failed")

    monkeypatch.setattr(ai_service, "gemini_client", object())
    monkeypatch.setattr(ai_service, "chat_completion", boom)

    response = await client.post(
        "/api/v1/assistant/stream",
        json={"message": "Explain normalization in DBMS"},
    )
    assert response.status_code == 200
    assert "gsk_live_should_never_leak" not in response.text
    assert_no_leak(response.text)


@pytest.mark.asyncio
async def test_answers_internal_error_is_generic(client, monkeypatch):
    from app.utils.ai import ai_service

    async def boom(*args, **kwargs):
        raise RuntimeError("SUPABASE_SERVICE_ROLE_KEY=super-secret-value")

    monkeypatch.setattr(ai_service, "gemini_client", object())
    monkeypatch.setattr("app.routers.assistant.write_answers", boom)

    response = await client.post(
        "/api/v1/assistant/answers",
        json={"questions": [{"question": "What is DBMS?", "marks": 4}]},
    )
    assert response.status_code == 500
    assert "super-secret-value" not in response.text
    assert "RuntimeError" not in response.text
    assert_no_leak(response.text)


@pytest.mark.asyncio
async def test_report_job_internal_error_is_generic(client, monkeypatch):
    async def boom(*args, **kwargs):
        raise RuntimeError("bucket service_role_key=abc123 leaked")

    monkeypatch.setattr("app.routers.assistant.enqueue_report", boom)

    response = await client.post(
        "/api/v1/assistant/reports/jobs",
        json={"title": "Report", "questions": [{"question": "Q", "marks": 2}]},
    )
    assert response.status_code == 500
    assert "abc123" not in response.text
    assert "RuntimeError" not in response.text
    assert_no_leak(response.text)


@pytest.mark.asyncio
async def test_failed_report_job_hides_exception_text(client, db_session, tmp_path, monkeypatch):
    from app.services import report_jobs, report_storage

    monkeypatch.setattr(settings, "LOCAL_STORAGE_PATH", str(tmp_path))
    monkeypatch.setattr("app.utils.supabase_client.is_supabase_storage_enabled", lambda: False)

    async def boom(job_id, pdf):
        raise RuntimeError("disk /home/app/private/key.pem failed")

    monkeypatch.setattr(report_storage, "save_report", boom)

    created = await client.post(
        "/api/v1/assistant/reports/jobs",
        json={"title": "Broken report", "questions": [{"question": "Q", "marks": 2, "answer": "A"}]},
    )
    job_id = created.json()["job_id"]
    await report_jobs.process_next_job(db_session)

    status = (await client.get(f"/api/v1/assistant/reports/jobs/{job_id}")).json()
    assert status["status"] == "failed"
    assert "key.pem" not in json.dumps(status)
    assert "RuntimeError" not in json.dumps(status)
    assert_no_leak(json.dumps(status))


# ---------------------------------------------------------------------------
# Approved papers only
# ---------------------------------------------------------------------------

async def _add_paper(db_session, tenant, user, title, status):
    paper = Paper(
        title=title,
        subject="Database Management Systems",
        university="Test University",
        stream="bca",
        year=2024,
        semester="6",
        exam_type=ExamType.FINAL,
        status=status,
        processing_status=ProcessingStatus.COMPLETED,
        tenant_id=tenant.id,
        uploader_id=user.id,
        file_url="/files/papers/hidden/test.pdf",
        file_name="test.pdf",
        file_size=1024,
        tags=[],
    )
    db_session.add(paper)
    await db_session.commit()
    await db_session.refresh(paper)
    return paper


@pytest.mark.asyncio
async def test_papers_endpoint_returns_approved_only(client, db_session, sample_paper, tenant, test_user):
    await _add_paper(db_session, tenant, test_user, "PENDING SECRET PAPER", PaperStatus.PENDING)
    await _add_paper(db_session, tenant, test_user, "REJECTED SECRET PAPER", PaperStatus.REJECTED)
    await _add_paper(db_session, tenant, test_user, "ARCHIVED SECRET PAPER", PaperStatus.ARCHIVED)

    response = await client.get(
        "/api/v1/assistant/papers",
        params={"subject": "Database Management Systems"},
    )
    assert response.status_code == 200
    body = response.json()
    titles = [p["title"] for p in body["papers"]]
    assert "DBMS Final Exam 2024" in titles
    assert not any("SECRET" in t for t in titles)
    assert all(p["id"] != 0 for p in body["papers"])


@pytest.mark.asyncio
async def test_free_text_search_skips_unapproved(client, db_session, sample_paper, tenant, test_user):
    await _add_paper(db_session, tenant, test_user, "PENDING SECRET PAPER", PaperStatus.PENDING)

    response = await client.get("/api/v1/assistant/papers", params={"q": "SECRET"})
    assert response.status_code == 200
    assert response.json()["papers"] == []


@pytest.mark.asyncio
async def test_stream_paper_cards_are_approved_only(client, db_session, sample_paper, tenant, test_user, monkeypatch):
    from app.utils.ai import ai_service

    monkeypatch.setattr(ai_service, "gemini_client", None)
    monkeypatch.setattr(ai_service, "openai_client", None)
    monkeypatch.setattr(ai_service, "openrouter_client", None)
    await _add_paper(db_session, tenant, test_user, "PENDING SECRET PAPER", PaperStatus.PENDING)

    response = await client.post(
        "/api/v1/assistant/stream",
        json={"message": "Show me Database Management Systems papers"},
    )
    assert response.status_code == 200
    frames = parse_sse_frames(response.text)
    papers = [p for f in frames if f.get("type") == "papers" for p in f.get("papers", [])]
    assert papers, "the approved fixture paper must appear"
    assert all("SECRET" not in p["title"] for p in papers)
    assert "PENDING SECRET PAPER" not in response.text
