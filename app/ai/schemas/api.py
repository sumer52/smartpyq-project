"""Pydantic request models and shared response shapes for /api/v1/ai.

Response payloads are plain dicts with these keys so the React page can rely on
a stable shape while the underlying rows stay free to add fields.
"""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class SourceRef(BaseModel):
    question_id: Optional[str] = None
    paper_id: Optional[int] = None
    paper_key: Optional[str] = None
    paper_title: Optional[str] = None
    page: Optional[int] = None
    year: Optional[int] = None


class AskRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=500)
    subject: Optional[str] = None
    semester: Optional[str] = None
    years: Optional[List[int]] = None
    paper_ids: Optional[List[int]] = None


class SummaryRequest(BaseModel):
    subject: Optional[str] = None
    semester: Optional[str] = None
    years: Optional[List[int]] = None
    paper_ids: Optional[List[int]] = None
    year_a: Optional[int] = None
    year_b: Optional[int] = None
