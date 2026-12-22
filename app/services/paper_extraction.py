"""Searchable-text extraction for an uploaded paper, after the response.

PDF parsing and OCR are the slowest part of an upload (seconds to minutes for a
scanned paper) and used to run inside the upload request, which pushed the
request past client and proxy timeouts. The paper is persisted and confirmed
first; this task then fills in ``extracted_text`` for search indexing.

Failures here are contained: the paper stays stored and visible, it just has no
full-text index entry. Every step logs a reason and never touches the request's
transaction.
"""

from __future__ import annotations

import asyncio
import logging
import os
import tempfile

from sqlalchemy import update

from app.core.database import AsyncSessionLocal
from app.models.paper import Paper
from app.services.document_analyzer import analyze_document

logger = logging.getLogger(__name__)

# The papers.extracted_text column feeds search; the analyzer's own cap keeps
# this in step with what was stored before the extraction moved here.
MAX_INDEX_CHARS = 10000


def _classify_reason(exc: Exception) -> str:
    """Short, safe label for why extraction produced nothing."""
    text = str(exc).lower()
    if "ocr is disabled" in text:
        return "ocr_disabled"
    if "could not extract any text" in text or "no text" in text:
        return "no_readable_text"
    if "timeout" in text:
        return "timeout"
    return type(exc).__name__


async def extract_text_in_background(paper_id: int, file_data: bytes, filename: str) -> None:
    """Analyze an already-stored upload and save its text for search."""
    if not file_data:
        logger.warning("text_extraction_skipped paper_id=%s reason=no_bytes", paper_id)
        return

    suffix = os.path.splitext(filename or "")[1].lower() or ".bin"
    fd, path = tempfile.mkstemp(suffix=suffix)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(file_data)

        try:
            analysis = await asyncio.to_thread(analyze_document, path, filename)
        except Exception as exc:  # noqa: BLE001 - never lose the upload over this
            logger.warning(
                "text_extraction_failed paper_id=%s reason=%s",
                paper_id, _classify_reason(exc),
            )
            return

        if not analysis.success or not (analysis.raw_text or "").strip():
            logger.info(
                "text_extraction_empty paper_id=%s reason=%s",
                paper_id, _classify_reason(Exception(analysis.error or "")),
            )
            return

        text = analysis.raw_text[:MAX_INDEX_CHARS]
        try:
            async with AsyncSessionLocal() as session:
                await session.execute(
                    update(Paper).where(Paper.id == paper_id).values(extracted_text=text)
                )
                await session.commit()
            # Do not wait for manual PYQ analysis to make approved content
            # useful in chat. For pending uploads this function is a no-op
            # until the moderator approves the paper.
            from app.services.approved_index import index_approved_paper
            await index_approved_paper(paper_id, raw_text=analysis.raw_text)
            logger.info(
                "text_extraction_ok paper_id=%s chars=%s questions=%s",
                paper_id, len(text), len(analysis.questions or []),
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "text_extraction_store_failed paper_id=%s error=%s",
                paper_id, type(exc).__name__,
            )
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
