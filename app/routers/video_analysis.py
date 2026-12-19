"""NotebookLM-style YouTube video analysis API.

Routes (mounted under /api/v1):
    POST /video/youtube/preview                 validate a URL and load metadata
    POST /video/analyses                        queue an analysis (no MP4 needed)
    GET  /video/analyses/{id}                   status + generated study material
    POST /video/analyses/{id}/transcript        paste text or upload SRT/VTT
    POST /video/analyses/{id}/retry             retry a failed analysis
    GET  /video/analyses/{id}/transcript        timestamped transcript
    POST /video/analyses/{id}/ask               ask AI about the video
    POST /video/analyses/{id}/questions         regenerate the question bank
    POST /video/analyses/{id}/export            build a PDF export
    GET  /video/analyses/{id}/export/{kind}     signed local PDF download
    GET  /video/history                         signed-in student's analyses

The analysis UUID is the access token, like the existing video study jobs.
A signed-in student also owns the analysis in their history.
"""

import asyncio
import logging
import re
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.dependencies import get_current_user, get_current_user_optional
from app.core.limiter import RATE_LIMITED, limiter
from app.models.user import User
from app.models.video_analysis import (
    ACTIVE_STATUSES,
    CONTENT_NOTES,
    CONTENT_QUESTIONS,
    CONTENT_SUMMARY,
    CONTENT_TOPICS,
    STATUS_COMPLETED,
    STATUS_FAILED,
    STATUS_NEEDS_TRANSCRIPT,
    STATUS_PENDING,
    VideoAnalysis,
    VideoChatMessage,
)
from app.services import report_storage
from app.services import video_analysis as va
from app.services import youtube as yt
from app.services.video_analysis import AnalysisError
from app.utils.security import generate_signed_url, verify_signed_url

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/video", tags=["video-analysis"])

EXPORT_PATH = "/api/v1/video/analyses/{analysis_id}/export/{kind}"
MAX_LANGUAGE_LEN = 40


class PreviewRequest(BaseModel):
    url: str = Field(..., min_length=5, max_length=600)


class AnalyzeRequest(BaseModel):
    url: str = Field(..., min_length=5, max_length=600)
    output_language: str = Field("English", max_length=MAX_LANGUAGE_LEN)
    subject: str = Field("", max_length=120)
    topic: str = Field("", max_length=160)
    course: str = Field("", max_length=120)
    stream: str = Field("", max_length=120)
    semester: str = Field("", max_length=40)
    questions: int = Field(10, ge=1, le=20)
    answer_depth: str = Field("standard", max_length=20)
    transcript_text: Optional[str] = Field(None, max_length=yt.MAX_TRANSCRIPT_CHARS)
    transcript_format: Optional[str] = Field(None, max_length=10)


class TranscriptRequest(BaseModel):
    transcript_text: str = Field(..., min_length=1, max_length=yt.MAX_TRANSCRIPT_CHARS)
    transcript_format: Optional[str] = Field(None, max_length=10)


class AskRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=1000)
    language: Optional[str] = Field(None, max_length=MAX_LANGUAGE_LEN)


class QuestionsRequest(BaseModel):
    language: Optional[str] = Field(None, max_length=MAX_LANGUAGE_LEN)
    depth: Optional[str] = Field(None, max_length=20)
    total: int = Field(10, ge=1, le=20)
    mcq: Optional[int] = Field(None, ge=0, le=10)
    short_answer: Optional[int] = Field(None, ge=0, le=10)
    long_answer: Optional[int] = Field(None, ge=0, le=10)
    conceptual: Optional[int] = Field(None, ge=0, le=10)
    numerical: Optional[int] = Field(None, ge=0, le=10)


class ExportRequest(BaseModel):
    kind: str = Field("complete", max_length=20)


def _clean_optional(value: Optional[str], limit: int) -> Optional[str]:
    text = re.sub(r"\s+", " ", value or "").strip()
    return text[:limit] or None


async def _get_analysis(db: AsyncSession, analysis_id: str) -> VideoAnalysis:
    analysis = (
        await db.execute(select(VideoAnalysis).where(VideoAnalysis.analysis_id == analysis_id))
    ).scalars().first()
    if analysis is None:
        raise HTTPException(status_code=404, detail="Video analysis not found.")
    return analysis


def _check_access(analysis: VideoAnalysis, user: Optional[User]) -> None:
    if analysis.user_id is not None and user is not None and analysis.user_id != user.id:
        raise HTTPException(status_code=403, detail="This video analysis belongs to another account.")


def _url_error_response(exc: Exception) -> HTTPException:
    if isinstance(exc, yt.InvalidYouTubeUrl):
        return HTTPException(status_code=422, detail=str(exc))
    if isinstance(exc, yt.VideoUnavailable):
        return HTTPException(status_code=422, detail=str(exc))
    if isinstance(exc, (yt.TransientYouTubeError, yt.YouTubeError)):
        return HTTPException(status_code=503, detail=str(exc))
    return HTTPException(status_code=422, detail="Could not read this YouTube link.")


@router.post("/youtube/preview", responses=RATE_LIMITED)
@limiter.limit("40/minute")
async def preview_youtube(request: Request, body: PreviewRequest):
    """Validate a YouTube URL server-side and return permitted metadata."""
    try:
        video_id = yt.extract_video_id(body.url)
        metadata = await yt.fetch_video_metadata(video_id)
    except Exception as exc:  # mapped to a clear HTTP error
        raise _url_error_response(exc)
    return {
        "video_id": video_id,
        "url": yt.normalize_youtube_url(body.url),
        "watch_url": yt.watch_url(video_id),
        "embed_url": yt.embed_url(video_id),
        "title": metadata.get("title") or "",
        "channel_name": metadata.get("channel_name") or "",
        "thumbnail_url": metadata.get("thumbnail_url") or "",
        "duration_seconds": metadata.get("duration_seconds"),
        "duration": yt.format_timestamp(metadata.get("duration_seconds")),
        "language": metadata.get("language") or "",
        "metadata_source": metadata.get("source") or "oembed",
        "transcript_available": False,
        "transcript_note": (
            "Paste the transcript or upload an SRT/VTT file. SmartPYQ tries the official YouTube "
            "captions API when you analyze, but YouTube only allows caption download for videos "
            "owned by the API project."
        ),
    }


@router.post("/analyses", status_code=202, responses=RATE_LIMITED)
@limiter.limit("10/minute;40/hour")
async def create_analysis(
    request: Request,
    body: AnalyzeRequest,
    db: AsyncSession = Depends(get_db),
    user: Optional[User] = Depends(get_current_user_optional),
):
    try:
        video_id = yt.extract_video_id(body.url)
    except yt.InvalidYouTubeUrl as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    output_language = _clean_optional(body.output_language, MAX_LANGUAGE_LEN) or "English"
    depth = (_clean_optional(body.answer_depth, 20) or "standard").lower()
    if depth not in va.ANSWER_DEPTHS:
        depth = "standard"
    subject = _clean_optional(body.subject, 120)
    topic = _clean_optional(body.topic, 160)
    course = _clean_optional(body.course, 120)
    stream = _clean_optional(body.stream, 120)
    semester = _clean_optional(body.semester, 40)

    # Validate a supplied transcript before creating the job so errors are clear.
    if body.transcript_text:
        try:
            segments, fmt = yt.parse_transcript(body.transcript_text, body.transcript_format)
            va._check_transcript_usable(segments)
        except yt.YouTubeError as exc:
            raise HTTPException(status_code=422, detail=str(exc))
        except AnalysisError as exc:
            raise HTTPException(status_code=422, detail=str(exc))

    # Idempotency: a signed-in student asking for the same video with the same
    # settings while an analysis is active or already complete reuses it.
    existing = None
    if user is not None:
        query = (
            select(VideoAnalysis)
            .where(
                VideoAnalysis.user_id == user.id,
                VideoAnalysis.youtube_video_id == video_id,
                VideoAnalysis.output_language == output_language,
                VideoAnalysis.subject == subject,
                VideoAnalysis.topic == topic,
                VideoAnalysis.requested_questions == body.questions,
                VideoAnalysis.status.in_([*ACTIVE_STATUSES, STATUS_COMPLETED]),
            )
            .order_by(VideoAnalysis.created_at.desc())
        )
        existing = (await db.execute(query)).scalars().first()
    if existing is not None:
        data = va.analysis_public(existing)
        data["duplicate"] = True
        return JSONResponse(status_code=200, content=data)

    analysis = VideoAnalysis(
        analysis_id=va.new_analysis_id(),
        user_id=user.id if user is not None else None,
        youtube_video_id=video_id,
        original_url=body.url.strip()[:500],
        normalized_url=yt.watch_url(video_id),
        title=None,
        thumbnail_url=f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg",
        output_language=output_language,
        subject=subject,
        topic=topic,
        course=course,
        stream=stream,
        semester=semester,
        requested_questions=body.questions,
        answer_depth=depth,
        status=STATUS_PENDING,
        progress=0,
        message="Queued. The worker will start shortly.",
    )
    db.add(analysis)
    await db.commit()
    await db.refresh(analysis)

    if body.transcript_text:
        try:
            await va.ingest_transcript_text(db, analysis, body.transcript_text, body.transcript_format)
        except (yt.YouTubeError, AnalysisError) as exc:
            raise HTTPException(status_code=422, detail=str(exc))

    data = va.analysis_public(analysis)
    data["duplicate"] = False
    return data


@router.get("/analyses/{analysis_id}")
async def get_analysis(
    analysis_id: str,
    db: AsyncSession = Depends(get_db),
    user: Optional[User] = Depends(get_current_user_optional),
):
    analysis = await _get_analysis(db, analysis_id)
    _check_access(analysis, user)
    data = va.analysis_public(analysis)
    if analysis.status == STATUS_COMPLETED:
        data["content"] = await va.load_all_content(db, analysis.id)
    else:
        data["content"] = {}
    return data


@router.post("/analyses/{analysis_id}/transcript", responses=RATE_LIMITED)
@limiter.limit("20/minute")
async def submit_transcript(
    analysis_id: str,
    request: Request,
    body: TranscriptRequest,
    db: AsyncSession = Depends(get_db),
    user: Optional[User] = Depends(get_current_user_optional),
):
    analysis = await _get_analysis(db, analysis_id)
    _check_access(analysis, user)
    running = [status for status in ACTIVE_STATUSES if status != STATUS_PENDING]
    if analysis.status in running:
        raise HTTPException(status_code=409, detail="This analysis is already running.")
    try:
        result = await va.ingest_transcript_text(db, analysis, body.transcript_text, body.transcript_format)
    except (yt.YouTubeError, AnalysisError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    analysis = await _get_analysis(db, analysis_id)
    data = va.analysis_public(analysis)
    data.update({"transcript_ingested": True, **result})
    return data


@router.post("/analyses/{analysis_id}/retry", responses=RATE_LIMITED)
@limiter.limit("10/minute")
async def retry_analysis_endpoint(
    analysis_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: Optional[User] = Depends(get_current_user_optional),
):
    analysis = await _get_analysis(db, analysis_id)
    _check_access(analysis, user)
    if analysis.status in ACTIVE_STATUSES:
        return va.analysis_public(analysis)
    if analysis.status == STATUS_NEEDS_TRANSCRIPT:
        raise HTTPException(status_code=409, detail="Paste the transcript or upload an SRT/VTT file first.")
    await va.retry_analysis(db, analysis)
    return va.analysis_public(analysis)


@router.get("/analyses/{analysis_id}/transcript")
async def get_transcript(
    analysis_id: str,
    db: AsyncSession = Depends(get_db),
    user: Optional[User] = Depends(get_current_user_optional),
):
    analysis = await _get_analysis(db, analysis_id)
    _check_access(analysis, user)
    segments = await va.load_segments(db, analysis.id)
    return {
        "analysis_id": analysis.analysis_id,
        "video_id": analysis.youtube_video_id,
        "language": analysis.language or "",
        "source": analysis.transcript_source or "",
        "timed": yt.has_real_timing(segments),
        "segments": va.transcript_public(segments, analysis.youtube_video_id),
    }


@router.post("/analyses/{analysis_id}/ask", responses=RATE_LIMITED)
@limiter.limit("30/minute")
async def ask_video(
    analysis_id: str,
    request: Request,
    body: AskRequest,
    db: AsyncSession = Depends(get_db),
    user: Optional[User] = Depends(get_current_user_optional),
):
    analysis = await _get_analysis(db, analysis_id)
    _check_access(analysis, user)
    segments = await va.load_segments(db, analysis.id)
    if not segments:
        raise HTTPException(
            status_code=409,
            detail="This video has no transcript yet. Paste the transcript or upload an SRT/VTT file first.",
        )
    previous = (
        await db.execute(
            select(VideoChatMessage)
            .where(VideoChatMessage.analysis_id == analysis.id)
            .order_by(VideoChatMessage.id.desc())
            .limit(6)
        )
    ).scalars().all()
    history = [{"role": row.role, "content": row.content} for row in reversed(previous)]
    language = _clean_optional(body.language, MAX_LANGUAGE_LEN) or analysis.output_language
    user_message = VideoChatMessage(
        analysis_id=analysis.id,
        user_id=user.id if user else None,
        role="user",
        content=body.question.strip(),
        source_references=[],
    )
    db.add(user_message)
    await db.commit()
    try:
        result = await va.answer_video_question(analysis, segments, body.question, language, history)
    except AnalysisError as exc:
        status_code = 503 if "busy" in str(exc).lower() or "timed out" in str(exc).lower() else 422
        raise HTTPException(status_code=status_code, detail=str(exc))
    except Exception:
        logger.exception("Video chat failed for %s", analysis_id)
        raise HTTPException(status_code=503, detail="The AI could not answer right now. Try again.")
    assistant = VideoChatMessage(
        analysis_id=analysis.id,
        user_id=user.id if user else None,
        role="assistant",
        content=result["answer"],
        source_references=result["sources"],
    )
    db.add(assistant)
    await db.commit()
    return {
        "analysis_id": analysis.analysis_id,
        "answer": result["answer"],
        "sufficient": result["sufficient"],
        "sources": result["sources"],
        "language": language,
    }


@router.post("/analyses/{analysis_id}/questions", responses=RATE_LIMITED)
@limiter.limit("10/minute;30/hour")
async def generate_questions_again(
    analysis_id: str,
    request: Request,
    body: QuestionsRequest,
    db: AsyncSession = Depends(get_db),
    user: Optional[User] = Depends(get_current_user_optional),
):
    analysis = await _get_analysis(db, analysis_id)
    _check_access(analysis, user)
    segments = await va.load_segments(db, analysis.id)
    if not segments:
        raise HTTPException(status_code=409, detail="This video has no transcript yet.")
    language = _clean_optional(body.language, MAX_LANGUAGE_LEN) or analysis.output_language
    depth = (_clean_optional(body.depth, 20) or analysis.answer_depth or "standard").lower()
    if depth not in va.ANSWER_DEPTHS:
        depth = "standard"
    if any(value is not None for value in (body.mcq, body.short_answer, body.long_answer, body.conceptual, body.numerical)):
        counts = {
            "mcq": body.mcq or 0,
            "short_answer": body.short_answer or 0,
            "long_answer": body.long_answer or 0,
            "conceptual": body.conceptual or 0,
            "numerical": body.numerical or 0,
        }
    else:
        counts = va.default_question_counts(body.total)
    try:
        result = await va.generate_question_set(
            segments, analysis, language, depth, counts, analysis.youtube_video_id
        )
    except AnalysisError as exc:
        status_code = 503 if "busy" in str(exc).lower() or "timed out" in str(exc).lower() else 422
        raise HTTPException(status_code=status_code, detail=str(exc))
    await va.save_content(db, analysis, CONTENT_QUESTIONS, result)
    return result


@router.post("/analyses/{analysis_id}/export", responses=RATE_LIMITED)
@limiter.limit("20/hour")
async def export_analysis(
    analysis_id: str,
    request: Request,
    body: ExportRequest,
    db: AsyncSession = Depends(get_db),
    user: Optional[User] = Depends(get_current_user_optional),
):
    analysis = await _get_analysis(db, analysis_id)
    _check_access(analysis, user)
    kind = (body.kind or "complete").lower()
    if kind not in va.EXPORT_KINDS:
        raise HTTPException(status_code=422, detail="Choose one of: complete, summary, notes, questions, revision.")
    if analysis.status != STATUS_COMPLETED:
        raise HTTPException(status_code=409, detail="Finish the analysis before exporting a PDF.")
    content_all = await va.load_all_content(db, analysis.id)
    required = {
        "summary": CONTENT_SUMMARY,
        "notes": CONTENT_NOTES,
        "questions": CONTENT_QUESTIONS,
        "revision": CONTENT_NOTES,
        "complete": CONTENT_SUMMARY,
    }[kind]
    if not content_all.get(required):
        raise HTTPException(status_code=409, detail="The study material for this export is not ready yet.")
    try:
        pdf = await asyncio.to_thread(va.build_export_pdf, analysis, kind, content_all)
        issues = await asyncio.to_thread(va.validate_export_pdf, pdf, analysis.title or "")
    except Exception:
        logger.exception("Video analysis PDF failed for %s", analysis_id)
        raise HTTPException(status_code=500, detail="The PDF could not be built. Try again.")
    if issues:
        logger.warning("Video export PDF validation failed for %s: %s", analysis_id, issues)
        raise HTTPException(status_code=500, detail="The PDF did not pass its layout check. Try again.")
    stored = await report_storage.save_report(f"video-analysis-{analysis.analysis_id}-{kind}", pdf)
    analysis.pdf_key = stored["key"]
    analysis.pdf_provider = stored["provider"]
    analysis.pdf_kind = kind
    analysis.pdf_file_name = f"smartpyq_{kind}_{analysis.youtube_video_id}.pdf"
    await db.commit()

    ttl = int(getattr(settings, "REPORT_URL_TTL_SECONDS", 900) or 900)
    if stored["provider"] == "supabase":
        try:
            url = await asyncio.to_thread(report_storage.signed_url_for_key, stored["key"], ttl)
        except Exception:
            raise HTTPException(status_code=503, detail="The PDF was saved but its download link could not be signed.")
        download = {"url": url, "provider": "supabase", "ttl_seconds": ttl}
    else:
        path = EXPORT_PATH.format(analysis_id=analysis.analysis_id, kind=kind)
        download = {"url": generate_signed_url(path, ttl), "provider": "local", "ttl_seconds": ttl}
    return {"kind": kind, "label": va.EXPORT_KINDS[kind], "download": download}


@router.get("/analyses/{analysis_id}/export/{kind}")
async def download_export(
    analysis_id: str,
    kind: str,
    expires: int = Query(..., ge=0),
    signature: str = Query(..., min_length=8, max_length=128),
    db: AsyncSession = Depends(get_db),
):
    analysis = await _get_analysis(db, analysis_id)
    if kind not in va.EXPORT_KINDS or not analysis.pdf_key or analysis.pdf_kind != kind:
        raise HTTPException(status_code=404, detail="PDF not found.")
    path = EXPORT_PATH.format(analysis_id=analysis_id, kind=kind)
    if not verify_signed_url(path, expires, signature):
        raise HTTPException(status_code=403, detail="This download link is invalid or has expired.")
    if analysis.pdf_provider == "supabase":
        raise HTTPException(status_code=409, detail="This PDF is served by its signed storage link.")
    try:
        file_path = report_storage.local_download_path(analysis.pdf_key)
    except ValueError:
        raise HTTPException(status_code=404, detail="PDF not found.")
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="PDF file is missing.")
    return FileResponse(
        file_path,
        media_type="application/pdf",
        filename=analysis.pdf_file_name or "smartpyq_video_study_material.pdf",
    )


@router.get("/history", responses=RATE_LIMITED)
@limiter.limit("60/minute")
async def analysis_history(
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    items = await va.history_for_user(db, user.id, limit=30)
    return {"items": items, "count": len(items)}
