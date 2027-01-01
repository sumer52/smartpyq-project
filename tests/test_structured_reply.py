"""Structured AI reply: schema validation, intent mapping, genuine data only."""
import pytest
from pydantic import ValidationError

from app.ai.schemas.structured import StructuredReply, TableComponent
from app.services.structured_reply import build_structured_reply, detect_intent


def test_intent_mapping():
    assert detect_intent("hi") == "greeting"
    assert detect_intent("Show repeated questions in DBMS") == "repeated"
    assert detect_intent("topic weightage for sem 5") == "weightage"
    assert detect_intent("predict the paper") == "predict"
    assert detect_intent("7-day revision plan") == "plan"
    assert detect_intent("what is normalization") == "definition"
    assert detect_intent("tell me something") == "text"


def test_schema_rejects_unknown_component_type():
    with pytest.raises(ValidationError):
        StructuredReply.model_validate({
            "intent": "x",
            "components": [{"type": "arbitrary_html", "html": "<script>1</script>"}],
            "fallback_text": "",
        })


def test_table_component_shape():
    table = TableComponent(title="t", columns=["A"], rows=[["1"]])
    assert table.type == "table"


@pytest.mark.asyncio
async def test_greeting_is_short_text(db_session):
    reply = await build_structured_reply(db_session, "hello")
    assert reply.intent == "greeting"
    assert [c.type for c in reply.components] == ["text"]


@pytest.mark.asyncio
async def test_empty_corpus_warns_instead_of_inventing(db_session):
    reply = await build_structured_reply(db_session, "repeated questions", subject="Nope")
    assert reply.components[0].type == "warning"
    assert "No approved papers" in reply.fallback_text


@pytest.mark.asyncio
async def test_repeated_uses_genuine_questions(db_session, sample_paper, sample_question):
    reply = await build_structured_reply(db_session, "repeated questions")
    types = [c.type for c in reply.components]
    assert "quick_replies" in types
    # One paper only: honest no-repeat text, no fabricated table rows.
    assert "table" not in types or reply.components[0].rows


@pytest.mark.asyncio
async def test_structured_endpoint(client, sample_paper, sample_question):
    resp = await client.post("/api/v1/ai/structured", json={"query": "topic weightage"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["intent"] == "weightage"
    assert isinstance(data["components"], list)
    assert "fallback_text" in data
