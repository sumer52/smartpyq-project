"""SmartPYQ AI Study Assistant.

A tool-assisted, retrieval-grounded assistant built on the existing data:

* ``search_papers``       -> approved papers from the real ``papers`` table
* ``search_repeats``      -> repeated-question groups from extracted questions
* ``topic_coverage``      -> observed topic counts for the same corpus
* ``stream_answer``       -> the configured LLM (Gemini/OpenAI), grounded in
                             the tool results above
* ``build_pdf``           -> a real A4 PDF built with PyMuPDF

Nothing here invents papers, questions or counts. When the corpus is empty the
stream says so explicitly. When no AI provider is configured, the stream still
returns the retrieved papers/groups plus a clear notice.

The endpoint is stateless: no chat rows are written.
"""

import asyncio
import hashlib
import io
import json
import logging
import re
from typing import Any, AsyncGenerator, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.utils.sse import sse_response

from app.ai.analytics.repetition import load_corpus, repeat_groups, topic_coverage
from app.core.database import get_db
from app.core.dependencies import get_current_user_optional
from app.models.user import User
from app.utils.cache import app_cache
from app.core.limiter import RATE_LIMITED, limiter
from app.models.paper import Paper, PaperStatus
from app.models.study_report import JOB_COMPLETED, StudyReportJob
from app.services.report_jobs import enqueue_report, job_public
from app.services.report_storage import build_download_link
from app.services.study_report import (
    SYSTEM_PROMPT,
    build_report_pdf,
    report_filename,
    write_answers,
)
from app.utils.security import verify_signed_url

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/assistant", tags=["assistant"])

MAX_MESSAGE = 4000
DEFAULT_PAPER_LIMIT = 12
MAX_REPEAT_GROUPS = 100
# Requests for 20/74/75/100 questions are valid. The cap only protects the
# process from unbounded payloads; answers are still written a few at a time.
MAX_ANSWER_QUESTIONS = 100
ANSWER_CONCURRENCY = 3
# A study PDF writes every missing answer before it can finish. Five at a time
# kept an eleven-question report near 65s; three at a time took much longer.
REPORT_ANSWER_CONCURRENCY = 5
ANALYSIS_TTL_SECONDS = 600


# ---------------------------------------------------------------------------
# Request models
# ---------------------------------------------------------------------------

class AssistantContext(BaseModel):
    university: Optional[str] = None
    course: Optional[str] = None
    stream: Optional[str] = None
    semester: Optional[str] = None
    subject: Optional[str] = None
    year: Optional[int] = None
    marks: Optional[int] = None
    count: Optional[int] = None
    # "Question 75" (a specific item) is different from "75 questions" (a count).
    question_number: Optional[int] = None
    exam_type: Optional[str] = None


class AssistantRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=MAX_MESSAGE)
    context: AssistantContext = Field(default_factory=AssistantContext)
    # Prior turns are used only for this request; nothing is persisted.
    history: List[Dict[str, str]] = Field(default_factory=list)


class AnswerItem(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    marks: Optional[int] = Field(None, ge=1, le=50)


class AnswersRequest(BaseModel):
    questions: List[AnswerItem] = Field(..., min_length=1, max_length=MAX_ANSWER_QUESTIONS)
    context: AssistantContext = Field(default_factory=AssistantContext)


class ReportAnswer(BaseModel):
    question: str
    answer: str = ""
    marks: Optional[int] = None
    section: Optional[str] = None
    # Analysis-mode evidence. Ignored in answers/questions mode.
    years: List[int] = Field(default_factory=list)
    distinct_papers: Optional[int] = None


class ReportRequest(BaseModel):
    title: str = Field("SmartPYQ Study Report", max_length=200)
    context: AssistantContext = Field(default_factory=AssistantContext)
    questions: List[ReportAnswer] = Field(default_factory=list)
    notes: List[str] = Field(default_factory=list)
    # answers (default) | questions (no answers) | analysis (repeat evidence)
    mode: str = Field("answers", pattern=r"^(answers|questions|analysis)$")
    # Optional section filter, e.g. ["A"] or ["Part B"].
    sections: List[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Context extraction (deterministic; values are validated against the DB)
# ---------------------------------------------------------------------------

_STREAM_PATTERNS = [
    (r"\bb\.?\s*sc\b|\bbsc\b", "B.Sc"),
    (r"\bb\.?\s*com\b|\bbcom\b", "B.Com"),
    (r"\bbca\b", "BCA"),
    (r"\bbba\b", "BBA"),
    (r"\bb\.?\s*s\.?\s*c\.?\s*s\b", "B.Sc"),
]

# Subject names in student messages, including ones that are not in the library
# yet. Without this, "Mathematics" was dropped and the assistant analysed every
# subject (Computer Science papers appeared in a maths answer).
_SUBJECT_ALIASES = [
    (r"\bcomputer\s+science\b|\bc\.?\s*s\.?\b", "Computer Science"),
    (r"\bdata\s+structures?\b", "Data Structures"),
    (r"\boperating\s+systems?\b|\bos\b", "Operating Systems"),
    (r"\bcomputer\s+networks?\b", "Computer Networks"),
    (r"\bsoftware\s+engineering\b", "Software Engineering"),
    (r"\bdata\s*bases?\b|\bdbms\b", "Database Management Systems"),
    (r"\bmathematics\b|\bmaths?\b", "Mathematics"),
    (r"\bstatistics\b", "Statistics"),
    (r"\bphysics\b", "Physics"),
    (r"\bchemistry\b", "Chemistry"),
    (r"\bbotany\b", "Botany"),
    (r"\bzoology\b", "Zoology"),
    (r"\beconomics\b", "Economics"),
    (r"\bcommerce\b", "Commerce"),
    (r"\baccountancy\b|\baccounts\b", "Accountancy"),
    (r"\benglish\b", "English"),
    (r"\bhistory\b", "History"),
    (r"\bgeography\b", "Geography"),
    (r"\bpsychology\b", "Psychology"),
    (r"\bsociology\b", "Sociology"),
    (r"\bpolitical\s+science\b", "Political Science"),
]

_SEM_RE = re.compile(r"(?:semester|sem)\.?\s*([1-8])|([1-8])(?:st|nd|rd|th)\s+semester", re.I)
_YEAR_RE = re.compile(r"\b(20[0-2]\d)\b")
_MARKS_RE = re.compile(r"\b(\d{1,2})\s*[- ]?\s*marks?\b", re.I)
# "75 questions", "100 Computer Science questions", "20 important questions".
# The lookahead allows a few words between the number and the word
# "questions"; "question 75" has no following "questions" and is parsed
# separately as a specific item.
_COUNT_RE = re.compile(r"\b(\d{1,3})\b(?=[^.!?\n]{0,48}\bquestions?\b)", re.I)
# "question 75", "q. 75", "question number 75" — but not "75 questions".
_QUESTION_NUMBER_RE = re.compile(
    r"\b(?:question|ques|q)\s*(?:number|no|#|\.)?\s*(\d{1,3})\b(?!\s*questions?)",
    re.I,
)
_UNIVERSITY_RE = re.compile(r"\b([A-Za-z][A-Za-z .&'-]{2,40}?\s+university)\b", re.I)
_EXAM_TYPE_RE = re.compile(r"\b(final|end\s*sem|mid\s*sem|internal|quiz|practical)s?\b", re.I)


def _clean(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    value = value.strip()
    return value or None


def parse_semester(text: str) -> Optional[str]:
    match = _SEM_RE.search(text or "")
    if not match:
        return None
    digit = match.group(1) or match.group(2)
    return f"sem{int(digit)}" if digit else None


def parse_year(text: str) -> Optional[int]:
    match = _YEAR_RE.search(text or "")
    return int(match.group(1)) if match else None


def parse_marks(text: str) -> Optional[int]:
    match = _MARKS_RE.search(text or "")
    return int(match.group(1)) if match else None


def parse_count(text: str) -> Optional[int]:
    match = _COUNT_RE.search(text or "")
    return int(match.group(1)) if match else None


def parse_question_number(text: str) -> Optional[int]:
    """A specific question number, never a count (\"answer question 75\")."""
    match = _QUESTION_NUMBER_RE.search(text or "")
    return int(match.group(1)) if match else None


def parse_university(text: str) -> Optional[str]:
    match = _UNIVERSITY_RE.search(text or "")
    if not match:
        return None
    value = " ".join(match.group(1).split())
    return value[:80]


def parse_exam_type(text: str) -> Optional[str]:
    match = _EXAM_TYPE_RE.search(text or "")
    if not match:
        return None
    return " ".join(match.group(1).lower().split())


# Words that are never a subject on their own (fillers around a subject name).
_SUBJECT_FILLER = {
    "the", "a", "an", "my", "our", "this", "that", "these", "those", "for", "in",
    "of", "on", "at", "with", "about", "from", "to", "and", "or", "please",
    "show", "give", "find", "get", "list", "tell", "me", "us", "i", "am", "is",
    "are", "was", "asking", "ask", "need", "want", "study", "studying", "all",
    "some", "any", "current", "available", "important", "previous", "year", "years",
    "old", "last", "question", "questions", "exam", "exams", "paper", "papers",
    "subject", "subjects", "syllabus", "semester", "sem", "unit", "chapter", "topic",
    "same", "report", "reports", "note", "notes", "help", "answer", "answers",
    "summary", "analysis", "pdf", "document", "file", "test", "quiz", "final", "mid",
    "term", "online", "new", "full", "complete",
    "repeat", "repeated", "repeats", "frequent", "frequently", "common", "commonly",
    "often", "most", "top", "best", "latest", "recent", "expected", "likely",
    "uploaded", "approved", "downloaded", "material", "materials", "booklet",
    "quick", "short", "long", "sample", "model",
}

# Catch a subject name that appears before a trigger word. This reads any
# subject ("Cost Accounting papers", "Microbiology sem 4"), not only a list.
_SUBJECT_PATTERNS = [
    r"\bsubject\s*(?:is|are|:|-)?\s*([A-Za-z][A-Za-z&.\-'/]*(?:\s+[A-Za-z][A-Za-z&.\-'/]*){0,3})",
    r"\b([A-Za-z][A-Za-z&.\-'/]*(?:\s+[A-Za-z][A-Za-z&.\-'/]*){0,3})\s+(?:papers?|subjects?|syllabus)\b",
    r"\b(?:for|in|about|regarding)\s+([A-Za-z][A-Za-z&.\-'/]*(?:\s+[A-Za-z][A-Za-z&.\-'/]*){0,3})\s+(?:sem\s*\d|semester|papers?|subject)\b",
    r"\b([A-Za-z][A-Za-z&.\-'/]*(?:\s+[A-Za-z][A-Za-z&.\-'/]*){0,3})\s+(?:sem\s*\d|semester\s*\d)\b",
    r"\b(?:asking|ask)\s+(?:about|for|regarding)?\s*([A-Za-z][A-Za-z&.\-'/]*(?:\s+[A-Za-z][A-Za-z&.\-'/]*){0,3})",
]


def _clean_subject_phrase(phrase: str) -> Optional[str]:
    """Trim filler words from a captured phrase, or reject it."""
    words = [w for w in re.split(r"\s+", (phrase or "").strip(" ,.-/")) if w]
    words = [w for w in words if not re.fullmatch(r"sem\d+|\d+(?:st|nd|rd|th)?", w, re.I)]
    while words and words[0].lower() in _SUBJECT_FILLER:
        words.pop(0)
    while words and words[-1].lower() in _SUBJECT_FILLER:
        words.pop()
    if not words:
        return None
    if any(ch.isdigit() for ch in "".join(words)):
        return None
    words = words[-3:]
    return " ".join(
        w.upper() if len(w) <= 4 and w.isupper() else w[:1].upper() + w[1:]
        for w in words
    )


def parse_subject(text: str, subject_names: Optional[List[str]] = None) -> Optional[str]:
    """Find a subject name in the message, even if the library has none."""
    lowered = (text or "").lower()
    known = {name.lower(): name for name in (subject_names or []) if name}

    # "subject is Organic Chemistry" wins over the short alias "Chemistry".
    for pattern in _SUBJECT_PATTERNS[:1]:
        for match in re.finditer(pattern, text or "", re.I):
            cleaned = _clean_subject_phrase(match.group(1))
            if cleaned:
                return known.get(cleaned.lower(), cleaned)

    for pattern, label in _SUBJECT_ALIASES:
        if re.search(pattern, lowered):
            return known.get(label.lower(), label)

    for pattern in _SUBJECT_PATTERNS[1:]:
        for match in re.finditer(pattern, text or "", re.I):
            cleaned = _clean_subject_phrase(match.group(1))
            if cleaned:
                return known.get(cleaned.lower(), cleaned)
    return None


def parse_stream(text: str) -> Optional[str]:
    lowered = (text or "").lower()
    for pattern, label in _STREAM_PATTERNS:
        if re.search(pattern, lowered):
            return label
    return None


def merge_context(
    message: str,
    provided: AssistantContext,
    subject_names: List[str],
    history: Optional[List[Dict[str, str]]] = None,
) -> Dict[str, Any]:
    """Explicit text in this message wins; otherwise keep the prior context.

    Subjects are matched against the subjects that actually exist in the DB,
    so a new subject only appears when the library really has it.
    """
    merged: Dict[str, Any] = {
        "university": _clean(provided.university),
        "course": _clean(provided.course),
        "stream": _clean(provided.stream),
        "semester": _clean(provided.semester),
        "subject": _clean(provided.subject),
        "year": provided.year,
        "marks": provided.marks,
        "count": provided.count,
        "question_number": provided.question_number,
        "exam_type": _clean(provided.exam_type),
    }
    lowered = (message or "").lower()
    for name in subject_names:
        if name and name.lower() in lowered:
            merged["subject"] = name
            break
    else:
        # Not in the library (e.g. Mathematics): keep the name the student said.
        # Dropping it made the search run across every subject.
        detected_subject = parse_subject(message, subject_names)
        if detected_subject:
            merged["subject"] = detected_subject
    semester = parse_semester(message)
    if semester:
        merged["semester"] = semester
    year = parse_year(message)
    if year:
        merged["year"] = year
    stream = parse_stream(message)
    if stream:
        merged["stream"] = stream
    marks = parse_marks(message)
    if marks:
        merged["marks"] = marks
    count = parse_count(message)
    if count:
        merged["count"] = count
    question_number = parse_question_number(message)
    if question_number:
        merged["question_number"] = question_number
    university = parse_university(message)
    if university:
        merged["university"] = university
    exam_type = parse_exam_type(message)
    if exam_type:
        merged["exam_type"] = exam_type

    # Follow-ups such as "the repeated questions from those papers" carry no
    # subject of their own. When the client sent no context, reuse the subject
    # and semester from the last user turn that named one.
    if not provided.subject and not merged.get("subject") and history and re.search(
        r"\b(those|these|that|this|them|it|same|such)\b", lowered
    ):
        for turn in reversed(history):
            if turn.get("role") != "user":
                continue
            earlier = turn.get("content") or ""
            found = next((name for name in subject_names if name and name.lower() in earlier.lower()), None) or parse_subject(earlier, subject_names)
            if found:
                merged["subject"] = found
                merged["semester"] = merged.get("semester") or parse_semester(earlier)
                merged["year"] = merged.get("year") or parse_year(earlier)
                break
    return merged


def detect_intents(message: str) -> List[str]:
    lowered = (message or "").lower()
    intents: List[str] = []
    if re.search(r"\b(papers?|pyq|question paper|previous[- ]year)\b", lowered):
        intents.append("papers")
    if re.search(r"\b(repeat|repeated|frequent|pattern|important question)", lowered):
        intents.append("repeats")
    if re.search(r"\b(topics?|coverage)\b", lowered):
        intents.append("topics")
    if re.search(r"\b(answer|answers|solution|explain|derive|prove)\b", lowered):
        intents.append("answers")
    if re.search(r"\b(practice|quiz|test me|ask me)\b", lowered):
        intents.append("practice")
    if re.search(r"\b(pdf|report|booklet|download)\b", lowered):
        intents.append("report")
    return intents


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------

async def get_known_subjects(db: AsyncSession) -> List[str]:
    rows = await db.execute(
        select(Paper.subject)
        .where(Paper.status == PaperStatus.APPROVED)
        .distinct()
        .order_by(Paper.subject.asc())
    )
    return [row[0] for row in rows.all() if row[0]]


def _paper_card(paper: Paper) -> Dict[str, Any]:
    return {
        "id": paper.id,
        "title": paper.title,
        "subject": paper.subject,
        "university": paper.university or "",
        "course": paper.course or "",
        "stream": paper.stream or "",
        "specialization": paper.specialization or "",
        "semester": paper.semester or "",
        "year": paper.year,
        "exam_type": paper.exam_type.value if paper.exam_type else "",
        "download_count": paper.download_count or 0,
        "has_file": bool(paper.file_url),
        "preview_url": f"/paper/{paper.id}",
        "download_url": f"/api/v1/papers/{paper.id}/download",
    }


async def search_papers(
    db: AsyncSession,
    context: Dict[str, Any],
    query: Optional[str] = None,
    limit: int = DEFAULT_PAPER_LIMIT,
    text: Optional[str] = None,
) -> List[Dict[str, Any]]:
    conditions = [Paper.status == PaperStatus.APPROVED]
    if context.get("subject"):
        conditions.append(Paper.subject.ilike(f"%{context['subject']}%"))
    if context.get("semester"):
        conditions.append(Paper.semester.ilike(f"%{context['semester']}%"))
    if context.get("year"):
        conditions.append(Paper.year == int(context["year"]))
    if context.get("stream"):
        conditions.append(Paper.stream.ilike(f"%{context['stream']}%"))
    if context.get("university"):
        conditions.append(Paper.university.ilike(f"%{context['university']}%"))
    # Explicit free-text search (the /papers endpoint). The stream passes the
    # whole student message as ``query``, so it must not be used as a filter.
    if text and text.strip():
        term = f"%{text.strip()}%"
        conditions.append(
            Paper.title.ilike(term) | Paper.subject.ilike(term) | Paper.stream.ilike(term)
        )

    rows = (
        await db.execute(
            select(Paper)
            .where(*conditions)
            .order_by(Paper.year.desc(), Paper.created_at.desc())
            .limit(max(1, min(limit, 50)))
        )
    ).scalars().all()

    # A free-text query (no usable metadata filters) falls back to the same
    # matching the public search box uses.
    if not rows and query and not any(context.get(k) for k in ("subject", "semester", "stream", "year")):
        term = f"%{query.strip()}%"
        rows = (
            await db.execute(
                select(Paper)
                .where(
                    Paper.status == PaperStatus.APPROVED,
                    Paper.title.ilike(term) | Paper.subject.ilike(term) | Paper.stream.ilike(term),
                )
                .order_by(Paper.year.desc())
                .limit(max(1, min(limit, 50)))
            )
        ).scalars().all()
    return [_paper_card(p) for p in rows]


def _analysis_cache_key(kind: str, context: Dict[str, Any]) -> str:
    raw = json.dumps({k: context.get(k) for k in ("subject", "semester", "year", "stream")}, sort_keys=True)
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
    return f"assistant:{kind}:{digest}"


async def search_repeats(db: AsyncSession, context: Dict[str, Any]) -> Dict[str, Any]:
    cache_key = _analysis_cache_key("repeats", context)
    cached = app_cache.get(cache_key)
    if isinstance(cached, dict):
        return cached
    corpus = await load_corpus(
        db,
        subject=context.get("subject"),
        semester=context.get("semester"),
        years=[int(context["year"])] if context.get("year") else None,
    )
    if corpus.empty:
        return {"papers_analyzed": 0, "groups": [], "empty": True}
    requested = int(context.get("count") or MAX_REPEAT_GROUPS)
    limit = max(1, min(requested, MAX_REPEAT_GROUPS))
    groups = repeat_groups(corpus)[:limit]
    result = {
        "papers_analyzed": corpus.papers_total,
        "questions": len(corpus.questions),
        "groups": [
            {
                "id": g.get("group_id"),
                "question": g.get("canonical_question") or g.get("representative_text") or g.get("text") or "",
                "distinct_papers": g.get("distinct_paper_count", 0),
                "occurrences": g.get("occurrence_count", 0),
                "years": g.get("observed_years", []),
                "members": [
                    {
                        "question": m.get("text", ""),
                        "paper_id": m.get("paper_id"),
                        "paper_title": m.get("paper_title"),
                        "year": m.get("year"),
                        "marks": m.get("marks"),
                    }
                    for m in (g.get("members") or [])[:6]
                ],
            }
            for g in groups
        ],
        "empty": False,
    }
    app_cache.set(cache_key, result, ttl=ANALYSIS_TTL_SECONDS)
    return result


async def fetch_questions(
    db: AsyncSession,
    context: Dict[str, Any],
    limit: int = 20,
    question_number: Optional[int] = None,
    text: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Real extracted questions from approved papers, for counts and item lookup."""
    from app.models.question import Question

    conditions = [Paper.status == PaperStatus.APPROVED]
    if context.get("subject"):
        conditions.append(Paper.subject.ilike(f"%{context['subject']}%"))
    if context.get("semester"):
        conditions.append(Paper.semester.ilike(f"%{context['semester']}%"))
    if context.get("year"):
        conditions.append(Paper.year == int(context["year"]))
    if context.get("stream"):
        conditions.append(Paper.stream.ilike(f"%{context['stream']}%"))
    if context.get("university"):
        conditions.append(Paper.university.ilike(f"%{context['university']}%"))

    stmt = (
        select(Question, Paper)
        .join(Paper, Question.paper_id == Paper.id)
        .where(*conditions)
        .order_by(Paper.year.desc(), Question.id.asc())
        .limit(max(1, min(limit, 100)))
    )
    if question_number is not None:
        stmt = stmt.where(Question.question_number.ilike(f"%{question_number}%"))
    if text and text.strip():
        stmt = stmt.where(Question.question_text.ilike(f"%{text.strip()[:80]}%"))

    rows = (await db.execute(stmt)).all()
    return [
        {
            "id": q.id,
            "question_number": q.question_number,
            "question": (q.question_text or q.original_question_text or "").strip(),
            "subject": q.subject or p.subject,
            "paper_id": p.id,
            "paper_title": p.title,
            "year": p.year,
            "semester": p.semester or "",
            "section": q.section or "",
            "marks": q.marks,
        }
        for q, p in rows
        if (q.question_text or q.original_question_text)
    ]


async def tool_topics(db: AsyncSession, context: Dict[str, Any]) -> Dict[str, Any]:
    cache_key = _analysis_cache_key("topics", context)
    cached = app_cache.get(cache_key)
    if isinstance(cached, dict):
        return cached
    corpus = await load_corpus(db, subject=context.get("subject"), semester=context.get("semester"))
    if corpus.empty:
        return {"topics": [], "empty": True}
    coverage = topic_coverage(corpus)
    result = {
        "topics": coverage.get("topics", [])[:15],
        "total_questions": coverage.get("total_questions", 0),
        "papers_analyzed": coverage.get("papers_analyzed", 0),
        "empty": False,
    }
    app_cache.set(cache_key, result, ttl=ANALYSIS_TTL_SECONDS)
    return result


# ---------------------------------------------------------------------------
# Prompt construction
# ---------------------------------------------------------------------------

def _evidence_block(
    papers: List[dict],
    repeats: Optional[dict],
    topics: Optional[dict],
    questions: Optional[List[dict]] = None,
) -> str:
    lines = []
    if papers:
        lines.append("LIBRARY PAPERS (approved):")
        for p in papers:
            lines.append(
                f"- id={p['id']} | {p['title']} | subject={p['subject']} | year={p['year']} | "
                f"semester={p['semester']} | stream={p['stream'] or 'not set'} | "
                f"university={p['university'] or 'not set'}"
            )
    if repeats and repeats.get("groups"):
        lines.append("REPEATED QUESTION GROUPS (real evidence):")
        for g in repeats["groups"]:
            years = ", ".join(str(y) for y in g.get("years", [])) or "unknown"
            lines.append(
                f"- {g['question'][:180]} | seen in {g['distinct_papers']} distinct papers | years: {years}"
            )
    if topics and topics.get("topics"):
        lines.append("OBSERVED TOPICS:")
        for t in topics["topics"]:
            lines.append(f"- {t.get('topic')}: {t.get('count')} questions, share {t.get('share')}%")
    if questions:
        lines.append(f"LIBRARY QUESTIONS ({len(questions)} found):")
        for q in questions[:100]:
            marks = f" ({q['marks']} marks)" if q.get("marks") else ""
            lines.append(
                f"- id={q['id']} | paper_id={q['paper_id']} | year={q['year']} | "
                f"section={q.get('section') or 'not set'} | {q['question'][:220]}{marks}"
            )
    return "\n".join(lines) if lines else "No library evidence matched this request."


async def get_subjects_with_questions(db: AsyncSession) -> List[str]:
    """Subjects that have at least one stored question (not only a paper)."""
    from app.models.question import Question

    rows = await db.execute(
        select(Paper.subject)
        .join(Question, Question.paper_id == Paper.id)
        .where(Paper.status == PaperStatus.APPROVED)
        .distinct()
        .order_by(Paper.subject.asc())
    )
    return [row[0] for row in rows.all() if row[0]]


def _context_line(context: Dict[str, Any]) -> str:
    parts = []
    for key in ("university", "course", "stream", "semester", "subject", "year"):
        if context.get(key):
            parts.append(f"{key}={context[key]}")
    return ", ".join(parts) if parts else "no academic context yet"


def _fallback_summary(context: Dict[str, Any], papers: List[dict], repeats: Optional[dict]) -> str:
    lines = [f"Library search for: {_context_line(context)}."]
    if papers:
        lines.append(f"I found {len(papers)} approved paper(s) in the library:")
        for p in papers[:6]:
            lines.append(f"- {p['title']} ({p['year']}, {p['semester'] or 'semester not set'})")
    else:
        lines.append("No approved paper matches these details in the current library.")
    if repeats and repeats.get("groups"):
        lines.append(
            f"I also found {len(repeats['groups'])} repeated-question group(s) across "
            f"{repeats.get('papers_analyzed', 0)} analysed paper(s)."
        )
    lines.append(
        "The AI answer service is not configured right now, so I can only show the "
        "library data above. Ask again later for written answers."
    )
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Streaming endpoint
# ---------------------------------------------------------------------------

async def _collect_tools(db, message, context, intents):
    papers: List[dict] = []
    repeats = None
    topics = None
    questions: List[dict] = []
    wants_papers = "papers" in intents or any(
        context.get(k) for k in ("subject", "year", "semester")
    )
    if wants_papers:
        papers = await search_papers(db, context, query=message)
    if "repeats" in intents:
        repeats = await search_repeats(db, context)
    if "topics" in intents:
        topics = await tool_topics(db, context)
    # Counts and "question N" need the actual extracted question list, not the
    # repeated-group summary. Default to 20 so the model has real material.
    requested = context.get("count") or (20 if ("answers" in intents or context.get("question_number")) else 0)
    if requested:
        questions = await fetch_questions(
            db,
            context,
            limit=int(requested),
            question_number=context.get("question_number"),
        )
    return papers, repeats, topics, questions


@router.post("/stream", responses=RATE_LIMITED)
@limiter.limit("20/minute;120/hour")
async def assistant_stream(
    payload: AssistantRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: Optional[User] = Depends(get_current_user_optional),
):
    """Stream the assistant reply as SSE JSON frames.

    Frames: ``context``, ``papers``, ``analysis``, ``topics``, ``questions``,
    ``tool``, ``content``, ``done`` and ``error``. Chat rows are not written.

    The model first gets a real tool-calling turn. When the provider cannot do
    tool calling, the deterministic pipeline below still answers from the DB.
    """

    async def generate() -> AsyncGenerator[str, None]:
        try:
            subjects = await get_known_subjects(db)
            context = merge_context(payload.message, payload.context, subjects, payload.history)
            intents = detect_intents(payload.message)
            yield json.dumps({"type": "context", "context": context, "intents": intents})

            # --- Native tool calling (model chooses tools) ------------------
            from app.services.tool_calling import run_tool_loop

            confirm_followup = bool(payload.history) and bool(
                re.match(
                    r"^\s*(yes|yeah|yep|ok|okay|sure|please do|go ahead|confirm|create it|generate it|download it)\b",
                    payload.message,
                    re.I,
                )
            )
            wants_data = (
                bool(intents)
                or confirm_followup
                or any(
                    context.get(k) for k in ("subject", "semester", "year", "question_number", "count")
                )
            )
            try:
                outcome = await run_tool_loop(
                    payload.message,
                    payload.history,
                    context,
                    db,
                    user_id=getattr(user, "id", None),
                    force_first_tool=wants_data,
                )
            except Exception:
                logger.warning("Native tool loop failed", exc_info=True)
                outcome = None

            grounded = bool(intents) or any(
                context.get(k) for k in ("subject", "semester", "year", "question_number", "count")
            )
            accept_reply = (
                outcome is not None
                and bool(outcome.text)
                and not outcome.error
                and not outcome.fallback_reason
                and (outcome.used_tools or not grounded)
            )
            if accept_reply:
                for call in outcome.calls:
                    yield json.dumps({"type": "tool", "tool": call})
                if outcome.context and outcome.context != context:
                    context = {**context, **outcome.context}
                    yield json.dumps({"type": "context", "context": context, "intents": intents})
                if outcome.papers:
                    yield json.dumps({"type": "papers", "papers": outcome.papers})
                if outcome.repeats is not None:
                    yield json.dumps({"type": "analysis", "analysis": outcome.repeats})
                if outcome.topics is not None:
                    yield json.dumps({"type": "topics", "topics": outcome.topics})
                if outcome.questions:
                    yield json.dumps({"type": "questions", "questions": outcome.questions})
                for start in range(0, len(outcome.text), 240):
                    yield json.dumps({"type": "content", "content": outcome.text[start:start + 240]})
                if outcome.needs_confirmation:
                    yield json.dumps({
                        "type": "notice",
                        "message": "This step needs your confirmation before it runs.",
                    })
                if outcome.limit_reached:
                    yield json.dumps({
                        "type": "notice",
                        "message": "The assistant stopped at its tool limit. Ask again for the next step.",
                    })
                yield json.dumps({"type": "done"})
                return
            if outcome is not None and outcome.fallback_reason:
                logger.info("Assistant using deterministic fallback: %s", outcome.fallback_reason)

            papers, repeats, topics, questions = await _collect_tools(db, payload.message, context, intents)
            if "papers" in intents or papers:
                yield json.dumps({"type": "papers", "papers": papers})
            if repeats is not None:
                yield json.dumps({"type": "analysis", "analysis": repeats})
            if topics is not None:
                yield json.dumps({"type": "topics", "topics": topics})
            if questions:
                yield json.dumps({"type": "questions", "questions": questions})

            # No stored questions for this subject: answer from the DB only.
            # The model sometimes claims "Botany is the only subject in the
            # library" after seeing one paper, which is false and confusing.
            wants_questions = bool(
                context.get("count")
                or context.get("question_number")
                or "answers" in intents
                or "practice" in intents
                or "repeats" in intents
            )
            if (
                wants_questions
                and context.get("subject")
                and not questions
                and not (repeats or {}).get("groups")
                and not (topics or {}).get("topics")
            ):
                with_questions = await get_subjects_with_questions(db)
                papers_only = [name for name in subjects if name not in with_questions]
                subject_name = context["subject"]
                if "report" in intents:
                    reply = (
                        f"The library has no questions stored for {subject_name}, so I cannot create a PDF "
                        "of library questions for it yet. Paste or upload the questions for the PDF, or choose "
                        f"a subject that has questions: {', '.join(with_questions) or 'none'}.\n\n"
                        f"Subjects that have papers but no questions yet: {', '.join(papers_only) or 'none'}."
                    )
                else:
                    reply = (
                        f"The library has no questions stored for {subject_name}. "
                        "I cannot list or invent questions that are not in the library.\n\n"
                        f"Subjects that have questions in the library: {', '.join(with_questions) or 'none'}.\n"
                        f"Subjects that have papers but no questions yet: {', '.join(papers_only) or 'none'}."
                    )
                yield json.dumps({"type": "content", "content": reply})
                yield json.dumps({"type": "done"})
                return

            # Grounded model answer
            from app.utils.ai import AIMessage, ai_service

            has_ai = (
                ai_service.gemini_client is not None
                or ai_service.openai_client is not None
                or getattr(ai_service, "openrouter_client", None) is not None
            )
            if not has_ai:
                note = _fallback_summary(context, papers, repeats)
                yield json.dumps({"type": "content", "content": note})
                yield json.dumps({"type": "notice", "message": "AI provider not configured."})
                yield json.dumps({"type": "done"})
                return

            evidence = _evidence_block(papers, repeats, topics, questions)
            requested_count = context.get("count")
            if requested_count:
                evidence += (
                    f"\n\nCOUNT REQUEST: the student asked for {requested_count} questions. "
                    f"Use only the {len(questions)} questions listed above. "
                    "Never invent extra questions. If fewer than the requested count "
                    f"exist, say the library has only {len(questions)} matching questions."
                )
            requested_number = context.get("question_number")
            if requested_number:
                evidence += (
                    f"\n\nSPECIFIC QUESTION: the student asked for question number "
                    f"{requested_number}, not a count. Answer that question if it is "
                    f"listed above. If it is not listed, say question {requested_number} "
                    "was not found in the library. Do not substitute a nearby number."
                )
            # A subject the library does not have must not turn into an answer
            # about another subject.
            no_subject_papers = (
                context.get("subject")
                and not papers
                and not (repeats or {}).get("groups")
                and not (topics or {}).get("topics")
                and not questions
            )
            if no_subject_papers:
                available = ", ".join(subjects) if subjects else "none"
                evidence += (
                    f"\n\nIMPORTANT - NO PAPERS FOR THIS SUBJECT:\n"
                    f"The library has no approved papers for '{context['subject']}'. "
                    "Say this in your very first sentence. "
                    "Do not show papers, repeated questions or topics from other subjects. "
                    f"The subjects the library does have are: {available}. "
                    "List those subjects to the student. "
                    "Do NOT ask for the course, stream, semester, university or year: "
                    "none of those will create papers for this subject. "
                    "Do NOT ask follow-up questions. Only offer help with one of "
                    "the listed subjects."
                )
            if no_subject_papers:
                available = ", ".join(subjects) if subjects else "none"
                reply = (
                    f"The library has no approved papers for subject "
                    f"'{context['subject']}'. I cannot analyse papers that are not "
                    f"in the library.\n\n"
                    f"The subjects the library does have are: {available}.\n\n"
                    "I can help with any of those. Pick one, or upload a "
                    f"{context['subject']} paper to add it."
                )
                yield json.dumps({"type": "content", "content": reply})
                yield json.dumps({"type": "done"})
                return
            messages = [AIMessage(role="system", content=SYSTEM_PROMPT)]
            for turn in payload.history[-8:]:
                role = turn.get("role")
                content = (turn.get("content") or "").strip()
                if role in ("user", "assistant") and content:
                    messages.append(AIMessage(role=role, content=content[:2000]))
            messages.append(
                AIMessage(
                    role="user",
                    content=(
                        f"Current academic context: {_context_line(context)}.\n\n"
                        f"Library evidence:\n{evidence}\n\n"
                        f"Student request: {payload.message}"
                    ),
                )
            )

            produced = False
            try:
                stream = await ai_service.chat_completion(messages, stream=True)
                async for chunk in stream:
                    if chunk:
                        produced = True
                        yield json.dumps({"type": "content", "content": chunk})
            except Exception:
                logger.warning("assistant generation failed", exc_info=True)

            if not produced:
                yield json.dumps({"type": "content", "content": _fallback_summary(context, papers, repeats)})
                yield json.dumps({
                    "type": "error",
                    "message": "The AI answer service did not respond. The library results above are real.",
                })
            yield json.dumps({"type": "done"})
        except Exception:
            logger.warning("assistant stream failed", exc_info=True)
            yield json.dumps({
                "type": "error",
                "message": "Something went wrong while building the answer. Please try again.",
            })

    return sse_response(
        generate(),
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ---------------------------------------------------------------------------
# Direct paper search (used by the UI and by tests)
# ---------------------------------------------------------------------------

@router.get("/papers")
async def assistant_papers(
    subject: Optional[str] = Query(None),
    semester: Optional[str] = Query(None),
    year: Optional[int] = Query(None, ge=2000, le=2030),
    stream: Optional[str] = Query(None),
    q: Optional[str] = Query(None, max_length=200),
    limit: int = Query(DEFAULT_PAPER_LIMIT, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
):
    context = {"subject": subject, "semester": semester, "year": year, "stream": stream}
    papers = await search_papers(db, context, query=q, limit=limit, text=q)
    return {"papers": papers, "total": len(papers), "context": context}


# ---------------------------------------------------------------------------
# Marks-aware answer generation (bounded, batched, no DB writes)
# ---------------------------------------------------------------------------

@router.post("/answers", responses=RATE_LIMITED)
@limiter.limit("10/minute;60/hour")
async def generate_answers(payload: AnswersRequest, request: Request):
    """Write exam answers for up to 12 questions, 3 at a time."""
    from app.utils.ai import ai_service

    context = payload.context.model_dump()
    has_ai = (
        ai_service.gemini_client is not None
        or ai_service.openai_client is not None
        or getattr(ai_service, "openrouter_client", None) is not None
    )
    if not has_ai:
        return {
            "available": False,
            "message": "The AI answer service is not configured. The papers and repeated questions still work.",
            "answers": [],
        }

    answers = await write_answers(
        [{"question": item.question, "marks": item.marks} for item in payload.questions],
        context,
        ANSWER_CONCURRENCY,
    )
    ok = sum(1 for a in answers if a.get("answer"))
    return {
        "available": ok > 0,
        "message": (
            f"Generated {ok} of {len(answers)} answers."
            if ok else "The AI could not write the answers. Please try again."
        ),
        "answers": answers,
    }

# ---------------------------------------------------------------------------
# Saved reports: direct PDF and durable background jobs
# ---------------------------------------------------------------------------

def _ai_available() -> bool:
    from app.utils.ai import ai_service

    return bool(
        ai_service.gemini_client is not None
        or ai_service.openai_client is not None
        or getattr(ai_service, "openrouter_client", None) is not None
    )


@router.post("/report")
async def assistant_report(payload: ReportRequest):
    """Build a real, downloadable A4 PDF from the supplied questions/answers.

    Questions without an answer get one written here, so the PDF is not full of
    "Answer not generated" lines when the student skipped that step.
    """
    context = payload.context.model_dump()
    questions = [q.model_dump() for q in payload.questions]
    notes = list(payload.notes)

    missing = [q for q in questions if not (q.get("answer") or "").strip()]
    if missing and _ai_available():
        written = await write_answers(missing, context, REPORT_ANSWER_CONCURRENCY)
        by_question = {w["question"]: w.get("answer", "") for w in written}
        for item in questions:
            if not (item.get("answer") or "").strip():
                item["answer"] = by_question.get(item.get("question"), "")
        # Surface deterministic answer checks (missing sub-parts, too short,
        # possible mismatch) instead of silently trusting every answer.
        checks: List[str] = []
        for w in written:
            for flag in (w.get("verification") or {}).get("flags", []):
                label = "Answer check: " + flag
                if label not in checks:
                    checks.append(label)
        notes.extend(checks[:4])
    if any(not (q.get("answer") or "").strip() for q in questions):
        notes.append("Some answers could not be written. Ask again later to fill them.")

    # Reuse an identical report for a short time. Long answer writing is the
    # expensive part, so the same inputs must not pay for it twice.
    cache_raw = json.dumps(
        {"t": payload.title, "c": context, "q": questions, "n": notes,
         "m": payload.mode, "s": payload.sections},
        sort_keys=True,
    )
    cache_key = "assistant:report:" + hashlib.sha256(cache_raw.encode("utf-8")).hexdigest()[:24]
    cached_pdf = app_cache.get(cache_key)
    if isinstance(cached_pdf, bytes):
        return StreamingResponse(
            io.BytesIO(cached_pdf),
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{report_filename(payload.title)}"'},
        )

    pdf = await asyncio.to_thread(
        build_report_pdf,
        payload.title,
        context,
        questions,
        notes,
        payload.mode,
        payload.sections,
    )
    app_cache.set(cache_key, pdf, ttl=ANALYSIS_TTL_SECONDS)
    return StreamingResponse(
        io.BytesIO(pdf),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{report_filename(payload.title)}"'},
    )


@router.post("/reports/jobs", status_code=202, responses=RATE_LIMITED)
@limiter.limit("5/minute;20/hour")
async def create_report_job(
    payload: ReportRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Queue a long report. The worker builds the requested PDF variant."""
    job = await enqueue_report(
        db,
        title=payload.title,
        context=payload.context.model_dump(),
        questions=[q.model_dump() for q in payload.questions],
        notes=payload.notes,
        mode=payload.mode,
        sections=payload.sections,
    )
    return job_public(job)


# There is no list of all saved reports on purpose: it used to show every
# user's recent report titles to anyone. A client reads one report by its own
# job id (a random UUID returned to the creator) instead.


@router.get("/reports/jobs/{job_id}")
async def get_report_job(job_id: str, db: AsyncSession = Depends(get_db)):
    """Job status, plus a fresh time-limited download link when ready."""
    job = (
        await db.execute(select(StudyReportJob).where(StudyReportJob.job_id == job_id))
    ).scalars().first()
    if job is None:
        raise HTTPException(status_code=404, detail="Report not found.")

    data = job_public(job)
    data["download"] = None
    if job.status == JOB_COMPLETED and job.file_key:
        try:
            data["download"] = await build_download_link(job)
        except Exception:
            logger.warning("Could not build report download link", exc_info=True)
            data["message"] = "The report is ready, but the download link could not be created. Try again."
    return data


@router.get("/reports/{job_id}/file")
async def download_saved_report(
    job_id: str,
    expires: int = Query(..., ge=0),
    signature: str = Query(..., min_length=8, max_length=128),
    db: AsyncSession = Depends(get_db),
):
    """Serve a locally stored report through its signed, time-limited link."""
    job = (
        await db.execute(select(StudyReportJob).where(StudyReportJob.job_id == job_id))
    ).scalars().first()
    if job is None or job.status != JOB_COMPLETED or not job.file_key:
        raise HTTPException(status_code=404, detail="Report not found.")

    path = f"/api/v1/assistant/reports/{job_id}/file"
    if not verify_signed_url(path, expires, signature):
        raise HTTPException(status_code=403, detail="This download link is invalid or has expired.")

    from app.services.report_storage import local_download_path

    try:
        file_path = local_download_path(job.file_key)
    except ValueError:
        raise HTTPException(status_code=404, detail="Report not found.")
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="Report file is missing.")

    return FileResponse(
        file_path,
        media_type="application/pdf",
        filename=job.file_name or report_filename(job.title),
    )
