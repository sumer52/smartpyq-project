"""Turn question-paper text into inspectable question units.

This is a thin, typed layer over the existing :mod:`app.services.question_structure`
parser.  The parser already handles sections, sub-questions, internal OR choices
and page continuation.  Here we add:

- a stable ``question_id`` shape for the reviewed/benchmark corpus;
- diagram/table dependency flags instead of silently dropping them;
- math preservation checks (LaTeX snippets are kept verbatim);
- page provenance fields supplied by the caller.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional

from app.services.question_structure import (
    StructuredQuestion,
    parse_question_paper,
)

_DIAGRAM_RE = re.compile(
    r"\b(diagram|figure|graph|table|shown below|given below|plot|circuit|flow ?chart|map)\b",
    re.I,
)
_MATH_RE = re.compile(
    r"[$\\]|\b\d+\s*[\+\-\u00d7*/^=]\s*\d+\b|\b(x|y|z|n)\s*\^?\d"
)


@dataclass
class SegmentedQuestion:
    """One question or sub-question with its provenance."""

    question_id: str
    paper_key: str
    page_start: int
    page_end: int
    section: str
    question_no: str
    subpart: str
    choice_group: str
    option_label: str
    marks: Optional[int]
    raw_text: str
    reviewed_text: str
    normalized_text: str
    topic_label: Optional[str]
    needs_visual_review: bool
    latex: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "question_id": self.question_id,
            "paper_key": self.paper_key,
            "page_start": self.page_start,
            "page_end": self.page_end,
            "section": self.section,
            "question_no": self.question_no,
            "subpart": self.subpart,
            "choice_group": self.choice_group,
            "option_label": self.option_label,
            "marks": self.marks,
            "raw_text": self.raw_text,
            "reviewed_text": self.reviewed_text,
            "normalized_text": self.normalized_text,
            "topic_label": self.topic_label,
            "needs_visual_review": self.needs_visual_review,
            "latex": self.latex,
            "warnings": self.warnings,
        }


def _normalized(text: str) -> str:
    from app.ai.normalization.core import normalize_text
    return normalize_text(text)


def _topic(text: str) -> Optional[str]:
    from app.services.question_extractor import guess_topic
    return guess_topic(text)


def segment_text(
    text: str,
    paper_key: str,
    page_start: int = 1,
    page_end: int = 1,
) -> List[SegmentedQuestion]:
    """Parse paper text into ordered question units."""
    parsed = parse_question_paper(text)
    units: List[SegmentedQuestion] = []
    for index, question in enumerate(parsed.questions, start=1):
        text_value = (question.text or "").strip()
        if not text_value:
            continue
        warnings: List[str] = []
        if _DIAGRAM_RE.search(text_value):
            warnings.append("references a diagram/table; keep the original image")
        if question.marks is None:
            warnings.append("no marks detected for this item")
        units.append(
            SegmentedQuestion(
                question_id=f"{paper_key}:q{index:03d}",
                paper_key=paper_key,
                page_start=page_start,
                page_end=page_end,
                section=question.section,
                question_no=question.number,
                subpart=question.sub_label,
                choice_group=question.choice_group,
                option_label=question.option_label,
                marks=question.marks,
                raw_text=text_value,
                reviewed_text=text_value,
                normalized_text=_normalized(text_value),
                topic_label=_topic(text_value),
                needs_visual_review=bool(_DIAGRAM_RE.search(text_value)),
                latex=list(question.latex),
                warnings=warnings,
            )
        )
    return units


def to_question_unit(question: StructuredQuestion, paper_key: str, page: int = 1) -> dict:
    """Convert one parser record to the roadmap's QuestionUnit contract."""
    unit = SegmentedQuestion(
        question_id=f"{paper_key}:{question.number}",
        paper_key=paper_key,
        page_start=page,
        page_end=page,
        section=question.section,
        question_no=question.number,
        subpart=question.sub_label,
        choice_group=question.choice_group,
        option_label=question.option_label,
        marks=question.marks,
        raw_text=question.text,
        reviewed_text=question.text,
        normalized_text=_normalized(question.text),
        topic_label=_topic(question.text),
        needs_visual_review=bool(_DIAGRAM_RE.search(question.text or "")),
        latex=list(question.latex),
    )
    return unit.to_dict()
