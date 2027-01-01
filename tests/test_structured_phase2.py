"""Phase 2 structured chat: localization, pdf_preview, math_graph, flowchart."""
import pytest
from pydantic import ValidationError

from app.ai.schemas.structured import (
    FlowchartComponent, MathGraphComponent, PdfPreviewComponent, StructuredReply,
)
from app.services.structured_reply import build_structured_reply, detect_intent, detect_language


def test_language_detection():
    assert detect_language("रिकर्शन क्या है", "auto") == "hi"
    assert detect_language("రికర్షన్ అంటే ఏమిటి", "auto") == "te"
    assert detect_language("recursion kya hai, samjhao", "auto") == "hinglish"
    assert detect_language("what is recursion", "auto") == "en"
    assert detect_language("what is recursion", "te") == "te"  # selector wins
    assert detect_language("hello", "xx") == "en"


def test_phase2_intents():
    assert detect_intent("show the DBMS paper pdf") == "paper"
    assert detect_intent("year wise graph of questions") == "graph"
    assert detect_intent("7 दिन की रिवीजन योजना") == "plan"
    assert detect_intent("ఊహించిన పేపర్") == "predict"


def test_flowchart_validation():
    ok = FlowchartComponent(nodes=[{"id": "a", "label": "Start"}, {"id": "b", "label": "End"}],
                            edges=[{"source": "a", "target": "b"}])
    assert ok.type == "flowchart"
    with pytest.raises(ValidationError):  # duplicate ids
        FlowchartComponent(nodes=[{"id": "a", "label": "x"}, {"id": "a", "label": "y"}])
    with pytest.raises(ValidationError):  # dangling edge
        FlowchartComponent(nodes=[{"id": "a", "label": "x"}],
                           edges=[{"source": "a", "target": "ghost"}])
    with pytest.raises(ValidationError):  # unsafe id
        FlowchartComponent(nodes=[{"id": "<script>", "label": "x"}])


def test_math_graph_validation():
    ok = MathGraphComponent(series=[{"name": "q", "points": [{"x": 2024, "y": 3}]}])
    assert ok.type == "math_graph"
    with pytest.raises(ValidationError):
        MathGraphComponent(series=[{"name": "q", "points": [{"x": float("inf"), "y": 1}]}])


def test_pdf_preview_validation():
    ok = PdfPreviewComponent(paper_id=7, title="Maths 2024", is_demo=True,
                             notice="Sample paper — not a real Osmania University paper.")
    assert ok.is_demo
    with pytest.raises(ValidationError):
        PdfPreviewComponent(paper_id=0, title="x")
    with pytest.raises(ValidationError):  # no arbitrary URL field in registry
        StructuredReply.model_validate({"components": [
            {"type": "pdf_preview", "paper_id": "https://evil.example/x.pdf", "title": "x"}]})


@pytest.mark.asyncio
async def test_paper_preview_uses_existing_paper(db_session, sample_paper, sample_question):
    reply = await build_structured_reply(db_session, "show paper pdf",
                                         subject="Database Management Systems")
    previews = [c for c in reply.components if c.type == "pdf_preview"]
    assert previews and previews[0].paper_id == sample_paper.id
    assert previews[0].title == sample_paper.title  # evidence title unchanged
    assert previews[0].is_demo is False


@pytest.mark.asyncio
async def test_year_graph_from_corpus(db_session, sample_paper, sample_question):
    reply = await build_structured_reply(db_session, "year wise graph")
    graphs = [c for c in reply.components if c.type == "math_graph"]
    assert graphs
    points = graphs[0].series[0].points
    assert [(p.x, p.y) for p in points] == [(2024.0, 1.0)]
    assert graphs[0].text_alternative == "2024: 1"


@pytest.mark.asyncio
async def test_plan_includes_flowchart(db_session, sample_paper, sample_question):
    reply = await build_structured_reply(db_session, "7-day revision plan")
    types = [c.type for c in reply.components]
    assert "study_plan" in types and "flowchart" in types
    flow = next(c for c in reply.components if c.type == "flowchart")
    assert flow.nodes[0].kind == "start" and flow.nodes[-1].kind == "end"
    assert len(flow.edges) == len(flow.nodes) - 1


@pytest.mark.asyncio
async def test_hindi_labels_evidence_unchanged(db_session, sample_paper, sample_question):
    reply = await build_structured_reply(db_session, "अनुमानित पेपर", language="hi")
    assert reply.language == "hi"
    predicted = next(c for c in reply.components if c.type == "predicted_paper")
    assert "अनुमानित" in predicted.title
    assert "गारंटी नहीं" in predicted.label
    # Evidence question text is never translated/altered.
    assert "Explain normalization in DBMS." in predicted.sections[0].questions
    quick = next(c for c in reply.components if c.type == "quick_replies")
    assert any("वेटेज" in option for option in quick.options)


@pytest.mark.asyncio
async def test_telugu_and_hinglish_warnings(db_session, sample_paper, sample_question):
    te = await build_structured_reply(db_session, "predicted paper", language="te")
    predicted = next(c for c in te.components if c.type == "predicted_paper")
    assert "గ్యారెంటీ కాదు" in predicted.label
    hg = await build_structured_reply(db_session, "predicted paper kya hai", language="auto")
    assert hg.language == "hinglish"
    predicted = next(c for c in hg.components if c.type == "predicted_paper")
    assert "guarantee nahi" in predicted.label


@pytest.mark.asyncio
async def test_structured_endpoint_context_and_language(client, sample_paper, sample_question):
    resp = await client.post("/api/v1/ai/structured", json={
        "query": "show paper pdf", "subject": "Database Management Systems",
        "year": 2024, "language": "hi"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["language"] == "hi"
    assert any(c["type"] == "pdf_preview" for c in data["components"])
    bad = await client.post("/api/v1/ai/structured", json={"query": "x", "year": 1200})
    assert bad.status_code == 422
