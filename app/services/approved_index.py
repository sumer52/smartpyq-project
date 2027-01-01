"""Automatically index newly approved question papers for SmartPYQ retrieval.

No fine-tuning or model training is required. The database is the live source
of truth; publication schedules indexing and a small periodic sweep recovers
missed jobs after a free Render instance restarts. Private papers never enter
this public study index.
"""
from __future__ import annotations

import asyncio
import logging
import os
import time
from sqlalchemy import select, exists
from app.core.database import AsyncSessionLocal
from app.core.config import settings
from app.core.db_connection import is_neon_url
from app.models.paper import Paper, PaperStatus
from app.models.question import Question
from app.services.paper_provenance import demo_catalog_sql_condition, is_demo_catalog_paper
from app.services.question_extractor import extract_questions_from_text

logger = logging.getLogger(__name__)
_index_lock = asyncio.Lock()
_last_failed = {}
RETRY_SECONDS = 15 * 60
SWEEP_SECONDS = 120
NEON_SWEEP_SECONDS = 30 * 60
BATCH_SIZE = 3


def sweep_interval() -> int:
    # Approval still triggers immediate indexing; recovery sweeps should
    # not keep a free Neon compute awake continuously.
    return NEON_SWEEP_SECONDS if is_neon_url(settings.DATABASE_URL) else SWEEP_SECONDS


async def index_approved_paper(paper_id: int, raw_text: str | None = None, *, session_factory=None) -> int:
    """Index one approved paper once. Recheck approval and existing rows before writing."""
    from app.services.analysis_service import _resolve_pdf_path, store_question_rows
    from app.services.document_analyzer import analyze_document
    factory = session_factory or AsyncSessionLocal
    async with _index_lock:
        try:
            async with factory() as db:
                paper = await db.get(Paper, paper_id)
                if not paper or paper.status != PaperStatus.APPROVED:
                    return 0
                # Demo-catalog placeholders have no real questions to index.
                if is_demo_catalog_paper(paper):
                    return 0
                if (await db.execute(select(Question.id).where(Question.paper_id == paper_id).limit(1))).scalar_one_or_none():
                    _last_failed.pop(paper_id, None)
                    return 0
                # The upload task already has full OCR text. For existing or
                # newly approved files, prefer the original PDF (including OCR)
                # instead of the shortened search snippet.
                if not raw_text:
                    path, temporary = await asyncio.to_thread(_resolve_pdf_path, paper)
                    if path:
                        try:
                            doc = await asyncio.to_thread(analyze_document, path, paper.file_name or "")
                            if doc.success:
                                raw_text = doc.raw_text
                        finally:
                            if temporary:
                                try:
                                    os.remove(path)
                                except OSError:
                                    pass
                    if not raw_text:
                        # A short, complete stored text can rescue OCR when
                        # storage is temporarily unavailable. A 10k truncated
                        # snippet is insufficient for a complete paper index.
                        stored = paper.extracted_text or ""
                        if len(stored) < 10000:
                            raw_text = stored
                extracted = await asyncio.to_thread(extract_questions_from_text, raw_text or "")
                if not extracted:
                    _last_failed[paper_id] = time.monotonic()
                    logger.warning("approved_index_empty paper_id=%s", paper_id)
                    return 0
                count = await store_question_rows(db, paper, extracted, approved_only=True)
                await db.commit()
                if count:
                    _last_failed.pop(paper_id, None)
                    from app.utils.cache import app_cache
                    app_cache.clear_prefix("repeated_q:")
                    logger.info("approved_index_ready paper_id=%s questions=%s", paper_id, count)
                return count
        except Exception as exc:
            _last_failed[paper_id] = time.monotonic()
            logger.warning("approved_index_failed paper_id=%s reason=%s", paper_id, type(exc).__name__)
            return 0


async def index_missing_approved(*, session_factory=None, limit=BATCH_SIZE):
    """Bounded recovery sweep. Old failures are retried without blocking new uploads."""
    factory = session_factory or AsyncSessionLocal
    async with factory() as db:
        pending = (await db.execute(
            select(Paper.id)
            .where(Paper.status == PaperStatus.APPROVED,
                   ~demo_catalog_sql_condition(Paper),
                   ~exists(select(Question.id).where(Question.paper_id == Paper.id)))
            .order_by(Paper.approved_at.desc().nullslast(), Paper.id.desc())
        )).scalars().all()
    retryable = [pid for pid in pending if time.monotonic() - _last_failed.get(pid, -RETRY_SECONDS) >= RETRY_SECONDS]
    for pid in retryable[:limit]:
        await index_approved_paper(pid, session_factory=factory)


async def approved_index_loop():
    # Run alongside the app, not inside the startup readiness transaction.
    # Let the production worker warm up before background OCR competes with requests.
    await asyncio.sleep(90 if is_neon_url(settings.DATABASE_URL) else 5)
    while True:
        try:
            await index_missing_approved(limit=1 if is_neon_url(settings.DATABASE_URL) else BATCH_SIZE)
        except Exception as exc:
            logger.warning("approved_index_sweep_failed reason=%s", type(exc).__name__)
        await asyncio.sleep(sweep_interval())
