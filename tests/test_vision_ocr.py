"""Vision OCR transport: provider selection, retries, failures, no leaks."""

import io

import pytest
from PIL import Image

from app.services import vision_ocr
from app.services.vision_ocr import VisionOcrResult


def _image_bytes() -> bytes:
    img = Image.new("RGB", (400, 300), "white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class FakeResponse:
    def __init__(self, payload, status=200):
        self._payload = payload
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            import httpx
            request = httpx.Request("POST", "https://example.test")
            raise httpx.HTTPStatusError(
                "boom", request=request,
                response=httpx.Response(self.status_code, request=request),
            )

    def json(self):
        return self._payload


@pytest.fixture
def gemini(monkeypatch):
    monkeypatch.setattr(vision_ocr, "_configured_provider", lambda: "gemini")
    monkeypatch.setattr(vision_ocr.time, "sleep", lambda *_: None)
    return monkeypatch


def test_not_configured_skips_network(monkeypatch):
    monkeypatch.setattr(vision_ocr, "_configured_provider", lambda: None)

    def fail(*args, **kwargs):
        raise AssertionError("no request expected without a provider")

    monkeypatch.setattr(vision_ocr.httpx, "post", fail)
    result = vision_ocr.extract_text(_image_bytes())
    assert not result.ok
    assert result.error == "not_configured"


def test_gemini_success_strips_fences(gemini):
    gemini.setattr(
        vision_ocr.httpx, "post",
        lambda *a, **k: FakeResponse({
            "candidates": [{"content": {"parts": [
                {"text": "```text\n1. Evaluate $\\int_0^1 x dx$ (4 marks)\n```"}
            ]}}]
        }),
    )
    result = vision_ocr.extract_text(_image_bytes())
    assert result.ok
    assert result.provider == "gemini"
    assert result.text.startswith("1. Evaluate")
    assert "```" not in result.text


def test_transient_failure_is_retried_once(gemini):
    calls = {"n": 0}

    def post(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            return FakeResponse({}, status=503)
        return FakeResponse({
            "candidates": [{"content": {"parts": [{"text": "1. Define a stack."}]}}]
        })

    gemini.setattr(vision_ocr.httpx, "post", post)
    result = vision_ocr.extract_text(_image_bytes())
    assert result.ok
    assert calls["n"] == 2


def test_auth_failure_is_not_retried(gemini):
    calls = {"n": 0}

    def post(*args, **kwargs):
        calls["n"] += 1
        return FakeResponse({}, status=401)

    gemini.setattr(vision_ocr.httpx, "post", post)
    result = vision_ocr.extract_text(_image_bytes())
    assert not result.ok
    assert result.error == "auth"
    assert calls["n"] == 1


def test_openai_provider_path(monkeypatch):
    monkeypatch.setattr(vision_ocr, "_configured_provider", lambda: "openai")
    seen = {}

    def post(url, headers=None, json=None, timeout=None):
        seen["url"] = url
        seen["auth"] = headers.get("Authorization", "")
        seen["has_image"] = any(
            part.get("type") == "image_url"
            for part in json["messages"][1]["content"]
            if isinstance(part, dict)
        )
        return FakeResponse({"choices": [{"message": {"content": "1. Define a queue."}}]})

    monkeypatch.setattr(vision_ocr.httpx, "post", post)
    result = vision_ocr.extract_text(_image_bytes())
    assert result.ok
    assert result.provider == "openai"
    assert seen["has_image"]
    assert seen["auth"].startswith("Bearer ")
    assert seen["url"].endswith("/chat/completions")


def test_availability_never_exposes_keys(monkeypatch):
    monkeypatch.setattr(vision_ocr, "_configured_provider", lambda: "gemini")
    info = vision_ocr.availability()
    assert info["provider"] == "gemini"
    assert "key" not in str(info).lower()


def test_blank_page_is_reported_as_empty_not_success(gemini):
    gemini.setattr(
        vision_ocr.httpx, "post",
        lambda *a, **k: FakeResponse({
            "candidates": [{"content": {"parts": [{"text": "   "}]}}]
        }),
    )
    result = vision_ocr.extract_text(_image_bytes())
    assert not result.ok
    assert result.error == "empty"


@pytest.mark.parametrize("bad", [b"", b"not-an-image"])
def test_unreadable_image_bytes_fail_safely(gemini, bad):
    result = vision_ocr.extract_text(bad)
    assert not result.ok
    assert result.error == "encode_failed"


def test_document_analyzer_prefers_vision(monkeypatch):
    from app.services import document_analyzer

    img = Image.new("RGB", (600, 800), "white")

    monkeypatch.setattr(
        "app.services.vision_ocr.is_available", lambda: True
    )
    monkeypatch.setattr(
        "app.services.vision_ocr.extract_text",
        lambda data, page_number=1: VisionOcrResult(
            text="SECTION A 1. Define a stack. (4 marks)", provider="gemini"
        ),
    )
    monkeypatch.setattr(
        document_analyzer, "_ocr_pil_image",
        lambda _img: (_ for _ in ()).throw(AssertionError("local OCR should not run")),
    )

    text, metrics = document_analyzer._ocr_prepared_page(img)
    assert "Define a stack" in text
    assert any("vision model" in note for note in metrics["notes"])


def test_document_analyzer_reports_why_vision_failed(monkeypatch):
    from app.services import document_analyzer

    img = Image.new("RGB", (300, 400), "white")
    monkeypatch.setattr("app.services.vision_ocr.is_available", lambda: True)
    monkeypatch.setattr(
        "app.services.vision_ocr.extract_text",
        lambda data, page_number=1: VisionOcrResult(error="auth"),
    )
    monkeypatch.setattr(document_analyzer, "_ocr_pil_image", lambda _img: "1. fallback text")
    from app.services import image_pipeline, orientation
    monkeypatch.setattr(
        image_pipeline, "normalize_image",
        lambda img, **kw: (img, image_pipeline.ImageMetrics(width=300, height=400)),
    )
    monkeypatch.setattr(
        orientation, "detect_orientation",
        lambda img, ocr_probe=None: {"rotation": 0, "confidence": 1.0, "method": "test", "notes": []},
    )
    text, metrics = document_analyzer._ocr_prepared_page(img)
    assert text == "1. fallback text"
    assert any("vision:auth" in note for note in metrics["notes"])
