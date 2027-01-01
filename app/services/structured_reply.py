"""Intent -> structured component builder for the AI Learning Assistant.

Components are built only from the genuine approved corpus (demo papers
labelled, never presented as authentic PYQs). When the corpus cannot
support a chart/table/prediction, the reply says so instead of inventing
numbers. Free-form explanation stays as markdown text — cards and charts
are never forced.
"""
from __future__ import annotations

import re
from collections import Counter

from app.ai.analytics.repetition import load_corpus, repeat_groups, topic_coverage
from app.ai.schemas.structured import (
    ChartComponent,
    ChecklistComponent,
    ChecklistItem,
    ExplanationComponent,
    FlashcardsComponent,
    Flashcard,
    PredictedPaperComponent,
    PredictedSection,
    ProgressComponent,
    QuestionCard,
    QuestionListComponent,
    QuickRepliesComponent,
    SourceCitation,
    StructuredReply,
    StudyPlanComponent,
    StudyPlanDay,
    TableComponent,
    TextComponent,
    WarningComponent,
)

INTENT_PATTERNS = [
    ("greeting", re.compile(r"^\s*(hi|hello|hey|namaste|assalam|good (morning|evening|afternoon))\b", re.I)),
    ("repeated", re.compile(r"\b(repeated|repeats|most (asked|important)|important questions|frequency)\b", re.I)),
    ("weightage", re.compile(r"\b(weightage|marks distribution|topic.*marks|unit.*weight)\b", re.I)),
    ("compare", re.compile(r"\b(compare|difference between|vs\.?|versus)\b", re.I)),
    ("predict", re.compile(r"\b(predict|prediction|model paper|expected questions|guess paper)\b", re.I)),
    ("plan", re.compile(r"\b(\d+\s*-?\s*day|study plan|revision plan|plan my exam|timetable)\b", re.I)),
    ("revise", re.compile(r"\b(revise|revision|flashcards?|checklist|last minute)\b", re.I)),
    ("progress", re.compile(r"\b(my (progress|preparation)|how (am i|prepared)|weak topics)\b", re.I)),
    ("code", re.compile(r"\b(code|program|python|java|c\+\+|sql query|algorithm)\b", re.I)),
    ("definition", re.compile(r"^\s*(what is|define|meaning of|explain)\b", re.I)),
]


def detect_intent(query: str) -> str:
    for name, pattern in INTENT_PATTERNS:
        if pattern.search(query or ""):
            return name
    return "text"


def _demo_warning(questions) -> WarningComponent | None:
    if any(q.is_demo for q in questions):
        return WarningComponent(
            markdown="Some evidence below comes from **demo papers** (samples kept for trying the site), "
                     "not real Osmania University papers. It is labelled wherever it appears."
        )
    return None


def _question_card(q, frequency=1, relation="source") -> QuestionCard:
    return QuestionCard(
        question_id=q.db_id,
        text=q.text[:3000],
        subject=q.subject or "",
        year=q.year,
        marks=q.marks,
        frequency=frequency,
        relation=relation,
        is_demo=bool(q.is_demo),
        citation=SourceCitation(
            paper_id=q.paper_id, paper_title=q.paper_title or "",
            subject=q.subject or "", semester=q.semester or "",
            year=q.year, is_demo=bool(q.is_demo),
        ),
    )


async def build_structured_reply(db, query: str, subject=None, semester=None, language="en") -> StructuredReply:
    intent = detect_intent(query)
    components: list = []
    fallback = ""

    if intent == "greeting":
        text = "Hi! Ask me about a subject, repeated questions, or a revision plan."
        return StructuredReply(intent=intent, components=[TextComponent(markdown=text)],
                               fallback_text=text, language=language)

    if intent in ("text", "definition", "code", "compare"):
        # Free-form answers come from the chat model as markdown; the
        # structured layer does not force cards/charts onto them.
        return StructuredReply(intent=intent, components=[], fallback_text="", language=language)

    corpus = await load_corpus(db, subject=subject, semester=semester)
    questions = corpus.questions
    scope = subject or "the library"
    if not questions:
        text = (f"No approved papers with extracted questions are available for {scope} yet, "
                "so I cannot show evidence-based tables or charts. Share a paper via Contribute, "
                "or ask a general doubt.")
        return StructuredReply(intent=intent,
                               components=[WarningComponent(markdown=text)],
                               fallback_text=text, language=language)

    warning = _demo_warning(questions)

    if intent == "repeated":
        groups = repeat_groups(corpus)
        rows, cards = [], []
        by_id = {q.question_id: q for q in questions}
        for group in groups[:15]:
            members = group.get("members") or []
            first = by_id.get(members[0]["question_id"]) if members else None
            years = sorted({m.get("year") for m in members if m.get("year")})
            rows.append([
                (group.get("canonical_question") or "")[:160],
                str(group.get("distinct_paper_count") or len(members)),
                ", ".join(map(str, years)) or "—",
                "Demo" if group.get("is_demo") or (first and first.is_demo) else "Genuine",
            ])
            if first:
                cards.append(_question_card(first, frequency=group.get("distinct_paper_count") or 1,
                                            relation="exact_repeat"))
        if rows:
            components.append(TableComponent(
                title=f"Repeated questions — {scope}",
                columns=["Question", "Papers", "Years", "Source"],
                rows=rows,
                note="Exact/near repeats counted from approved papers only. Demo-derived rows are labelled.",
            ))
            components.append(QuestionListComponent(title="Evidence", questions=cards[:10]))
            fallback = f"{len(rows)} repeated question groups found for {scope}."
        else:
            text = f"No question is confirmed in two or more papers for {scope} yet."
            components.append(TextComponent(markdown=text))
            fallback = text

    elif intent == "weightage":
        coverage = topic_coverage(corpus)
        topics = coverage.get("topics") or []
        bars = [{"label": t.get("topic") or "Not detected", "value": t.get("questions") or t.get("count") or 0}
                for t in topics[:12]]
        bars = [b for b in bars if b["value"]]
        if bars:
            components.append(ChartComponent(
                title=f"Questions by topic — {scope}", unit="questions", bars=bars,
                note=f"Counted from {corpus.papers_total} approved paper(s), {len(questions)} extracted questions.",
            ))
            components.append(TableComponent(
                title="Topic counts", columns=["Topic", "Questions"],
                rows=[[b["label"], str(b["value"])] for b in bars],
            ))
            fallback = f"Topic weightage from {len(questions)} extracted questions."
        else:
            text = "Topic labels are not available for this selection yet, so no weightage chart can be shown honestly."
            components.append(WarningComponent(markdown=text))
            fallback = text

    elif intent == "predict":
        groups = repeat_groups(corpus)
        top = [g.get("canonical_question") or "" for g in groups[:10] if g.get("canonical_question")]
        if not top:
            top = [q.text for q in questions[:10]]
        components.append(PredictedPaperComponent(
            title=f"Predicted practice paper — {scope}",
            sections=[PredictedSection(
                name="Most-supported questions",
                questions=[t[:500] for t in top],
                rationale="Ranked by repetition across the approved papers available; "
                          "no marking scheme is invented where the source papers do not state one.",
            )],
            based_on=f"{corpus.papers_total} approved paper(s), {len(questions)} extracted questions"
                     + (" (includes labelled demo papers)" if any(q.is_demo for q in questions) else ""),
        ))
        fallback = "AI practice prediction based on available papers — not a real paper or a guarantee."

    elif intent in ("plan", "revise"):
        match = re.search(r"(\d+)\s*-?\s*day", query or "", re.I)
        days_n = min(int(match.group(1)), 31) if match else 7
        topics = [t for t, _ in Counter(q.topic or q.subject for q in questions if q.topic or q.subject).most_common(days_n)]
        if intent == "plan":
            days = [StudyPlanDay(day=f"Day {i + 1}", focus=topic,
                                 tasks=[f"Revise {topic} notes", "Answer past questions on this topic",
                                        "Mark weak points for the final day"])
                    for i, topic in enumerate(topics)]
            components.append(StudyPlanComponent(
                title=f"{days_n}-day revision plan — {scope}", days=days,
                note="Topics ordered by how often they appear in the available papers.",
            ))
            fallback = f"{days_n}-day plan covering {len(days)} topics from available papers."
        else:
            components.append(ChecklistComponent(
                title=f"Revision checklist — {scope}",
                items=[ChecklistItem(label=t) for t in topics],
            ))
            cards = [Flashcard(front=q.text[:500],
                               back="See the source paper for the full question and any teacher answer.")
                     for q in questions[:10]]
            if cards:
                components.append(FlashcardsComponent(title="Question flashcards (from papers)", cards=cards))
            fallback = f"Revision checklist with {len(topics)} topics."

    elif intent == "progress":
        components.append(ProgressComponent(
            title="What the library can tell us",
            rows=[
                {"label": "Approved papers in scope", "value": corpus.papers_total},
                {"label": "Extracted questions", "value": len(questions)},
                {"label": "Subjects with papers", "value": len({q.subject for q in questions if q.subject})},
            ],
            note="Personal progress is only shown from your real activity; nothing here is estimated.",
        ))
        fallback = f"{corpus.papers_total} papers and {len(questions)} questions in scope."

    if warning:
        components.insert(0, warning)
    components.append(QuickRepliesComponent(options=[
        "Show repeated questions", "Topic weightage", "7-day revision plan", "Predicted paper",
    ]))
    return StructuredReply(intent=intent, components=components,
                           fallback_text=fallback, language=language)
