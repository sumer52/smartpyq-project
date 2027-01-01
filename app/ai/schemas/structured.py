"""Validated structured AI response schema (Adaptive Generative UI).

The AI never returns arbitrary HTML/JS. It returns a list of typed
components from this closed registry; the frontend renders each type with
its own component and falls back to ``fallback_text`` for anything it does
not recognise. Every payload is validated here (Pydantic) and again in the
frontend before rendering.
"""
from __future__ import annotations

import math
import re
from typing import List, Literal, Optional, Union

from pydantic import BaseModel, Field, field_validator, model_validator


class TextComponent(BaseModel):
    type: Literal["text"] = "text"
    markdown: str = Field(..., max_length=12000)


class ExplanationComponent(BaseModel):
    type: Literal["explanation"] = "explanation"
    title: str = Field("", max_length=200)
    markdown: str = Field(..., max_length=12000)
    steps: List[str] = Field(default_factory=list, max_length=30)
    exam_tip: str = Field("", max_length=1000)


class SourceCitation(BaseModel):
    paper_id: Optional[int] = None
    paper_title: str = Field("", max_length=300)
    subject: str = Field("", max_length=120)
    semester: str = Field("", max_length=40)
    year: Optional[int] = None
    page: Optional[int] = None
    is_demo: bool = False


class QuestionCard(BaseModel):
    question_id: Optional[int] = None
    text: str = Field(..., max_length=3000)
    subject: str = Field("", max_length=120)
    year: Optional[int] = None
    marks: Optional[float] = None
    frequency: int = 1
    relation: Literal["exact_repeat", "similar", "frequent_topic", "ai_generated", "predicted", "source"] = "source"
    is_demo: bool = False
    citation: Optional[SourceCitation] = None


class QuestionListComponent(BaseModel):
    type: Literal["question_list"] = "question_list"
    title: str = Field("", max_length=200)
    questions: List[QuestionCard] = Field(default_factory=list, max_length=50)


class TableComponent(BaseModel):
    type: Literal["table"] = "table"
    title: str = Field("", max_length=200)
    columns: List[str] = Field(..., max_length=8)
    rows: List[List[str]] = Field(default_factory=list, max_length=100)
    note: str = Field("", max_length=1000)


class ChartComponent(BaseModel):
    """Bar chart data. Only ever built from genuine corpus counts."""

    type: Literal["chart"] = "chart"
    title: str = Field("", max_length=200)
    unit: str = Field("", max_length=40)
    bars: List[dict] = Field(default_factory=list, max_length=30)  # {label, value}
    note: str = Field("", max_length=1000)


class MathematicsComponent(BaseModel):
    type: Literal["mathematics"] = "mathematics"
    latex: str = Field(..., max_length=4000)
    display: bool = True
    caption: str = Field("", max_length=500)


class CodeComponent(BaseModel):
    type: Literal["code_block"] = "code_block"
    language: str = Field("text", max_length=30)
    code: str = Field(..., max_length=12000)
    sample_input: str = Field("", max_length=2000)
    sample_output: str = Field("", max_length=2000)
    complexity: str = Field("", max_length=500)


class ChecklistItem(BaseModel):
    label: str = Field(..., max_length=300)
    detail: str = Field("", max_length=1000)


class ChecklistComponent(BaseModel):
    type: Literal["revision_checklist"] = "revision_checklist"
    title: str = Field("", max_length=200)
    items: List[ChecklistItem] = Field(default_factory=list, max_length=60)


class StudyPlanDay(BaseModel):
    day: str = Field(..., max_length=60)
    focus: str = Field(..., max_length=300)
    tasks: List[str] = Field(default_factory=list, max_length=20)


class StudyPlanComponent(BaseModel):
    type: Literal["study_plan"] = "study_plan"
    title: str = Field("", max_length=200)
    days: List[StudyPlanDay] = Field(default_factory=list, max_length=31)
    note: str = Field("", max_length=1000)


class Flashcard(BaseModel):
    front: str = Field(..., max_length=2000)
    back: str = Field(..., max_length=4000)


class FlashcardsComponent(BaseModel):
    type: Literal["flashcards"] = "flashcards"
    title: str = Field("", max_length=200)
    cards: List[Flashcard] = Field(default_factory=list, max_length=50)


class QuizQuestion(BaseModel):
    question: str = Field(..., max_length=2000)
    options: List[str] = Field(default_factory=list, max_length=6)
    answer_index: Optional[int] = None
    explanation: str = Field("", max_length=2000)
    source: Literal["pyq", "ai_generated"] = "ai_generated"


class QuizComponent(BaseModel):
    type: Literal["quiz"] = "quiz"
    title: str = Field("", max_length=200)
    questions: List[QuizQuestion] = Field(default_factory=list, max_length=30)
    note: str = Field("", max_length=1000)


class PredictedSection(BaseModel):
    name: str = Field(..., max_length=120)
    marks: Optional[float] = None
    questions: List[str] = Field(default_factory=list, max_length=30)
    rationale: str = Field("", max_length=1000)


class PredictedPaperComponent(BaseModel):
    type: Literal["predicted_paper"] = "predicted_paper"
    title: str = Field(..., max_length=200)
    label: str = Field(
        "AI practice prediction — not a real Osmania University paper and not a guarantee.",
        max_length=300,
    )
    sections: List[PredictedSection] = Field(default_factory=list, max_length=10)
    based_on: str = Field("", max_length=1000)


class QuickRepliesComponent(BaseModel):
    type: Literal["quick_replies"] = "quick_replies"
    options: List[str] = Field(default_factory=list, max_length=8)


class WarningComponent(BaseModel):
    type: Literal["warning"] = "warning"
    markdown: str = Field(..., max_length=2000)


class ProgressComponent(BaseModel):
    type: Literal["progress_report"] = "progress_report"
    title: str = Field("", max_length=200)
    rows: List[dict] = Field(default_factory=list, max_length=30)  # {label, value}
    note: str = Field("", max_length=1000)


class FlowchartNode(BaseModel):
    id: str = Field(..., max_length=40)
    label: str = Field(..., max_length=200)
    kind: Literal["start", "step", "decision", "end"] = "step"

    @field_validator("id")
    @classmethod
    def _safe_id(cls, value: str) -> str:
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", value or ""):
            raise ValueError("flowchart node id must be alphanumeric, '-' or '_'")
        return value


class FlowchartEdge(BaseModel):
    source: str = Field(..., max_length=40)
    target: str = Field(..., max_length=40)
    label: str = Field("", max_length=80)


class FlowchartComponent(BaseModel):
    """Data-driven step diagram. Plain node/edge data only — no HTML/JS."""

    type: Literal["flowchart"] = "flowchart"
    title: str = Field("", max_length=200)
    nodes: List[FlowchartNode] = Field(..., min_length=1, max_length=30)
    edges: List[FlowchartEdge] = Field(default_factory=list, max_length=60)
    note: str = Field("", max_length=1000)
    text_alternative: str = Field("", max_length=2000)

    @model_validator(mode="after")
    def _graph_is_sound(self):
        ids = [node.id for node in self.nodes]
        if len(set(ids)) != len(ids):
            raise ValueError("flowchart node ids must be unique")
        known = set(ids)
        for edge in self.edges:
            if edge.source not in known or edge.target not in known:
                raise ValueError("flowchart edges must reference known nodes")
            if edge.source == edge.target:
                raise ValueError("flowchart self-edges are not allowed")
        return self


class MathGraphPoint(BaseModel):
    x: float
    y: float
    label: str = Field("", max_length=80)

    @field_validator("x", "y")
    @classmethod
    def _finite(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("graph points must be finite numbers")
        return value


class MathGraphSeries(BaseModel):
    name: str = Field("", max_length=120)
    points: List[MathGraphPoint] = Field(..., min_length=1, max_length=60)


class MathGraphComponent(BaseModel):
    """Numeric series plotted by the frontend; never an expression to eval."""

    type: Literal["math_graph"] = "math_graph"
    title: str = Field("", max_length=200)
    x_label: str = Field("", max_length=80)
    y_label: str = Field("", max_length=80)
    series: List[MathGraphSeries] = Field(..., min_length=1, max_length=4)
    note: str = Field("", max_length=1000)
    text_alternative: str = Field("", max_length=2000)


class PdfPreviewComponent(BaseModel):
    """Preview of an existing approved paper, referenced by id only.

    The frontend builds the download URL from ``paper_id`` against the
    configured backend origin, so no arbitrary URL can be injected.
    Sample papers keep ``is_demo`` + the small sample notice.
    """

    type: Literal["pdf_preview"] = "pdf_preview"
    paper_id: int = Field(..., gt=0)
    title: str = Field(..., max_length=300)
    subject: str = Field("", max_length=120)
    semester: str = Field("", max_length=40)
    year: Optional[int] = None
    is_demo: bool = False
    notice: str = Field("", max_length=300)


Component = Union[
    TextComponent,
    ExplanationComponent,
    QuestionListComponent,
    TableComponent,
    ChartComponent,
    MathematicsComponent,
    CodeComponent,
    ChecklistComponent,
    StudyPlanComponent,
    FlashcardsComponent,
    QuizComponent,
    PredictedPaperComponent,
    QuickRepliesComponent,
    WarningComponent,
    ProgressComponent,
    FlowchartComponent,
    MathGraphComponent,
    PdfPreviewComponent,
]

COMPONENT_TYPES = {
    "text", "explanation", "question_list", "table", "chart", "mathematics",
    "code_block", "revision_checklist", "study_plan", "flashcards", "quiz",
    "predicted_paper", "quick_replies", "warning", "progress_report",
    "flowchart", "math_graph", "pdf_preview",
}


class StructuredReply(BaseModel):
    intent: str = Field("text", max_length=60)
    components: List[Component] = Field(default_factory=list, max_length=20)
    fallback_text: str = Field("", max_length=12000)
    language: str = Field("en", max_length=20)
