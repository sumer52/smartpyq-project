"""Upload reliability: storage error mapping, idempotent retries, deferred extraction.

These cover the production failures reported from the browser:
* the generic "File storage is temporarily unavailable" message hid the real
  cause, so storage exceptions are now classified and logged, and
* the upload request no longer waits for PDF parsing/OCR, so slow scans cannot
  push the response past the client's deadline.
"""

import asyncio
import os
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.exceptions import StorageUnavailableError
from app.services.paper_service import PaperService, classify_storage_error
from app.schemas.paper import PaperCreateRequest


def _paper_request():
    return PaperCreateRequest(
        tenant_id=1, title="Linear Algebra 2024", subject="Mathematics",
        university="Osmania University", year=2024, exam_type="endsem", language="en",
    )


def _service():
    svc = PaperService(db=None)
    svc.paper_repo = AsyncMock()
    svc.paper_repo.get_version_by_checksum.return_value = None
    svc.paper_repo.update = AsyncMock()
    svc.paper_repo.create_version = AsyncMock()
    svc.paper_repo.delete = AsyncMock()
    svc._log_audit = AsyncMock()

    async def create_paper(paper_data, uploader, ip_address=None):
        return MagicMock(id=55, title=paper_data.title, tenant_id=1)

    svc.create_paper = create_paper
    return svc


# ─── Storage error classification ────────────────────────────────────────────

@pytest.mark.parametrize("message, expected_code, expected_fragment", [
    ("Bucket not found", "STORAGE_BUCKET_MISSING", "misconfigured"),
    ("413 Payload Too Large", "STORAGE_TOO_LARGE", "too large"),
    ("401 Unauthorized: invalid JWT", "STORAGE_AUTH", "credentials"),
    ("Request timed out", "STORAGE_TIMEOUT", "did not respond in time"),
    ("connection reset by peer", "STORAGE_UNAVAILABLE", "temporarily unavailable"),
])
def test_storage_errors_map_to_actionable_messages(message, expected_code, expected_fragment):
    code, user_message = classify_storage_error(RuntimeError(message))
    assert code == expected_code
    assert expected_fragment in user_message
    # Nothing internal may leak into a user-facing message.
    assert "http" not in user_message.lower()
    assert "jwt" not in user_message.lower()


def test_storage_failure_returns_503_style_error_and_removes_paper():
    svc = _service()
    admin = MagicMock()
    admin.storage.from_.return_value.upload.side_effect = RuntimeError("Bucket not found")

    with patch("app.services.paper_service.settings") as settings, \
         patch("app.utils.supabase_client.is_supabase_storage_enabled", return_value=True), \
         patch("app.utils.supabase_client.get_supabase_admin", return_value=admin):
        settings.ENV = "production"
        settings.MAX_FILE_SIZE = 10 * 1024 * 1024
        settings.SUPABASE_STORAGE_BUCKET = "question-papers"

        with pytest.raises(StorageUnavailableError) as err:
            asyncio.run(svc.upload_paper(
                file_data=b"%PDF-1.7 " + b"0" * 64,
                filename="paper.pdf",
                paper_data=_paper_request(),
                uploader=MagicMock(id=7, tenant_id=1, role="student"),
            ))

    assert err.value.status_code == 503
    assert err.value.error_code == "STORAGE_BUCKET_MISSING"
    svc.paper_repo.delete.assert_awaited_once_with(55)


# ─── Idempotent retries ──────────────────────────────────────────────────────

def test_repeat_upload_from_same_account_returns_existing_paper():
    svc = _service()
    version = MagicMock(paper_id=55, created_at=datetime.utcnow())
    svc.paper_repo.get_version_by_checksum.return_value = version
    existing = MagicMock(id=55, uploader_id=7, title="Linear Algebra 2024",
                         file_url="7/abc.pdf", processing_status="uploaded")
    svc.paper_repo.get_by_id = AsyncMock(return_value=existing)
    created = []

    async def create_paper(paper_data, uploader, ip_address=None):
        created.append(paper_data)
        return MagicMock(id=999, title=paper_data.title, tenant_id=1)

    svc.create_paper = create_paper

    result = asyncio.run(svc.upload_paper(
        file_data=b"%PDF-1.7 " + b"0" * 64,
        filename="paper.pdf",
        paper_data=_paper_request(),
        uploader=MagicMock(id=7, tenant_id=1, role="student"),
    ))

    assert result["id"] == 55
    assert result.get("duplicate") is True
    assert created == [], "a double submission must not create a second paper"


def test_old_duplicate_from_another_account_is_still_allowed():
    svc = _service()
    version = MagicMock(paper_id=55, created_at=datetime.utcnow() - timedelta(hours=2))
    svc.paper_repo.get_version_by_checksum.return_value = version
    svc.paper_repo.get_by_id = AsyncMock(return_value=MagicMock(id=55, uploader_id=7))

    admin = MagicMock()
    with patch("app.services.paper_service.settings") as settings, \
         patch("app.utils.supabase_client.is_supabase_storage_enabled", return_value=True), \
         patch("app.utils.supabase_client.get_supabase_admin", return_value=admin):
        settings.ENV = "production"
        settings.MAX_FILE_SIZE = 10 * 1024 * 1024
        settings.SUPABASE_STORAGE_BUCKET = "question-papers"

        result = asyncio.run(svc.upload_paper(
            file_data=b"%PDF-1.7 " + b"0" * 64,
            filename="paper.pdf",
            paper_data=_paper_request(),
            uploader=MagicMock(id=7, tenant_id=1, role="student"),
        ))

    assert result["id"] == 55  # created by the service fake
    admin.storage.from_.return_value.upload.assert_called_once()


# ─── Deferred extraction ─────────────────────────────────────────────────────

class _FakeSession:
    def __init__(self):
        self.executed = []
        self.committed = False

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def execute(self, statement):
        self.executed.append(statement)

    async def commit(self):
        self.committed = True


def test_background_extraction_stores_text_and_cleans_up(monkeypatch):
    from app.services import paper_extraction

    seen = {}

    def fake_analyze(path, filename=""):
        seen["path"] = path
        seen["exists_during"] = os.path.exists(path)
        return MagicMock(success=True, raw_text="Q1. Explain normalization.", questions=[1, 2])

    session = _FakeSession()
    monkeypatch.setattr(paper_extraction, "analyze_document", fake_analyze)
    monkeypatch.setattr(paper_extraction, "AsyncSessionLocal", lambda: session)

    captured = {}

    class _Statement:
        def where(self, *args, **kwargs):
            return self

        def values(self, **kwargs):
            captured.update(kwargs)
            return self

    monkeypatch.setattr(paper_extraction, "update", lambda model: _Statement())

    asyncio.run(paper_extraction.extract_text_in_background(
        55, b"%PDF-1.7 data", "paper.pdf"
    ))

    assert captured.get("extracted_text") == "Q1. Explain normalization."
    assert session.committed is True
    assert seen["exists_during"] is True
    assert not os.path.exists(seen["path"]), "temp analysis file was not removed"


def test_background_extraction_swallows_failures(monkeypatch):
    from app.services import paper_extraction

    def boom(path, filename=""):
        raise RuntimeError("corrupt pdf")

    monkeypatch.setattr(paper_extraction, "analyze_document", boom)
    # Must not raise: the paper is already stored.
    asyncio.run(paper_extraction.extract_text_in_background(55, b"%PDF-1.7", "paper.pdf"))


class TestDuplicateStorageObject:
    """A checksum-identical retry must not surface as a storage outage."""

    def test_duplicate_object_is_overwritten(self):
        from app.services.paper_service import _upload_object_to_supabase

        class FakeStorage:
            def __init__(self):
                self.upload_calls = 0
                self.update_calls = 0

            def upload(self, **kwargs):
                self.upload_calls += 1
                raise RuntimeError("StorageApiError: Duplicate: The resource already exists")

            def update(self, **kwargs):
                self.update_calls += 1

        storage = FakeStorage()
        admin = type("Admin", (), {"storage": type("S", (), {"from_": staticmethod(lambda bucket: storage)})()})

        _upload_object_to_supabase(admin, "question-papers", "7/abc.pdf", b"%PDF", "application/pdf")
        assert storage.upload_calls == 1
        assert storage.update_calls == 1

    def test_non_duplicate_error_still_raises(self):
        import pytest
        from app.services.paper_service import _upload_object_to_supabase

        class FailingStorage:
            def upload(self, **kwargs):
                raise RuntimeError("boom")

        admin = type("Admin", (), {"storage": type("S", (), {"from_": staticmethod(lambda bucket: FailingStorage())})()})
        with pytest.raises(RuntimeError, match="boom"):
            _upload_object_to_supabase(admin, "question-papers", "7/abc.pdf", b"%PDF", "application/pdf")
