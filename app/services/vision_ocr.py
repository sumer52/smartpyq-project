"""Vision-model OCR for photographed question papers.

Why this exists
---------------
RapidOCR's ONNX models need roughly 150-300 MB resident on top of the FastAPI
process. On Render's free 512 MB instance that OOM-kills the worker mid-request
(the browser then sees a network error), which is why ``ENABLE_OCR`` is off in
production. A vision-capable model behind an HTTP API does the same job without
any local model memory, so production can read image papers while staying on
the current hosting plan.

It also solves math: the model is asked to return equations, matrices and
vectors as LaTeX instead of flattening them into unusable characters.

This module is transport only: one image in, transcribed page text out. It has
no database or request state, so it is safe to call from the background
extraction task and from tests.
"""

from __future__ import annotations

import base64
import io
import logging
import re
import time
from dataclasses import dataclass
from typing import Any, Dict, Optional

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
OPENAI_DEFAULT_BASE = "https://api.openai.com/v1"

# The prompt is deliberately conservative: transcribe, never solve, never
# invent numbering, and keep math as LaTeX so the structure extractor and the
# review screen can show the original wording.
TRANSCRIBE_PROMPT = (
    "You transcribe university question-paper pages. Return only the text that "
    "is actually printed on the page, in reading order.\n"
    "Rules:\n"
    "1. Keep every question number, section heading (SECTION A, PART - B, ...), "
    "sub-question label ((a), (i), ...), marks in brackets and the word OR "
    "exactly where they appear. Do not renumber or merge questions.\n"
    "2. Write mathematics as LaTeX inline: $...$ for expressions, "
    "$\\begin{pmatrix}...\\end{pmatrix}$ for matrices, $\\vec{v}$ for vectors. "
    "Include superscripts, subscripts, fractions, integrals, limits and Greek "
    "letters. Do not solve, simplify or explain anything.\n"
    "3. Preserve the original wording and spelling, including Indian English "
    "and subject-specific terms. Do not translate.\n"
    "4. Ignore handwriting, examiner stamps, page numbers, watermarks and "
    "scanner borders; ignore text you cannot read rather than guessing.\n"
    "5. If the page is blank or unreadable, return an empty response.\n"
    "Output plain text only, no markdown fences and no commentary."
)

# Rotations the pipeline may have already corrected; the model is told the page
# is upright so a residual tilt or sideways page is still transcribed correctly.
_UPRIGHT_HINT = "The page has been rotated upright before this request."


@dataclass
class VisionOcrResult:
    """Outcome of one vision OCR call."""

    text: str = ""
    provider: str = ""
    model: str = ""
    elapsed_ms: int = 0
    error: Optional[str] = None

    @property
    def ok(self) -> bool:
        return bool(self.text.strip()) and not self.error


def _configured_provider() -> Optional[str]:
    """Which vision provider to use, honouring an explicit override."""
    choice = (getattr(settings, "VISION_OCR_PROVIDER", "auto") or "auto").lower()
    has_gemini = bool(getattr(settings, "GEMINI_API_KEY", None))
    has_openai = bool(getattr(settings, "OPENAI_API_KEY", None))
    if choice in ("gemini", "openai"):
        if (choice == "gemini" and has_gemini) or (choice == "openai" and has_openai):
            return choice
        return None
    if has_gemini:
        return "gemini"
    if has_openai:
        return "openai"
    return None


def is_available() -> bool:
    """True when vision OCR is enabled and a provider key is configured."""
    if not getattr(settings, "ENABLE_VISION_OCR", True):
        return False
    return _configured_provider() is not None


def availability() -> Dict[str, Any]:
    """Safe, key-free description for /ready and diagnostics."""
    provider = _configured_provider()
    return {
        "enabled": bool(getattr(settings, "ENABLE_VISION_OCR", True)),
        "provider": provider or "none",
        "model": _model_for(provider) if provider else None,
        "local_ocr": bool(getattr(settings, "ENABLE_OCR", False)),
        # Explain the common deployment mistake: a text-only OpenAI-compatible
        # model behind OPENAI_BASE_URL cannot read images.
        "ready": bool(provider) or bool(getattr(settings, "ENABLE_OCR", False)),
    }


def _model_for(provider: Optional[str]) -> str:
    override = getattr(settings, "VISION_OCR_MODEL", None)
    if override:
        return override
    if provider == "gemini":
        return getattr(settings, "GEMINI_MODEL", None) or "gemini-3.5-flash-lite"
    return getattr(settings, "VISION_OCR_MODEL", None) or getattr(settings, "OPENAI_MODEL", None) or "gpt-4o-mini"


def _encode_image(image_bytes: bytes) -> Optional[tuple[str, str]]:
    """Downscale to a bounded JPEG and return (base64, mime).

    Phone photos are 3-12 MP; sending them untouched wastes upload time and
    tokens without improving legibility. 1600 px on the long side keeps body
    text readable for the model while staying safely under API payload limits.
    """
    try:
        from PIL import Image
    except ImportError:  # pragma: no cover - Pillow is a hard dependency
        return None

    try:
        img = Image.open(io.BytesIO(image_bytes))
        img = img.convert("RGB")
        max_side = int(getattr(settings, "VISION_OCR_MAX_IMAGE_SIDE", 1600))
        if max(img.size) > max_side:
            scale = max_side / max(img.size)
            img = img.resize((max(1, int(img.width * scale)), max(1, int(img.height * scale))))
        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=85, optimize=True)
        return base64.b64encode(buffer.getvalue()).decode("ascii"), "image/jpeg"
    except Exception as exc:  # noqa: BLE001 - caller falls back to local OCR
        logger.warning("vision_ocr_encode_failed error=%s", type(exc).__name__)
        return None


def _clean_model_output(text: str) -> str:
    """Strip markdown fences and surrounding chatter the model may add."""
    if not text:
        return ""
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:text|markdown|latex)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    # Some providers prefix a label despite instructions.
    cleaned = re.sub(r"^(?:transcription|page text)\s*:\s*", "", cleaned, flags=re.I)
    return cleaned.strip()


GEMINI_FALLBACK_MODELS = (
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-2.5-flash",
    "gemini-2.0-flash",
    "gemini-1.5-flash",
)


def _gemini_request(image_b64: str, mime: str, timeout: float, model: str | None = None) -> tuple[str, str]:
    model = model or _model_for("gemini")
    url = GEMINI_ENDPOINT.format(model=model)
    payload = {
        "contents": [{
            "parts": [
                {"text": f"{TRANSCRIBE_PROMPT}\n{_UPRIGHT_HINT}"},
                {"inline_data": {"mime_type": mime, "data": image_b64}},
            ]
        }],
        "generationConfig": {"temperature": 0, "maxOutputTokens": 8192},
    }
    response = httpx.post(
        url,
        params={"key": settings.GEMINI_API_KEY},
        json=payload,
        timeout=timeout,
    )
    response.raise_for_status()
    data = response.json()
    parts = (
        data.get("candidates", [{}])[0]
        .get("content", {})
        .get("parts", [])
    )
    text = "\n".join(p.get("text", "") for p in parts if isinstance(p, dict))
    return text, model


def _openai_base_url() -> str:
    base = (getattr(settings, "OPENAI_BASE_URL", None) or OPENAI_DEFAULT_BASE).rstrip("/")
    if base.endswith("/chat/completions"):
        return base
    return base + "/chat/completions"


def _openai_request(image_b64: str, mime: str, timeout: float) -> tuple[str, str]:
    model = _model_for("openai")
    payload = {
        "model": model,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": f"{TRANSCRIBE_PROMPT}\n{_UPRIGHT_HINT}"},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Transcribe this page."},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:{mime};base64,{image_b64}",
                            "detail": "high",
                        },
                    },
                ],
            },
        ],
    }
    response = httpx.post(
        _openai_base_url(),
        headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
        json=payload,
        timeout=timeout,
    )
    response.raise_for_status()
    data = response.json()
    text = data.get("choices", [{}])[0].get("message", {}).get("content", "") or ""
    return text, model


def _http_error_summary(exc: Exception) -> str:
    """Classify without leaking the response body or credentials."""
    if isinstance(exc, httpx.TimeoutException):
        return "timeout"
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        if status in (401, 403):
            return "auth"
        if status == 429:
            return "rate_limited"
        if 500 <= status < 600:
            return "provider_error"
        return f"http_{status}"
    return type(exc).__name__


def extract_text(image_bytes: bytes, *, page_number: int = 1) -> VisionOcrResult:
    """Transcribe one page with the configured vision model.

    Never raises: a failure returns a result with ``error`` set so callers can
    fall back to local OCR or report the paper as unread rather than crashing
    the upload.
    """
    started = time.monotonic()
    provider = _configured_provider()
    if not provider:
        return VisionOcrResult(error="not_configured")

    encoded = _encode_image(image_bytes)
    if not encoded:
        return VisionOcrResult(error="encode_failed")
    image_b64, mime = encoded

    timeout = float(getattr(settings, "VISION_OCR_TIMEOUT_SECONDS", 45))
    # One retry, only for failures that are worth retrying (timeout, 429, 5xx).
    # Auth and payload errors fail immediately.
    attempts = 2
    last_error = "unknown"
    for attempt in range(1, attempts + 1):
        try:
            if provider == "gemini":
                # A retired/renamed model answers 400/404. Try the next known
                # vision model before giving up on the page.
                candidates = [_model_for("gemini")] + [
                    m for m in GEMINI_FALLBACK_MODELS if m != _model_for("gemini")
                ]
                text, model = "", ""
                last_model_error: Exception | None = None
                for candidate in candidates[:3]:
                    try:
                        text, model = _gemini_request(image_b64, mime, timeout, candidate)
                        break
                    except httpx.HTTPStatusError as model_exc:
                        if model_exc.response.status_code in (400, 404):
                            last_model_error = model_exc
                            logger.warning(
                                "vision_ocr_model_unavailable provider=gemini model=%s status=%s",
                                candidate, model_exc.response.status_code,
                            )
                            continue
                        raise
                if last_model_error is not None and not model:
                    raise last_model_error
            else:
                text, model = _openai_request(image_b64, mime, timeout)
            cleaned = _clean_model_output(text)
            elapsed = int((time.monotonic() - started) * 1000)
            if not cleaned:
                logger.info(
                    "vision_ocr_empty provider=%s page=%s elapsed_ms=%s",
                    provider, page_number, elapsed,
                )
                return VisionOcrResult(provider=provider, model=model,
                                       elapsed_ms=elapsed, error="empty")
            logger.info(
                "vision_ocr_ok provider=%s page=%s chars=%s elapsed_ms=%s",
                provider, page_number, len(cleaned), elapsed,
            )
            return VisionOcrResult(text=cleaned, provider=provider, model=model,
                                   elapsed_ms=elapsed)
        except Exception as exc:  # noqa: BLE001 - transport boundary
            last_error = _http_error_summary(exc)
            retryable = last_error in ("timeout", "rate_limited", "provider_error")
            logger.warning(
                "vision_ocr_failed provider=%s page=%s attempt=%s error=%s",
                provider, page_number, attempt, last_error,
            )
            if not retryable or attempt == attempts:
                break
            time.sleep(1.0 * attempt)

    return VisionOcrResult(
        provider=provider,
        model=_model_for(provider),
        elapsed_ms=int((time.monotonic() - started) * 1000),
        error=last_error,
    )
