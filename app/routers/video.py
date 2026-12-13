"""Video-to-Q&A API.

Endpoints:
    POST /api/v1/video/jobs              upload a video or audio file
    GET  /api/v1/video/jobs/{job_id}     status, questions and answers
    GET  /api/v1/video/jobs/{job_id}/pdf signed PDF download
    POST /api/v1/video/jobs/{job_id}/retry  requeue a failed job

The job UUID is the access token, like saved reports. No listing endpoint
exposes other students' uploads.
"""

import hashlib
import logging
import re
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.limiter import RATE_LIMITED, limiter
from app.models.video_study import (
    ACTIVE_STATUSES,
    JOB_COMPLETED,
    JOB_FAILED,
    JOB_QUEUED,
    VideoStudyJob,
)
from app.services import report_storage
from app.services.video_study import (
    ALLOWED_EXTENSIONS,
    JOB_COMPLETED as COMPLETED,
    MAX_UPLOAD_BYTES,
    TRANSCRIPT_MIN_WORDS,
    job_public,
    job_questions_public,
    retry_job,
)
from app.utils.security import generate_signed_url, verify_signed_url

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/video", tags=["video-study"])

PDF_PATH = "/api/v1/video/jobs/{job_id}/pdf"


def _video_root() -> Path:
    root = Path(settings.LOCAL_STORAGE_PATH or "./storage").resolve() / "video_jobs"
    root.mkdir(parents=True, exist_ok=True)
    return root


def _safe_name(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name or "video")[:80] or "video"


@router.post("/jobs", status_code=202, responses=RATE_LIMITED)
@limiter.limit("5/minute;30/hour")
async def create_video_job(
    request: Request,
    file: UploadFile = File(...),
    title: str = Form("Video study notes"),
    subject: str = Form(""),
    topic: str = Form(""),
    language: str = Form("English"),
    questions: int = Form(8),
    db: AsyncSession = Depends(get_db),
):
    """Accept a video or audio file and queue transcript + Q&A generation."""
    filename = _safe_name(file.filename or "video.mp4")
    suffix = Path(filename).suffix.lower()
    mime_type = ALLOWED_EXTENSIONS.get(suffix)
    if not mime_type:
        raise HTTPException(
            status_code=415,
            detail="Use MP4, MOV, WEBM, MKV, MP3, WAV, M4A, AAC or OGG.",
        )
    if questions < 1 or questions > 12:
        raise HTTPException(status_code=422, detail="Ask for between 1 and 12 questions.")

    root = _video_root()
    job_id = str(uuid.uuid4())
    path = root / f"{job_id}{suffix}"
    digest = hashlib.sha256()
    total = 0
    try:
        with path.open("wb") as handle:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_UPLOAD_BYTES:
                    raise HTTPException(status_code=413, detail="The file is larger than 100 MB.")
                digest.update(chunk)
                handle.write(chunk)
    except HTTPException:
        path.unlink(missing_ok=True)
        raise
    except Exception:
        path.unlink(missing_ok=True)
        logger.exception("Could not save uploaded video")
        raise HTTPException(status_code=500, detail="The file could not be saved. Try again.")
    finally:
        await file.close()

    if total < 1024:
        path.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail="The file is empty or too small to read.")

    content_hash = digest.hexdigest()
    # Duplicate protection: the same file with the same request returns the
    # existing job instead of paying for a second transcription.
    existing = (
        await db.execute(
            select(VideoStudyJob)
            .where(
                VideoStudyJob.content_hash == content_hash,
                VideoStudyJob.title == (title or "Video study notes")[:200],
                VideoStudyJob.subject == (subject or None),
                VideoStudyJob.requested_questions == questions,
            )
            .order_by(VideoStudyJob.created_at.desc())
        )
    ).scalars().first()
    if existing and existing.status != JOB_FAILED:
        path.unlink(missing_ok=True)
        data = job_public(existing)
        data["duplicate"] = True
        return JSONResponse(status_code=200, content=data)

    job = VideoStudyJob(
        job_id=job_id,
        status=JOB_QUEUED,
        progress=0,
        message="Queued. The worker will start shortly.",
        title=(title or "Video study notes")[:200],
        subject=(subject or None),
        topic=(topic or None),
        language=(language or "English")[:40],
        requested_questions=questions,
        original_filename=filename,
        file_key=f"video_jobs/{job_id}{suffix}",
        mime_type=mime_type,
        file_size=total,
        content_hash=content_hash,
        questions=[],
        warnings=[],
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)
    data = job_public(job)
    data["duplicate"] = False
    return data


@router.get("/jobs/{job_id}")
async def get_video_job(job_id: str, db: AsyncSession = Depends(get_db)):
    job = (
        await db.execute(select(VideoStudyJob).where(VideoStudyJob.job_id == job_id))
    ).scalars().first()
    if job is None:
        raise HTTPException(status_code=404, detail="Video job not found.")

    data = job_public(job)
    data["questions"] = job_questions_public(job)
    data["transcript_words"] = job.transcript_words or 0
    data["download"] = None
    if job.status == COMPLETED and job.pdf_key:
        ttl = int(getattr(settings, "REPORT_URL_TTL_SECONDS", 900) or 900)
        if job.pdf_provider == "supabase":
            try:
                import asyncio

                url = await asyncio.to_thread(report_storage.signed_url_for_key, job.pdf_key, ttl)
                data["download"] = {"url": url, "provider": "supabase", "ttl_seconds": ttl}
            except Exception:
                logger.warning("Could not sign video PDF link", exc_info=True)
        else:
            path = PDF_PATH.format(job_id=job.job_id)
            data["download"] = {
                "url": generate_signed_url(path, ttl),
                "provider": "local",
                "ttl_seconds": ttl,
            }
    return data


@router.post("/jobs/{job_id}/retry", responses=RATE_LIMITED)
@limiter.limit("5/minute;20/hour")
async def retry_video_job(job_id: str, request: Request, db: AsyncSession = Depends(get_db)):
    job = (
        await db.execute(select(VideoStudyJob).where(VideoStudyJob.job_id == job_id))
    ).scalars().first()
    if job is None:
        raise HTTPException(status_code=404, detail="Video job not found.")
    if job.status in ACTIVE_STATUSES:
        return job_public(job)
    if not job.file_key:
        raise HTTPException(status_code=409, detail="The original file is gone. Upload the video again.")
    await retry_job(db, job)
    return job_public(job)


@router.get("/jobs/{job_id}/pdf")
async def download_video_pdf(
    job_id: str,
    expires: int = Query(..., ge=0),
    signature: str = Query(..., min_length=8, max_length=128),
    db: AsyncSession = Depends(get_db),
):
    job = (
        await db.execute(select(VideoStudyJob).where(VideoStudyJob.job_id == job_id))
    ).scalars().first()
    if job is None or job.status != COMPLETED or not job.pdf_key:
        raise HTTPException(status_code=404, detail="PDF not found.")
    path = PDF_PATH.format(job_id=job_id)
    if not verify_signed_url(path, expires, signature):
        raise HTTPException(status_code=403, detail="This download link is invalid or has expired.")
    if job.pdf_provider == "supabase":
        raise HTTPException(status_code=409, detail="This PDF is served by its signed storage link.")
    try:
        file_path = report_storage.local_download_path(job.pdf_key)
    except ValueError:
        raise HTTPException(status_code=404, detail="PDF not found.")
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="PDF file is missing.")
    return FileResponse(
        file_path,
        media_type="application/pdf",
        filename=job.pdf_file_name or "video_study_notes.pdf",
    )
