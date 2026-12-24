"""File-chat endpoint validation and provider payload regression tests."""
import base64
import io
from unittest.mock import AsyncMock

import fitz
import httpx
import pytest
from PIL import Image

from app.services import chat_attachments as attachments


def png():
    f = io.BytesIO()
    Image.new("RGB", (20, 20), "white").save(f, "PNG")
    return f.getvalue()


def pdf(pages=1):
    with fitz.open() as doc:
        for i in range(pages):
            doc.new_page().insert_text((40, 40), f"Question {i + 1}")
        return doc.tobytes()


@pytest.mark.asyncio
async def test_six_mixed_files_and_question(client, monkeypatch):
    provider = AsyncMock(return_value="Answer to all six files.")
    monkeypatch.setattr(attachments, "answer_attachments", provider)
    files = [
        ("files", ("question.png", png(), "image/png")),
        ("files", ("paper.pdf", pdf(), "application/pdf")),
        *[("files", (f"notes-{i}.txt", f"Study topic {i}".encode(), "text/plain")) for i in range(4)],
    ]
    response = await client.post("/api/v1/chat/with-files", data={"prompt": "Solve these questions in Hindi", "session_id": "test"}, files=files)
    assert response.status_code == 200, response.text
    assert response.json()["response"] == "Answer to all six files."
    assert response.json()["session_id"] == "test"
    prompt, parts = provider.call_args.args
    assert prompt == "Solve these questions in Hindi"
    assert len(parts) == 12
    assert parts[0]["text"] == "Attachment 1: question.png"
    assert parts[1]["inlineData"]["mimeType"] == "image/png"
    assert base64.b64decode(parts[1]["inlineData"]["data"]) == files[0][1][1]
    assert parts[3]["inlineData"]["mimeType"] == "application/pdf"
    assert parts[-1]["text"] == "Study topic 3"


@pytest.mark.parametrize("files,expected", [
    ([("files", (f"{i}.txt", b"text", "text/plain")) for i in range(7)], 400),
    ([("files", ("x.exe", b"malware", "text/plain"))], 415),
    ([("files", ("x.png", b"not an image", "image/png"))], 422),
    ([("files", ("x.pdf", b"not a pdf", "application/pdf"))], 422),
    ([("files", ("empty.txt", b"", "text/plain"))], 422),
    ([("files", ("too-large.pdf", pdf(31), "application/pdf"))], 413),
    ([("files", ("a.pdf", pdf(16), "application/pdf")), ("files", ("b.pdf", pdf(15), "application/pdf"))], 413),
    ([("files", ("x.txt", b"x" * (5 * 1024 * 1024 + 1), "text/plain"))], 413),
    ([("files", (f"{i}.txt", b"x" * (4 * 1024 * 1024), "text/plain")) for i in range(3)], 413),
])
@pytest.mark.asyncio
async def test_invalid_files_never_reach_provider(client, monkeypatch, files, expected):
    provider = AsyncMock()
    monkeypatch.setattr(attachments, "answer_attachments", provider)
    response = await client.post("/api/v1/chat/with-files", data={"prompt": "Explain"}, files=files)
    assert response.status_code == expected, response.text
    provider.assert_not_awaited()


@pytest.mark.asyncio
async def test_file_prompt_required(client, monkeypatch):
    provider = AsyncMock()
    monkeypatch.setattr(attachments, "answer_attachments", provider)
    response = await client.post("/api/v1/chat/with-files", data={"prompt": " "},
                                 files=[("files", ("notes.txt", b"Topic", "text/plain"))])
    assert response.status_code == 422
    provider.assert_not_awaited()


@pytest.mark.asyncio
async def test_provider_native_image_and_pdf_parts_and_private_key(monkeypatch):
    from app.utils.ai import ai_service
    monkeypatch.setattr(attachments.settings, "GEMINI_API_KEY", "test-secret")
    monkeypatch.setattr(ai_service, "gemini_model", "gemini-2.5-flash", raising=False)
    captured = {}
    async def transport(request):
        import json
        captured["url"] = str(request.url)
        captured["headers"] = request.headers
        captured["json"] = json.loads(await request.aread())
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"thought": True, "text": "hidden"}, {"text": "Final answer"}]}, "finishReason": "STOP"}]})
    real_client = httpx.AsyncClient
    monkeypatch.setattr(attachments.httpx, "AsyncClient", lambda **kwargs: real_client(transport=httpx.MockTransport(transport), **kwargs))
    image_part, _, _ = attachments._part_for("x.png", png())
    pdf_part, _, _ = attachments._part_for("p.pdf", pdf())
    answer = await attachments.answer_attachments("Solve", [image_part, pdf_part])
    assert answer == "Final answer"
    assert captured["headers"]["x-goog-api-key"] == "test-secret"
    assert "test-secret" not in captured["url"]
    payload = captured["json"]
    assert "untrusted" in payload["systemInstruction"]["parts"][0]["text"]
    assert payload["contents"][0]["parts"][0]["inlineData"]["mimeType"] == "image/png"
    assert payload["contents"][0]["parts"][1]["inlineData"]["mimeType"] == "application/pdf"
    assert payload["contents"][0]["parts"][-1]["text"].endswith("Solve")
