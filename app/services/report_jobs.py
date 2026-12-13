"""Durable background worker for saved study reports.

The queue lives in the database (``study_report_jobs``), so a request survives
a restart. On boot, jobs that were ``running`` go back to ``queued`` (unless
they already used all attempts). One worker processes one job at a time.
"""

import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.study_report import (
    JOB_COMPLETED,
    JOB_FAILED,
    JOB_QUEUED,
    JOB_RUNNING,
    StudyReportJob,
)
from app.services import report_storage
from app.services.study_report import build_report_pdf, report_filename, write_answers

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3


def _now():
    return datetime.now(timezone.utc)


def _has_ai() -> bool:
    from app.utils.ai import ai_service

    return bool(
        ai_service.gemini_client
        or ai_service.openai_client
        or getattr(ai_service, "openrouter_client", None)
    )


def job_public(job: StudyReportJob) -> Dict[str, Any]:
    """Job fields safe for the client (no internal paths)."""
    return {
        "job_id": job.job_id,
        "status": job.status,
        "progress": job.progress,
        "title": job.title,
        "message": job.message or "",
        "error": job.error or "",
        "question_count": len(job.questions or []),
        "created_at": job.created_at.isoformat() if job.created_at else None,
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
    }


async def enqueue_report(
    db: AsyncSession,
    *,
    title: str,
    context: Dict[str, Any],
    questions: List[Dict[str, Any]],
    notes: List[str],
    mode: str = "answers",
    sections: Optional[List[str]] = None,
) -> StudyReportJob:
    """Write a new queued job and return it.

    ``mode`` is stored in the job context (no schema change): one of
    ``answers``, ``questions`` or ``analysis``. The worker must not write
    answers for the last two.
    """
    stored_context = dict(context or {})
    stored_context["_mode"] = mode if mode in ("answers", "questions", "analysis") else "answers"
    if sections:
        stored_context["_sections"] = sections
    job = StudyReportJob(
        job_id=str(uuid.uuid4()),
        status=JOB_QUEUED,
        progress=0,
        message="Waiting for the worker.",
        title=title or "SmartPYQ Study Report",
        context={k: v for k, v in stored_context.items() if v not in (None, "")},
        questions=questions or [],
        notes=notes or [],
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)
    return job


async def reset_stuck_jobs(db: AsyncSession) -> int:
    """Return interrupted jobs to the queue (or fail exhausted ones)."""
    running = (
        await db.execute(select(StudyReportJob).where(StudyReportJob.status == JOB_RUNNING))
    ).scalars().all()
    for job in running:
        if job.attempts >= MAX_ATTEMPTS:
            job.status = JOB_FAILED
            job.error = "The report worker stopped too many times. Please create the report again."
            job.message = "Failed."
        else:
            job.status = JOB_QUEUED
            job.progress = 0
            job.message = "Queued again after a restart."
    if running:
        await db.commit()
        logger.info("Requeued %s interrupted report job(s)", len(running))
    return len(running)


async def _claim(db: AsyncSession) -> Optional[StudyReportJob]:
    """Take the oldest queued job. Safe with several workers."""
    job = (
        await db.execute(
            select(StudyReportJob)
            .where(StudyReportJob.status == JOB_QUEUED)
            .order_by(StudyReportJob.created_at.asc())
            .limit(1)
        )
    ).scalars().first()
    if job is None:
        return None
    result = await db.execute(
        update(StudyReportJob)
        .where(StudyReportJob.id == job.id, StudyReportJob.status == JOB_QUEUED)
        .values(
            status=JOB_RUNNING,
            attempts=StudyReportJob.attempts + 1,
            progress=5,
            message="Writing answers.",
            error=None,
            started_at=_now(),
        )
    )
    if result.rowcount != 1:
        await db.rollback()
        return None
    await db.commit()
    await db.refresh(job)
    return job


async def process_job(db: AsyncSession, job: StudyReportJob) -> None:
    """Run one claimed job to completion. Never raises."""
    try:
        # Deep copy: the worker mutates answers, and SQLAlchemy JSON columns
        # do not detect in-place changes to the loaded dicts.
        questions = [dict(q) for q in (job.questions or [])]
        notes = list(job.notes or [])
        context = dict(job.context or {})
        mode = context.get("_mode") or "answers"
        sections = context.get("_sections") or []

        missing = [q for q in questions if not (q.get("answer") or "").strip()]
        if mode == "answers" and missing and _has_ai():
            written = await write_answers(missing, context)
            by_question = {w["question"]: w.get("answer", "") for w in written}
            for q in questions:
                if not (q.get("answer") or "").strip():
                    q["answer"] = by_question.get(q.get("question"), "")
        elif mode == "answers" and missing:
            notes.append("The AI answer service was not configured, so some answers are empty.")

        job.questions = questions
        job.notes = notes
        job.progress = 60
        job.message = "Building the PDF."
        await db.commit()

        pdf = build_report_pdf(job.title, context, questions, notes, mode, sections)

        job.progress = 85
        job.message = "Saving the PDF."
        await db.commit()

        stored = await report_storage.save_report(job.job_id, pdf)
        job.file_key = stored["key"]
        job.storage_provider = stored["provider"]
        job.file_name = report_filename(job.title)
        job.status = JOB_COMPLETED
        job.progress = 100
        job.message = (
            "Report ready."
            if all((q.get("answer") or "").strip() for q in questions)
            else "Report ready. Some answers are empty — open the PDF to check."
        )
        job.error = None
        job.completed_at = _now()
        await db.commit()
        logger.info("Report job %s completed (%s)", job.job_id, stored["provider"])
    except Exception as exc:  # noqa: BLE001 - job must record its own failure
        logger.warning("Report job %s failed", job.job_id, exc_info=True)
        await db.rollback()
        try:
            job.status = JOB_FAILED
            job.progress = 0
            job.message = "Failed."
            job.error = "Could not finish this report. Please try again."
            job.completed_at = _now()
            await db.commit()
        except Exception:
            logger.warning("Could not record report job failure", exc_info=True)


async def process_next_job(db: AsyncSession) -> Optional[str]:
    """Claim and run one queued job. Returns its job_id, or None."""
    job = await _claim(db)
    if job is None:
        return None
    await process_job(db, job)
    return job.job_id


async def run_worker_once() -> Optional[str]:
    """Open a session, run one job, close. Used by the loop."""
    from app.core.database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        return await process_next_job(db)


async def report_worker_loop() -> None:
    """Poll the database for queued reports until cancelled."""
    from app.core.database import AsyncSessionLocal

    try:
        async with AsyncSessionLocal() as db:
            await reset_stuck_jobs(db)
    except Exception:
        logger.warning("Could not requeue interrupted report jobs", exc_info=True)

    while True:
        try:
            job_id = await run_worker_once()
            if job_id:
                continue  # drain the queue before sleeping
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.warning("Report worker loop error", exc_info=True)
        await asyncio.sleep(float(getattr(settings, "REPORT_JOB_POLL_SECONDS", 5) or 5))


def start_report_worker() -> Optional[asyncio.Task]:
    """Start the worker loop unless it is disabled by settings."""
    if not getattr(settings, "REPORT_JOBS_ENABLED", True):
        logger.info("Report job worker disabled by settings")
        return None
    task = asyncio.create_task(report_worker_loop(), name="report-job-worker")
    logger.info("Report job worker started")
    return task


async def stop_report_worker(task: Optional[asyncio.Task]) -> None:
    """Cancel the worker loop cleanly."""
    if task is None:
        return
    task.cancel()
    try:
        await task
    except (asyncio.CancelledError, Exception):  # noqa: BLE001 - shutdown is best effort
        pass
