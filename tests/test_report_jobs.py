"""Tests for durable study report jobs and Supabase report storage.

Contract:
- A queued job survives in the database and is visible through the API.
- The worker writes missing answers, builds a real PDF and stores it.
- Local storage serves the PDF through a signed, time-limited link; a bad or
  expired signature is refused.
- Supabase Storage uploads the PDF to the report bucket and returns a signed
  URL with the configured TTL.
- Interrupted (``running``) jobs go back to the queue on restart.
"""

import time

import pytest

from app.core.config import settings
from app.models.study_report import (
    JOB_FAILED,
    JOB_QUEUED,
    JOB_RUNNING,
    StudyReportJob,
)
from app.services import report_jobs, report_storage
from app.utils.security import generate_signed_url


REPORT_PAYLOAD = {
    "title": "Physics Study Report",
    "context": {"subject": "Physics", "semester": "sem6", "year": 2025},
    "questions": [
        {"question": "Explain Newton's second law.", "marks": 4, "answer": "Force equals mass times acceleration."},
    ],
    "notes": ["Study help, not an official answer key."],
}


async def _enqueue(client, payload=None):
    response = await client.post("/api/v1/assistant/reports/jobs", json=payload or REPORT_PAYLOAD)
    assert response.status_code == 202, response.text
    return response.json()


# ---------------------------------------------------------------------------
# Local storage (development fallback)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_job_runs_and_serves_signed_local_pdf(client, db_session, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "LOCAL_STORAGE_PATH", str(tmp_path))
    monkeypatch.setattr("app.utils.supabase_client.is_supabase_storage_enabled", lambda: False)

    created = await _enqueue(client)
    job_id = created["job_id"]
    assert created["status"] == JOB_QUEUED
    assert created["progress"] == 0

    processed = await report_jobs.process_next_job(db_session)
    assert processed == job_id

    stored_file = tmp_path / "reports" / f"{job_id}.pdf"
    assert stored_file.is_file()
    assert stored_file.read_bytes()[:4] == b"%PDF"

    status = (await client.get(f"/api/v1/assistant/reports/jobs/{job_id}")).json()
    assert status["status"] == "completed"
    assert status["progress"] == 100
    download = status["download"]
    assert download["provider"] == "local"
    assert download["url"].startswith(f"/api/v1/assistant/reports/{job_id}/file")
    assert download["expires_at"] > int(time.time())

    served = await client.get(download["url"])
    assert served.status_code == 200
    assert served.headers["content-type"].startswith("application/pdf")
    assert served.content[:4] == b"%PDF"


@pytest.mark.asyncio
async def test_local_link_rejects_bad_and_expired_signature(client, db_session, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "LOCAL_STORAGE_PATH", str(tmp_path))
    monkeypatch.setattr("app.utils.supabase_client.is_supabase_storage_enabled", lambda: False)

    job_id = (await _enqueue(client))["job_id"]
    await report_jobs.process_next_job(db_session)

    path = f"/api/v1/assistant/reports/{job_id}/file"
    bad = generate_signed_url(path, 600).replace("signature=", "signature=deadbeef")
    assert (await client.get(bad)).status_code == 403

    expired = generate_signed_url(path, -5)
    assert (await client.get(expired)).status_code == 403


@pytest.mark.asyncio
async def test_worker_writes_missing_answers(client, db_session, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "LOCAL_STORAGE_PATH", str(tmp_path))
    monkeypatch.setattr("app.utils.supabase_client.is_supabase_storage_enabled", lambda: False)

    async def fake_write(questions, context, concurrency=3):
        return [
            {"question": q["question"], "marks": q.get("marks"), "answer": "Written by the worker."}
            for q in questions
        ]

    monkeypatch.setattr(report_jobs, "write_answers", fake_write)

    payload = {
        "title": "Worker answer report",
        "context": {"subject": "Physics"},
        "questions": [{"question": "State Ohm's law.", "marks": 2}],
    }
    job_id = (await _enqueue(client, payload))["job_id"]
    await report_jobs.process_next_job(db_session)

    from sqlalchemy import select

    job = (
        await db_session.execute(select(StudyReportJob).where(StudyReportJob.job_id == job_id))
    ).scalars().first()
    assert job is not None
    # The answer must be saved on the job row, not only inside the PDF.
    assert job.questions[0]["answer"] == "Written by the worker."
    status = (await client.get(f"/api/v1/assistant/reports/jobs/{job_id}")).json()
    assert status["status"] == "completed"

    import fitz

    text = "".join(page.get_text() for page in fitz.open(str(tmp_path / "reports" / f"{job_id}.pdf")))
    assert "Written by the worker." in text


# ---------------------------------------------------------------------------
# Supabase Storage (production backend)
# ---------------------------------------------------------------------------

class _FakeBucket:
    def __init__(self, store):
        self.store = store

    def upload(self, path, file, file_options=None):
        self.store["path"] = path
        self.store["data"] = file
        self.store["options"] = file_options
        return {"path": path}

    def create_signed_url(self, path, expires_in):
        self.store["ttl"] = expires_in
        self.store["signed_path"] = path
        return {"signedURL": f"https://example.supabase.co/storage/v1/object/sign/study-reports/{path}?token=abc"}


class _FakeStorage:
    def __init__(self, store):
        self.store = store
        self.bucket = _FakeBucket(store)

    def from_(self, name):
        self.store["bucket"] = name
        return self.bucket


class _FakeAdmin:
    def __init__(self):
        self.store = {}
        self.storage = _FakeStorage(self.store)

    def list_buckets(self):
        return [{"name": "study-reports"}]

    def create_bucket(self, name, options=None):
        self.store["created"] = [(name, options)]


@pytest.mark.asyncio
async def test_supabase_upload_and_time_limited_link(client, db_session, monkeypatch):
    fake = _FakeAdmin()
    monkeypatch.setattr("app.utils.supabase_client.is_supabase_storage_enabled", lambda: True)
    monkeypatch.setattr("app.utils.supabase_client.get_supabase_admin", lambda: fake)
    monkeypatch.setattr(settings, "SUPABASE_REPORT_BUCKET", "study-reports")
    monkeypatch.setattr(settings, "REPORT_URL_TTL_SECONDS", 600)

    job_id = (await _enqueue(client))["job_id"]
    await report_jobs.process_next_job(db_session)

    assert fake.store["bucket"] == "study-reports"
    assert fake.store["path"] == f"reports/{job_id}.pdf"
    assert fake.store["data"][:4] == b"%PDF"
    assert fake.store["options"]["content-type"] == "application/pdf"

    status = (await client.get(f"/api/v1/assistant/reports/jobs/{job_id}")).json()
    assert fake.store["ttl"] == 600
    assert fake.store["signed_path"] == f"reports/{job_id}.pdf"
    assert status["status"] == "completed"
    download = status["download"]
    assert download["provider"] == "supabase"
    assert download["url"].startswith("https://example.supabase.co/")
    assert download["expires_at"] > int(time.time())
    assert download["expires_at"] <= int(time.time()) + 600


@pytest.mark.asyncio
async def test_supabase_missing_bucket_is_created_once(client, db_session, monkeypatch):
    store = {"created": []}

    class BucketWithCreate(_FakeBucket):
        def __init__(self, state):
            super().__init__(state)
            self.fail = True

        def upload(self, path, file, file_options=None):
            if self.fail:
                self.fail = False
                raise RuntimeError("Bucket not found")
            return super().upload(path, file, file_options=file_options)

    class Storage:
        def __init__(self, state):
            self.store = state
            self.bucket = BucketWithCreate(state)

        def from_(self, name):
            return self.bucket

        def list_buckets(self):
            return [{"name": name} for name, _ in self.store["created"]]

        def create_bucket(self, name, options=None):
            self.store["created"].append((name, options))

    class Admin:
        def __init__(self):
            self.store = store
            self.storage = Storage(store)

        def list_buckets(self):
            return self.storage.list_buckets()

        def create_bucket(self, name, options=None):
            self.storage.create_bucket(name, options=options)

    fake = Admin()
    monkeypatch.setattr("app.utils.supabase_client.is_supabase_storage_enabled", lambda: True)
    monkeypatch.setattr("app.utils.supabase_client.get_supabase_admin", lambda: fake)

    job_id = (await _enqueue(client))["job_id"]
    await report_jobs.process_next_job(db_session)

    assert store["created"] == [("study-reports", {"public": False})]
    assert store["path"] == f"reports/{job_id}.pdf"
    assert (await client.get(f"/api/v1/assistant/reports/jobs/{job_id}")).json()["status"] == "completed"


# ---------------------------------------------------------------------------
# Durability and API edges
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_restart_requeues_running_jobs(db_session):
    interrupted = StudyReportJob(
        job_id="interrupted-1",
        status=JOB_RUNNING,
        title="Interrupted",
        context={},
        questions=[],
        notes=[],
        attempts=1,
        progress=60,
    )
    exhausted = StudyReportJob(
        job_id="exhausted-1",
        status=JOB_RUNNING,
        title="Exhausted",
        context={},
        questions=[],
        notes=[],
        attempts=report_jobs.MAX_ATTEMPTS,
        progress=60,
    )
    db_session.add_all([interrupted, exhausted])
    await db_session.commit()

    assert await report_jobs.reset_stuck_jobs(db_session) == 2
    await db_session.refresh(interrupted)
    await db_session.refresh(exhausted)
    assert interrupted.status == JOB_QUEUED
    assert interrupted.progress == 0
    assert exhausted.status == JOB_FAILED


@pytest.mark.asyncio
async def test_unknown_job_is_404(client):
    assert (await client.get("/api/v1/assistant/reports/jobs/does-not-exist")).status_code == 404
    assert (
        await client.get(
            "/api/v1/assistant/reports/does-not-exist/file?expires=1&signature=abcdefgh"
        )
    ).status_code == 404


@pytest.mark.asyncio
async def test_job_list_is_not_exposed(client):
    """A saved report must not appear in a shared list for other users."""
    job_id = (await _enqueue(client))["job_id"]

    response = await client.get("/api/v1/assistant/reports/jobs")
    # Only POST (create) exists on this path; there is no read list.
    assert response.status_code == 405
    assert job_id not in response.text
    assert REPORT_PAYLOAD["title"] not in response.text
