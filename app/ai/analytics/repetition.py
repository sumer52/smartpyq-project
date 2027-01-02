"""Read-only corpus and analytics for the AI endpoints.

Every number here is computed from rows in the existing ``papers`` and
``questions`` tables for APPROVED papers.  Nothing is invented, and a subject
with no extracted questions returns an explicit empty result with a coverage
note instead of a demonstration number.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.repetition.detector import EXACT, NEAR_DUPLICATE, SAME_TOPIC, UNRELATED, classify_pair
from app.ai.repetition.grouping import RepeatMember, build_repeat_groups
from app.ai.normalization.core import command_verb, normalize_text

MAX_CORPUS_QUESTIONS = 600

# Short TTL corpus cache: the corpus/index were rebuilt from the DB on
# every AI request, which made /ai/ask crawl on the free worker. 60s keeps
# answers fresh enough (new approvals appear within a minute) while repeat
# requests reuse the loaded rows. Keyed by DB bind so tests/other engines
# never share a corpus.
import time as _time
_CORPUS_CACHE: dict = {}
CORPUS_CACHE_TTL = 60.0


def clear_corpus_cache() -> None:
    _CORPUS_CACHE.clear()


@dataclass
class CorpusQuestion:
    question_id: str
    db_id: int
    text: str
    subject: str
    semester: str
    paper_id: int
    paper_key: str
    paper_title: str
    year: Optional[int]
    section: Optional[str] = None
    marks: Optional[int] = None
    topic: Optional[str] = None
    is_demo: bool = False

    @property
    def normalized(self) -> str:
        return normalize_text(self.text)

    def to_dict(self) -> dict:
        return {
            "question_id": self.question_id,
            "id": self.db_id,
            "text": self.text,
            "subject": self.subject,
            "semester": self.semester,
            "paper_id": self.paper_id,
            "paper_key": self.paper_key,
            "paper_title": self.paper_title,
            "year": self.year,
            "section": self.section,
            "marks": self.marks,
            "topic": self.topic,
            "is_demo": self.is_demo,
            "needs_visual_review": False,
        }


@dataclass
class Corpus:
    questions: List[CorpusQuestion] = field(default_factory=list)
    papers_total: int = 0
    truncated: bool = False

    @property
    def empty(self) -> bool:
        return not self.questions


def clean_question_text(text: str) -> str:
    """Strip exam-section instructions accidentally extracted with a question."""
    import re as _re
    t = (text or "").strip()
    t = _re.sub(r"^(?:PART\s*[AB]\b[^:.\n]*(?:answer[^:.\n]*)?[:.\-–—]\s*)", "", t, flags=_re.I)
    t = _re.sub(r"^(?:answer\s+(?:any\s+)?(?:five|5|all)[^:.\n]*[:.\-–—]\s*)", "", t, flags=_re.I)
    return t.strip()

async def load_corpus(
    db: AsyncSession,
    subject: Optional[str] = None,
    semester: Optional[str] = None,
    years: Optional[Sequence[int]] = None,
    paper_ids: Optional[Sequence[int]] = None,
) -> Corpus:
    """Load approved-paper questions for the AI views (60s TTL cache)."""
    cache_key = (
        id(db.get_bind()) if hasattr(db, "get_bind") else None,
        (subject or "").strip().lower(), (semester or "").strip().lower(),
        tuple(sorted(years or [])), tuple(sorted(paper_ids or [])),
    )
    hit = _CORPUS_CACHE.get(cache_key)
    if hit and _time.monotonic() - hit[0] < CORPUS_CACHE_TTL:
        return hit[1]
    corpus = await _load_corpus_uncached(db, subject, semester, years, paper_ids)
    if len(_CORPUS_CACHE) > 64:
        _CORPUS_CACHE.clear()
    _CORPUS_CACHE[cache_key] = (_time.monotonic(), corpus)
    return corpus


async def _load_corpus_uncached(db, subject=None, semester=None, years=None, paper_ids=None) -> Corpus:
    from app.models.paper import Paper, PaperStatus
    from app.models.question import Question
    from app.services.paper_provenance import is_demo_paper

    conditions = [Paper.status == PaperStatus.APPROVED]
    if subject:
        conditions.append(Paper.subject.ilike(f"%{subject}%"))
    if semester:
        conditions.append(Paper.semester.ilike(f"%{semester}%"))
    if years:
        conditions.append(Paper.year.in_(list(years)))
    if paper_ids:
        conditions.append(Paper.id.in_(list(paper_ids)))

    rows = (await db.execute(
        select(Question, Paper)
        .join(Paper, Question.paper_id == Paper.id)
        .where(*conditions)
        .order_by(Paper.year.asc(), Question.paper_id.asc(), Question.id.asc())
        .limit(MAX_CORPUS_QUESTIONS + 1)
    )).all()

    truncated = len(rows) > MAX_CORPUS_QUESTIONS
    rows = rows[:MAX_CORPUS_QUESTIONS]

    questions: List[CorpusQuestion] = []
    for question, paper in rows:
        # Sample/demo papers are format examples, never historical evidence:
        # exclude them from repeated-question and topic statistics.
        if is_demo_paper(paper):
            continue
        text = clean_question_text(question.original_question_text or question.question_text or "")
        if not text:
            continue
        questions.append(
            CorpusQuestion(
                question_id=f"q{question.id}",
                db_id=question.id,
                text=text,
                subject=question.subject or paper.subject or "",
                semester=paper.semester or "",
                paper_id=paper.id,
                paper_key=f"paper_{paper.id}",
                paper_title=paper.title,
                year=paper.year,
                section=question.section,
                marks=question.marks,
                topic=question.topic,
                is_demo=is_demo_paper(paper),
            )
        )

    total_papers = len({q.paper_id for q in questions})
    return Corpus(questions=questions, papers_total=total_papers, truncated=truncated)


def corpus_documents(corpus: Corpus) -> List[dict]:
    return [
        {
            "question_id": q.question_id,
            "text": q.text,
            "subject": q.subject,
            "semester": q.semester,
            "paper_id": q.paper_id,
            "paper_key": q.paper_key,
            "paper_title": q.paper_title,
            "year": q.year,
            "page": None,
            "section": q.section,
            "marks": q.marks,
            "topic": q.topic,
            "is_demo": q.is_demo,
        }
        for q in corpus.questions
    ]


def repeat_groups(corpus: Corpus) -> List[dict]:
    """Build conservative repeat groups with real paper/year evidence."""
    members = [
        RepeatMember(
            question_id=q.question_id,
            text=q.text,
            paper_key=q.paper_key,
            year=q.year,
            page=None,
            section=q.section or "",
            marks=q.marks,
            topic=q.topic,
        )
        for q in corpus.questions
    ]
    # Pairwise grouping is quadratic. Above 200 questions, compare inside
    # topic buckets only: two questions without a shared topic label cannot be
    # an exact/near repeat under the classifier's own rules.
    if len(members) > 200:
        buckets: Dict[str, List[RepeatMember]] = defaultdict(list)
        for member in members:
            buckets[member.topic or "Not detected"].append(member)
        clusters = []
        for bucket in buckets.values():
            clusters.extend(build_repeat_groups(bucket))
        clusters = [c for c in clusters if len(c.members) >= 2]
        for index, cluster in enumerate(clusters, start=1):
            cluster.group_id = f"g{index}"
    else:
        clusters = build_repeat_groups(members)
    by_id = {q.question_id: q for q in corpus.questions}
    out = []
    for cluster in clusters:
        payload = cluster.to_dict()
        for member in payload["members"]:
            source = by_id.get(member["question_id"])
            member["paper_id"] = source.paper_id if source else None
            member["paper_title"] = source.paper_title if source else None
            member["is_demo"] = source.is_demo if source else False
        payload["coverage_note"] = (
            "Based on available and verified question papers "
            f"({corpus.papers_total} paper{'s' if corpus.papers_total != 1 else ''}). "
            "Historical frequency does not predict a future exam question."
        )
        out.append(payload)
    out.sort(key=lambda g: (-g["distinct_paper_count"], -g["occurrence_count"], g["group_id"]))
    return out


def pair_matrix(corpus: Corpus, limit: int = 4000) -> Dict[str, int]:
    """Counts of each relation across the corpus (capped, documented)."""
    counts = {EXACT: 0, NEAR_DUPLICATE: 0, SAME_TOPIC: 0, UNRELATED: 0}
    questions = corpus.questions
    comparisons = 0
    for i in range(len(questions)):
        for j in range(i + 1, len(questions)):
            if comparisons >= limit:
                return counts
            comparisons += 1
            verdict = classify_pair(
                questions[i].text, questions[j].text,
                topic_left=questions[i].topic, topic_right=questions[j].topic,
            )
            counts[verdict.label] += 1
    return counts


def topic_coverage(corpus: Corpus) -> dict:
    """Observed topics, question tasks and coverage limits."""
    total = len(corpus.questions)
    topics: Dict[str, dict] = {}
    tasks = Counter()
    for question in corpus.questions:
        tasks[command_verb(question.text).value] += 1
        label = question.topic or "Not detected"
        entry = topics.setdefault(
            label,
            {"topic": label, "count": 0, "paper_ids": set(), "years": set()},
        )
        entry["count"] += 1
        entry["paper_ids"].add(question.paper_id)
        if question.year is not None:
            entry["years"].add(question.year)

    ordered = sorted(topics.values(), key=lambda t: (-t["count"], t["topic"]))
    for entry in ordered:
        entry["papers_count"] = len(entry.pop("paper_ids"))
        entry["years"] = sorted(entry["years"])
        entry["share"] = round(100.0 * entry["count"] / total, 1) if total else 0.0

    return {
        "subject": corpus.questions[0].subject if corpus.questions else None,
        "total_questions": total,
        "papers_analyzed": corpus.papers_total,
        "topics": ordered,
        "question_tasks": [
            {"task": task, "count": count,
             "share": round(100.0 * count / total, 1) if total else 0.0}
            for task, count in tasks.most_common()
        ],
        "topics_detected": sum(1 for q in corpus.questions if q.topic),
        "coverage_note": (
            f"Observed across {corpus.papers_total} available paper"
            f"{'s' if corpus.papers_total != 1 else ''}. "
            "Topics absent here may still be in the syllabus; absence is a corpus gap, not evidence."
        ),
        "corpus_truncated": corpus.truncated,
    }


def year_comparison(corpus: Corpus, year_a: int, year_b: int) -> dict:
    """Recurring groups and topic overlap between two observed years."""
    groups = repeat_groups(corpus)
    recurring = []
    for group in groups:
        years = set(group["observed_years"])
        if year_a in years and year_b in years:
            recurring.append(group)
    topics_a = {q.topic for q in corpus.questions if q.year == year_a and q.topic}
    topics_b = {q.topic for q in corpus.questions if q.year == year_b and q.topic}
    return {
        "year_a": year_a,
        "year_b": year_b,
        "papers_a": len({q.paper_id for q in corpus.questions if q.year == year_a}),
        "papers_b": len({q.paper_id for q in corpus.questions if q.year == year_b}),
        "questions_a": sum(1 for q in corpus.questions if q.year == year_a),
        "questions_b": sum(1 for q in corpus.questions if q.year == year_b),
        "recurring_groups": recurring,
        "shared_topics": sorted(topics_a & topics_b),
        "new_in_b": sorted(topics_b - topics_a),
        "note": "Small samples can show differences that are not real trends.",
    }
