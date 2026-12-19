"""Tool definitions and dispatcher for the AI study assistant.

The model chooses a tool; this module validates its arguments with Pydantic
and runs it against the real database. Tool results are JSON-serialisable
dicts. A tool never raises to the model: failures come back as ``{"error": ...}``
so the assistant can tell the student what went wrong.

Expensive or write operations (answer generation, PDF creation) have a
``confirm`` flag. Without it the dispatcher returns ``needs_confirmation`` and
the model asks the student first.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, ValidationError, validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

MAX_TOOL_ANSWERS = 10
MAX_TOOL_QUESTIONS = 60


# ---------------------------------------------------------------------------
# Argument models
# ---------------------------------------------------------------------------

class _Strict(BaseModel):
    class Config:
        extra = "forbid"


class SearchPapersArgs(_Strict):
    subject: Optional[str] = Field(None, max_length=120)
    semester: Optional[str] = Field(None, max_length=20)
    stream: Optional[str] = Field(None, max_length=40)
    university: Optional[str] = Field(None, max_length=120)
    year: Optional[int] = Field(None, ge=2000, le=2030)
    query: Optional[str] = Field(None, max_length=200)
    limit: int = Field(12, ge=1, le=50)


class PaperIdArgs(_Strict):
    paper_id: int = Field(..., ge=1)


class ExtractQuestionsArgs(_Strict):
    subject: Optional[str] = Field(None, max_length=120)
    semester: Optional[str] = Field(None, max_length=20)
    year: Optional[int] = Field(None, ge=2000, le=2030)
    question_number: Optional[int] = Field(None, ge=1, le=999)
    query: Optional[str] = Field(None, max_length=200)
    limit: int = Field(20, ge=1, le=100)


class RepeatArgs(_Strict):
    subject: Optional[str] = Field(None, max_length=120)
    semester: Optional[str] = Field(None, max_length=20)
    year: Optional[int] = Field(None, ge=2000, le=2030)
    min_papers: int = Field(2, ge=1, le=10)
    limit: int = Field(20, ge=1, le=100)


class TopicsArgs(_Strict):
    subject: Optional[str] = Field(None, max_length=120)
    semester: Optional[str] = Field(None, max_length=20)


class AnswerQuestion(_Strict):
    question: str = Field(..., min_length=3, max_length=2000)
    question_id: Optional[int] = Field(None, ge=1)
    marks: Optional[int] = Field(None, ge=1, le=50)


class GenerateAnswersArgs(_Strict):
    questions: List[AnswerQuestion] = Field(..., min_length=1, max_length=MAX_TOOL_ANSWERS)
    confirm: bool = False


class VerifyItem(_Strict):
    question: str = Field(..., min_length=3, max_length=2000)
    answer: str = Field("", max_length=20000)
    marks: Optional[int] = Field(None, ge=1, le=50)


class VerifyAnswersArgs(_Strict):
    items: List[VerifyItem] = Field(..., min_length=1, max_length=20)


class ReportQuestion(_Strict):
    question: str = Field(..., min_length=3, max_length=2000)
    answer: str = Field("", max_length=20000)
    marks: Optional[int] = Field(None, ge=1, le=50)
    section: Optional[str] = Field(None, max_length=40)
    years: List[int] = Field(default_factory=list)
    distinct_papers: Optional[int] = Field(None, ge=1, le=100)


class GeneratePdfArgs(_Strict):
    title: str = Field("SmartPYQ Study Report", min_length=1, max_length=120)
    # Required: a default here silently built an answers PDF when the student
    # asked for questions only (and wrote answers nobody requested).
    mode: str = Field(..., pattern=r"^(answers|questions|analysis)$")
    sections: List[str] = Field(default_factory=list)
    questions: List[ReportQuestion] = Field(default_factory=list, max_length=MAX_TOOL_QUESTIONS)
    confirm: bool = False


class StartPracticeArgs(_Strict):
    question_id: Optional[int] = Field(None, ge=1)
    subject: Optional[str] = Field(None, max_length=120)
    count: int = Field(5, ge=1, le=20)


class StudentContextArgs(_Strict):
    pass


class UpdateContextArgs(_Strict):
    university: Optional[str] = Field(None, max_length=120)
    course: Optional[str] = Field(None, max_length=80)
    stream: Optional[str] = Field(None, max_length=40)
    semester: Optional[str] = Field(None, max_length=20)
    subject: Optional[str] = Field(None, max_length=120)
    year: Optional[int] = Field(None, ge=2000, le=2030)
    marks: Optional[int] = Field(None, ge=1, le=50)
    count: Optional[int] = Field(None, ge=1, le=100)
    question_number: Optional[int] = Field(None, ge=1, le=999)
    exam_type: Optional[str] = Field(None, max_length=40)


TOOL_MODELS = {
    "search_papers": SearchPapersArgs,
    "get_paper_details": PaperIdArgs,
    "download_paper": PaperIdArgs,
    "extract_questions": ExtractQuestionsArgs,
    "analyze_repeated_questions": RepeatArgs,
    "analyze_topics": TopicsArgs,
    "generate_answers": GenerateAnswersArgs,
    "verify_answers": VerifyAnswersArgs,
    "generate_pdf": GeneratePdfArgs,
    "start_practice": StartPracticeArgs,
    "get_student_context": StudentContextArgs,
    "update_session_context": UpdateContextArgs,
}


def _schema(model: type[BaseModel]) -> Dict[str, Any]:
    schema = model.schema()
    schema.pop("title", None)
    # Gemini's function schema rejects some JSON-Schema keywords.
    return schema


TOOL_DEFINITIONS: List[Dict[str, Any]] = [
    {
        "name": "search_papers",
        "description": "Find approved previous-year question papers in the SmartPYQ library. Use this before naming any paper.",
        "parameters": _schema(SearchPapersArgs),
    },
    {
        "name": "get_paper_details",
        "description": "Get one approved paper, its metadata and its extracted questions. Use only ids returned by a tool.",
        "parameters": _schema(PaperIdArgs),
    },
    {
        "name": "download_paper",
        "description": "Get the authorized download link for one approved paper.",
        "parameters": _schema(PaperIdArgs),
    },
    {
        "name": "extract_questions",
        "description": "Read real extracted questions from approved papers. Use for counts and for a specific question number.",
        "parameters": _schema(ExtractQuestionsArgs),
    },
    {
        "name": "analyze_repeated_questions",
        "description": "Group repeated or near-duplicate questions with their source years and paper counts.",
        "parameters": _schema(RepeatArgs),
    },
    {
        "name": "analyze_topics",
        "description": "Show topic coverage counts observed in the library for a subject.",
        "parameters": _schema(TopicsArgs),
    },
    {
        "name": "generate_answers",
        "description": "Write exam answers for questions that already exist in the library. Costs model calls, so ask the student first and call again with confirm=true.",
        "parameters": _schema(GenerateAnswersArgs),
    },
    {
        "name": "verify_answers",
        "description": "Run deterministic checks on answer text (relevance, sub-parts, length). No model call.",
        "parameters": _schema(VerifyAnswersArgs),
    },
    {
        "name": "generate_pdf",
        "description": "Queue a real A4 study PDF (answers, questions only, or previous-year analysis). Costs work, so ask first and call again with confirm=true.",
        "parameters": _schema(GeneratePdfArgs),
    },
    {
        "name": "start_practice",
        "description": "Start a practice session from real library questions. Requires a signed-in student.",
        "parameters": _schema(StartPracticeArgs),
    },
    {
        "name": "get_student_context",
        "description": "Read the academic context and the subjects the library has. No personal data.",
        "parameters": _schema(StudentContextArgs),
    },
    {
        "name": "update_session_context",
        "description": "Remember academic details the student gave (subject, semester, year, university, count).",
        "parameters": _schema(UpdateContextArgs),
    },
]


# ---------------------------------------------------------------------------
# Execution context and dispatcher
# ---------------------------------------------------------------------------

@dataclass
class ToolContext:
    db: AsyncSession
    context: Dict[str, Any]
    user_id: Optional[int] = None
    subjects: List[str] = field(default_factory=list)
    papers: List[Dict[str, Any]] = field(default_factory=list)
    questions: List[Dict[str, Any]] = field(default_factory=list)
    repeats: Optional[Dict[str, Any]] = None
    topics: Optional[Dict[str, Any]] = None
    calls: List[str] = field(default_factory=list)
    needs_confirmation: List[str] = field(default_factory=list)

    def merged(self, **overrides: Any) -> Dict[str, Any]:
        merged = dict(self.context)
        for key, value in overrides.items():
            if value not in (None, ""):
                merged[key] = value
        return merged


def _question_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (text or "").lower())


async def _library_questions(ctx: ToolContext, subject: Optional[str], limit: int = 1000) -> List[Any]:
    from app.models.paper import Paper, PaperStatus
    from app.models.question import Question

    conditions = [Paper.status == PaperStatus.APPROVED]
    if subject:
        conditions.append(Paper.subject.ilike(f"%{subject}%"))
    rows = (
        await ctx.db.execute(
            select(Question, Paper)
            .join(Paper, Question.paper_id == Paper.id)
            .where(*conditions)
            .limit(limit)
        )
    ).all()
    return rows


async def _tool_search_papers(ctx: ToolContext, args: SearchPapersArgs) -> Dict[str, Any]:
    from app.routers.assistant import search_papers

    merged = ctx.merged(
        subject=args.subject,
        semester=args.semester,
        stream=args.stream,
        university=args.university,
        year=args.year,
    )
    papers = await search_papers(
        ctx.db, merged, query=args.query, limit=args.limit
    )
    if papers:
        seen = {p["id"] for p in ctx.papers}
        ctx.papers.extend([p for p in papers if p["id"] not in seen])
    return {
        "papers": papers,
        "count": len(papers),
        "context": {k: merged.get(k) for k in ("subject", "semester", "stream", "university", "year") if merged.get(k)},
        "note": "Only these approved papers exist. Never invent another paper id."
        if papers
        else "No approved paper matches these filters.",
    }


async def _approved_paper(ctx: ToolContext, paper_id: int):
    from app.models.paper import Paper, PaperStatus

    row = await ctx.db.execute(
        select(Paper).where(Paper.id == paper_id, Paper.status == PaperStatus.APPROVED)
    )
    return row.scalars().first()


async def _tool_paper_details(ctx: ToolContext, args: PaperIdArgs) -> Dict[str, Any]:
    from app.models.question import Question
    from app.routers.assistant import _paper_card

    paper = await _approved_paper(ctx, args.paper_id)
    if not paper:
        return {"error": "Paper not found in the approved library.", "paper_id": args.paper_id}
    questions = (
        await ctx.db.execute(select(Question).where(Question.paper_id == paper.id).order_by(Question.id.asc()))
    ).scalars().all()
    card = _paper_card(paper)
    card["questions"] = [
        {
            "id": q.id,
            "question_number": q.question_number,
            "question": (q.question_text or q.original_question_text or "").strip(),
            "marks": q.marks,
            "section": q.section or "",
        }
        for q in questions
    ]
    card["question_count"] = len(questions)
    return {"paper": card}


async def _tool_download_paper(ctx: ToolContext, args: PaperIdArgs) -> Dict[str, Any]:
    from app.routers.assistant import _paper_card

    paper = await _approved_paper(ctx, args.paper_id)
    if not paper:
        return {"error": "Paper not found in the approved library.", "paper_id": args.paper_id}
    if not paper.file_url:
        return {"error": "This paper has no stored file, so it cannot be downloaded.", "paper_id": args.paper_id}
    return {
        "paper": _paper_card(paper),
        "download_url": f"/api/v1/papers/{paper.id}/download",
        "note": "The download endpoint checks that the paper is approved.",
    }


async def _tool_extract_questions(ctx: ToolContext, args: ExtractQuestionsArgs) -> Dict[str, Any]:
    from app.routers.assistant import fetch_questions

    merged = ctx.merged(subject=args.subject, semester=args.semester, year=args.year)
    questions = await fetch_questions(
        ctx.db, merged, limit=args.limit, question_number=args.question_number
    )
    subject_miss = False
    if not questions and merged.get("subject") and (args.query or args.question_number is None):
        # The library may file a paper under a broader subject (for example
        # "Computer Science") while the student says "DBMS". Match the real
        # question wording and report the subject each record actually has.
        questions = await fetch_questions(
            ctx.db,
            {k: v for k, v in merged.items() if k in ("university", "stream")},
            limit=min(args.limit, 10),
            question_number=args.question_number,
            text=args.query,
        )
        subject_miss = bool(questions)
    if questions:
        seen = {q["id"] for q in ctx.questions}
        ctx.questions.extend([q for q in questions if q["id"] not in seen])
    result: Dict[str, Any] = {
        "questions": questions,
        "count": len(questions),
        "requested": args.limit,
    }
    if subject_miss:
        result["note"] = (
            "No paper is filed under that subject. These records match the question "
            "wording; use the subject shown on each record and do not relabel it."
        )
    if args.question_number is not None:
        if questions:
            result["note"] = (
                f"These records match question number {args.question_number}. "
                "Answer only the listed question; do not substitute another number."
            )
        else:
            result["note"] = (
                f"Question {args.question_number} was not found. Say so and do not invent it."
            )
    elif not questions and merged.get("subject"):
        from app.routers.assistant import get_subjects_with_questions

        with_questions = await get_subjects_with_questions(ctx.db)
        result["note"] = (
            f"The library has 0 questions for subject '{merged['subject']}'. "
            "Say plainly that the library has no questions for this subject and do "
            "not invent questions. Do not claim this subject is the only subject in "
            "the library. Subjects that have questions in the library: "
            f"{', '.join(with_questions) or 'none'}. "
            "Never invent extra questions to reach the requested count."
        )
    elif len(questions) < args.limit:
        result["note"] = (
            f"The library has only {len(questions)} matching question(s). "
            "Never invent extra questions to reach the requested count."
        )
    return result


async def _tool_repeats(ctx: ToolContext, args: RepeatArgs) -> Dict[str, Any]:
    from app.routers.assistant import search_repeats

    merged = ctx.merged(subject=args.subject, semester=args.semester, year=args.year, count=args.limit)
    repeats = await search_repeats(ctx.db, merged)
    groups = [g for g in repeats.get("groups", []) if int(g.get("distinct_papers") or 0) >= args.min_papers]
    repeats = dict(repeats)
    repeats["groups"] = groups
    repeats["min_papers"] = args.min_papers
    ctx.repeats = repeats
    # Keep the model payload small: long member lists were truncated and the
    # assistant then lost the very evidence it had just fetched.
    compact = {
        "papers_analyzed": repeats.get("papers_analyzed", 0),
        "questions": repeats.get("questions", 0),
        "min_papers": args.min_papers,
        "groups": [
            {
                "id": group.get("id"),
                "question": (group.get("question") or "")[:240],
                "distinct_papers": group.get("distinct_papers"),
                "occurrences": group.get("occurrences"),
                "years": group.get("years"),
                "members": (group.get("members") or [])[:2],
            }
            for group in groups[:10]
        ],
        "truncated": len(groups) > 10,
    }
    return compact


async def _tool_topics(ctx: ToolContext, args: TopicsArgs) -> Dict[str, Any]:
    from app.routers.assistant import tool_topics

    merged = ctx.merged(subject=args.subject, semester=args.semester)
    topics = await tool_topics(ctx.db, merged)
    ctx.topics = topics
    return topics


async def _tool_generate_answers(ctx: ToolContext, args: GenerateAnswersArgs) -> Dict[str, Any]:
    if not args.confirm:
        ctx.needs_confirmation.append("generate_answers")
        return {
            "needs_confirmation": True,
            "message": (
                f"This will write {len(args.questions)} exam answer(s) with the AI model. "
                "Ask the student to confirm first, then call this tool again with confirm=true."
            ),
        }

    rows = await _library_questions(ctx, ctx.context.get("subject"))
    by_text = {}
    by_id = {}
    for question, paper in rows:
        text = (question.question_text or question.original_question_text or "").strip()
        if not text:
            continue
        by_text.setdefault(_question_key(text), (question, paper, text))
        by_id[question.id] = (question, paper, text)

    resolved = []
    unknown = []
    for index, item in enumerate(args.questions):
        record = by_id.get(item.question_id) if item.question_id else None
        if record is None:
            record = by_text.get(_question_key(item.question))
        if record is None:
            unknown.append(index)
            continue
        question, paper, text = record
        resolved.append(
            {
                "question": text,
                "paper_id": paper.id,
                "paper_title": paper.title,
                "year": paper.year,
                "marks": item.marks or question.marks,
                "question_id": question.id,
            }
        )

    if unknown:
        return {
            "error": "Some questions are not in the library, so no answer was written.",
            "unknown_indexes": unknown,
            "note": "Use extract_questions first and pass questions from that result.",
        }
    if not resolved:
        return {"error": "No matching library question was found."}

    from app.services.study_report import verify_answer, write_answers

    written = await write_answers(resolved, ctx.context, concurrency=3)
    for item, output in zip(resolved, written):
        ctx.questions.append(item)
        if output.get("answer"):
            output["verification"] = verify_answer(
                item["question"], output["answer"], item.get("marks")
            )
    return {
        "answers": written,
        "count": len(written),
        "note": "AI study help, not an official university answer key.",
    }


async def _tool_verify_answers(ctx: ToolContext, args: VerifyAnswersArgs) -> Dict[str, Any]:
    from app.services.study_report import verify_answer

    checks = [
        {"question": item.question, **verify_answer(item.question, item.answer, item.marks)}
        for item in args.items
    ]
    return {"checks": checks, "flagged": sum(1 for c in checks if not c.get("ok"))}


async def _tool_generate_pdf(ctx: ToolContext, args: GeneratePdfArgs) -> Dict[str, Any]:
    if not args.confirm:
        ctx.needs_confirmation.append("generate_pdf")
        return {
            "needs_confirmation": True,
            "message": (
                "This queues a real PDF report. Ask the student to confirm first, "
                "then call this tool again with confirm=true."
            ),
        }

    from app.services.report_jobs import enqueue_report, job_public

    questions = [
        {
            "question": item.question,
            "answer": item.answer,
            "marks": item.marks,
            "section": item.section,
            "years": item.years,
            "distinct_papers": item.distinct_papers,
        }
        for item in args.questions
    ]
    if args.mode == "analysis" and not questions:
        questions = [
            {
                "question": group.get("question", ""),
                "section": None,
                "years": group.get("years", []),
                "distinct_papers": group.get("distinct_papers"),
            }
            for group in ((ctx.repeats or {}).get("groups") or [])[:MAX_TOOL_QUESTIONS]
        ]
    elif not questions:
        questions = [
            {
                "question": item.get("question", ""),
                "marks": item.get("marks"),
                "section": item.get("section"),
                "years": [item["year"]] if item.get("year") else [],
                "distinct_papers": 1,
            }
            for item in ctx.questions[:MAX_TOOL_QUESTIONS]
        ]

    questions = [q for q in questions if q.get("question")]
    if not questions:
        return {
            "error": "No real questions are available for a report.",
            "note": "Retrieve questions first, then create the PDF.",
        }

    context = ctx.merged()
    job = await enqueue_report(
        ctx.db,
        title=args.title,
        context=context,
        questions=questions,
        notes=[
            "AI-generated study help. This is not an official university answer key.",
            "Questions and years come from the SmartPYQ library.",
        ],
        mode=args.mode,
        sections=args.sections,
    )
    data = job_public(job)
    data["status_url"] = f"/api/v1/assistant/reports/jobs/{job.job_id}"
    data["note"] = (
        "The PDF is built in the background. Tell the student this exact status link: "
        f"/api/v1/assistant/reports/jobs/{job.job_id} — it returns a download link when ready."
    )
    return data


async def _tool_start_practice(ctx: ToolContext, args: StartPracticeArgs) -> Dict[str, Any]:
    from app.models.question import PracticeAttempt, Question

    if not ctx.user_id:
        return {"error": "Sign in to start a practice session.", "auth_required": True}

    questions = []
    if args.question_id:
        row = await ctx.db.execute(select(Question).where(Question.id == args.question_id))
        question = row.scalars().first()
        if not question:
            return {"error": "Question not found.", "question_id": args.question_id}
        questions = [question]
    else:
        rows = await _library_questions(ctx, args.subject or ctx.context.get("subject"))
        questions = [q for q, _p in rows[: args.count]]
        if not questions:
            return {"error": "No library questions match this subject."}

    attempts = []
    for question in questions[: args.count]:
        attempt = PracticeAttempt(
            user_id=ctx.user_id,
            question_id=question.id,
            status="attempted",
        )
        ctx.db.add(attempt)
        attempts.append(attempt)
    await ctx.db.commit()
    for attempt in attempts:
        await ctx.db.refresh(attempt)
    return {
        "session": [
            {
                "attempt_id": attempt.id,
                "question_id": attempt.question_id,
                "question": (question.question_text or question.original_question_text or "").strip(),
                "marks": question.marks,
            }
            for attempt, question in zip(attempts, questions)
        ],
        "count": len(attempts),
        "note": "One question at a time. Ask the student to answer, then give feedback.",
    }


async def _tool_student_context(ctx: ToolContext, _args: StudentContextArgs) -> Dict[str, Any]:
    from app.models.paper import Paper, PaperStatus

    rows = (
        await ctx.db.execute(
            select(Paper.subject, func.count(Paper.id))
            .where(Paper.status == PaperStatus.APPROVED)
            .group_by(Paper.subject)
        )
    ).all()
    return {
        "context": {k: v for k, v in ctx.context.items() if v not in (None, "")},
        "subjects": ctx.subjects,
        "paper_counts": {subject: count for subject, count in rows if subject},
        "authenticated": bool(ctx.user_id),
    }


async def _tool_update_context(ctx: ToolContext, args: UpdateContextArgs) -> Dict[str, Any]:
    for key, value in args.dict().items():
        if value not in (None, ""):
            ctx.context[key] = value
    return {
        "context": {k: v for k, v in ctx.context.items() if v not in (None, "")},
        "note": "Use this saved context in later answers.",
    }


_DISPATCH = {
    "search_papers": _tool_search_papers,
    "get_paper_details": _tool_paper_details,
    "download_paper": _tool_download_paper,
    "extract_questions": _tool_extract_questions,
    "analyze_repeated_questions": _tool_repeats,
    "analyze_topics": _tool_topics,
    "generate_answers": _tool_generate_answers,
    "verify_answers": _tool_verify_answers,
    "generate_pdf": _tool_generate_pdf,
    "start_practice": _tool_start_practice,
    "get_student_context": _tool_student_context,
    "update_session_context": _tool_update_context,
}


async def dispatch_tool(name: str, arguments: Dict[str, Any], ctx: ToolContext) -> Dict[str, Any]:
    """Validate arguments and run one tool. Never raises."""
    model = TOOL_MODELS.get(name)
    if model is None:
        return {"error": f"Unknown tool: {name}"}
    try:
        args = model.parse_obj(arguments or {})
    except ValidationError as exc:
        return {
            "error": "Invalid tool arguments.",
            "details": [
                {"field": ".".join(str(p) for p in error["loc"]), "message": error["msg"]}
                for error in exc.errors()
            ],
        }
    handler = _DISPATCH[name]
    try:
        result = await handler(ctx, args)
    except Exception:
        logger.exception("Assistant tool %s failed", name)
        return {"error": f"The {name} tool failed. Tell the student the data could not be read."}
    ctx.calls.append(name)
    return result
