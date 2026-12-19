"""Video-to-Q&A pipeline.

Flow:
    upload -> transcript -> content check -> questions -> answers
    -> validation -> PDF -> PDF check -> download

The model never prints raw text straight into the PDF. Each answer is parsed
into fixed fields (introduction, definition, explanation, formulas, steps,
example, conclusion), validated, and then composed in that order. This is what
prevents scrambled or mixed-up answers.

If the transcript is empty or too short, the job fails with a clear message.
If some answers fail validation, the job completes as partial and says so.
"""

from __future__ import annotations

import asyncio
import base64
import html
import json
import logging
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import select

from app.core.config import settings
from app.models.video_study import (
    ACTIVE_STATUSES,
    JOB_ANSWERS,
    JOB_COMPLETED,
    JOB_EXTRACTING,
    JOB_FAILED,
    JOB_PREPARING,
    JOB_PROCESSING,
    JOB_QUESTIONS,
    JOB_QUEUED,
    JOB_VALIDATING,
    STATUS_STEPS,
    VideoStudyJob,
)
from app.services import report_storage

logger = logging.getLogger(__name__)

GEMINI_HOST = "https://generativelanguage.googleapis.com"
MAX_UPLOAD_BYTES = 100 * 1024 * 1024
INLINE_LIMIT = 12 * 1024 * 1024
MAX_QUESTIONS = 12
TRANSCRIPT_MIN_WORDS = 50
STAGE_ATTEMPTS = 2
TRANSCRIBE_TIMEOUT = 240.0
GENERATION_TIMEOUT = 90.0

ALLOWED_EXTENSIONS = {
    ".mp4": "video/mp4",
    ".m4v": "video/mp4",
    ".mov": "video/quicktime",
    ".webm": "video/webm",
    ".mkv": "video/x-matroska",
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".m4a": "audio/mp4",
    ".aac": "audio/aac",
    ".ogg": "audio/ogg",
}

ALLOWED_MARKS = (2, 4, 8, 10)
SECTION_NAMES = {
    "A": "Section A - Short answers",
    "B": "Section B - Long answers",
    "C": "Section C - Numerical problems",
    "D": "Section D - Conceptual questions",
}


class VideoJobError(RuntimeError):
    """A failure that should be shown to the student."""


class TransientVideoError(VideoJobError):
    """Retryable provider failure."""


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class QuestionItem(BaseModel):
    question_id: str
    topic: str = ""
    section: str = "D"
    marks: int = 4
    question: str = Field(..., min_length=8, max_length=600)


class AnswerBlock(BaseModel):
    introduction: str = ""
    definition: str = ""
    explanation: List[str] = Field(default_factory=list)
    formulas: List[str] = Field(default_factory=list)
    steps: List[str] = Field(default_factory=list)
    example: str = ""
    conclusion: str = ""


class GeneratedQuestions(BaseModel):
    questions: List[QuestionItem] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Gemini helpers
# ---------------------------------------------------------------------------

def _api_key() -> str:
    from app.utils.ai import ai_service

    key = settings.GEMINI_API_KEY
    if not key or getattr(ai_service, "gemini_client", None) is None:
        raise VideoJobError(
            "The AI provider is not configured. Add GEMINI_API_KEY and restart the server."
        )
    return key


def _model() -> str:
    from app.utils.ai import ai_service

    return getattr(ai_service, "gemini_model", None) or settings.GEMINI_MODEL or "gemini-3.5-flash-lite"


def _clean_text(value: str) -> str:
    text = (value or "").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"<\|[^>]*\|>", "", text)
    text = re.sub(r"```[a-zA-Z0-9_-]*\n?", "", text)
    text = text.replace("```", "")
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


async def _gemini_request(payload: Dict[str, Any], timeout: float) -> Dict[str, Any]:
    key = _api_key()
    url = f"{GEMINI_HOST}/v1beta/models/{_model()}:generateContent"
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(
                url,
                params={"key": key},
                json=payload,
                headers={"Content-Type": "application/json"},
            )
    except httpx.TimeoutException as exc:
        raise TransientVideoError("The AI provider timed out. Retry the job.") from exc
    except httpx.HTTPError as exc:
        raise TransientVideoError("The AI provider could not be reached. Retry the job.") from exc

    if response.status_code in (429, 500, 502, 503, 504):
        raise TransientVideoError("The AI provider is busy. Retry the job.")
    if response.status_code >= 400:
        logger.warning("Gemini video request failed: HTTP %s", response.status_code)
        raise VideoJobError("The AI provider rejected the request. Check the API key and quota.")
    try:
        return response.json()
    except ValueError as exc:
        raise TransientVideoError("The AI provider returned an unreadable response.") from exc


def _response_text(data: Dict[str, Any]) -> str:
    try:
        parts = data["candidates"][0]["content"]["parts"]
    except (KeyError, IndexError, TypeError):
        return ""
    return "".join(part.get("text", "") for part in parts if part.get("text"))


async def _upload_file(path: Path, mime_type: str) -> Dict[str, str]:
    """Upload a large file with the resumable Files API and wait until active."""
    key = _api_key()
    size = path.stat().st_size
    try:
        async with httpx.AsyncClient(timeout=180.0) as client:
            start = await client.post(
                f"{GEMINI_HOST}/upload/v1beta/files",
                params={"key": key},
                headers={
                    "X-Goog-Upload-Protocol": "resumable",
                    "X-Goog-Upload-Command": "start",
                    "X-Goog-Upload-Header-Content-Length": str(size),
                    "X-Goog-Upload-Header-Content-Type": mime_type,
                    "Content-Type": "application/json",
                },
                json={"file": {"display_name": path.name[:80]}},
            )
            upload_url = start.headers.get("X-Goog-Upload-URL") or start.headers.get("x-goog-upload-url")
            if start.status_code >= 400 or not upload_url:
                raise TransientVideoError("The video could not be uploaded to the AI provider.")
            with path.open("rb") as handle:
                upload = await client.post(
                    upload_url,
                    headers={
                        "Content-Length": str(size),
                        "X-Goog-Upload-Offset": "0",
                        "X-Goog-Upload-Command": "upload, finalize",
                    },
                    content=handle.read(),
                )
            if upload.status_code >= 400:
                raise TransientVideoError("The video upload to the AI provider failed.")
            file_info = upload.json().get("file") or {}
            name = file_info.get("name") or ""
            uri = file_info.get("uri") or ""
            if not name or not uri:
                raise TransientVideoError("The AI provider did not return a file reference.")

            for _ in range(40):
                state = (file_info.get("state") or "").upper()
                if state == "ACTIVE":
                    break
                if state == "FAILED":
                    raise VideoJobError("The AI provider could not process this video.")
                await asyncio.sleep(3)
                poll = await client.get(f"{GEMINI_HOST}/v1beta/{name}", params={"key": key})
                file_info = poll.json() if poll.status_code < 400 else file_info
            else:
                raise TransientVideoError("The AI provider took too long to process the video.")
            return {"name": name, "uri": uri}
    except httpx.HTTPError as exc:
        raise TransientVideoError("The video upload failed. Retry the job.") from exc


async def _delete_file(name: str) -> None:
    if not name:
        return
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            await client.delete(f"{GEMINI_HOST}/v1beta/{name}", params={"key": _api_key()})
    except Exception:
        logger.debug("Could not delete Gemini file %s", name)


# ---------------------------------------------------------------------------
# Transcription and content checks
# ---------------------------------------------------------------------------

TRANSCRIBE_PROMPT = (
    "Transcribe all spoken content of this recording into plain text. "
    "Keep the original language. Preserve technical terms, numbers and formulas. "
    "Do not summarise, translate, add notes or describe the video. "
    "If there is no speech at all, return exactly: NO_SPEECH"
)


async def transcribe_video(path: Path, mime_type: str) -> str:
    key = _api_key()
    size = path.stat().st_size
    file_ref: Optional[Dict[str, str]] = None
    try:
        if size <= INLINE_LIMIT:
            media_part = {
                "inlineData": {
                    "mimeType": mime_type,
                    "data": base64.b64encode(path.read_bytes()).decode("ascii"),
                }
            }
        else:
            file_ref = await _upload_file(path, mime_type)
            media_part = {"fileData": {"mimeType": mime_type, "fileUri": file_ref["uri"]}}

        data = await _gemini_request(
            {
                "systemInstruction": {
                    "parts": [
                        {
                            "text": "You are a precise academic transcription engine. "
                            "Return only the transcript text."
                        }
                    ]
                },
                "contents": [{"role": "user", "parts": [media_part, {"text": TRANSCRIBE_PROMPT}]}],
                "generationConfig": {"temperature": 0.0, "maxOutputTokens": 8192},
            },
            timeout=TRANSCRIBE_TIMEOUT,
        )
        transcript = _clean_text(_response_text(data))
    finally:
        if file_ref:
            await _delete_file(file_ref["name"])
        _ = key

    upper = transcript.upper()
    if not transcript or "NO_SPEECH" in upper:
        raise VideoJobError(
            "The video has no readable speech, so questions cannot be generated from it. "
            "Upload a video with clear narration."
        )
    validate_transcript(transcript)
    return transcript


def validate_transcript(transcript: str) -> None:
    """Reject empty, speech-free or too-short transcripts."""
    text = (transcript or "").strip()
    if not text or "NO_SPEECH" in text.upper():
        raise VideoJobError(
            "The video has no readable speech, so questions cannot be generated from it. "
            "Upload a video with clear narration."
        )
    words = re.findall(r"[A-Za-z\u0900-\u097F\u4e00-\u9fff]+", text)
    if len(words) < TRANSCRIPT_MIN_WORDS:
        raise VideoJobError(
            f"The transcript is too short ({len(words)} words). "
            "At least 50 spoken words are needed to build useful study notes."
        )


# ---------------------------------------------------------------------------
# JSON parsing and validation
# ---------------------------------------------------------------------------

DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")


def language_ok(text: str, language: str) -> bool:
    """Check that the model used the selected output language."""
    value = (text or "").strip()
    target = (language or "").lower()
    if not value or "mixed" in target:
        return True
    if "english" in target:
        return not DEVANAGARI_RE.search(value)
    if "hindi" in target:
        return bool(DEVANAGARI_RE.search(value))
    return True


def parse_json_payload(text: str) -> Dict[str, Any]:
    """Parse model JSON, tolerating fences and leading commentary."""
    raw = (text or "").strip()
    raw = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
    try:
        value = json.loads(raw)
    except ValueError:
        start, end = raw.find("{"), raw.rfind("}")
        if start < 0 or end <= start:
            raise VideoJobError("The AI returned content that is not valid JSON.")
        try:
            value = json.loads(raw[start:end + 1])
        except ValueError as exc:
            raise VideoJobError("The AI returned malformed JSON.") from exc
    if isinstance(value, list):
        # Some models return the question list without the wrapper object.
        return {"questions": value}
    if not isinstance(value, dict):
        raise VideoJobError("The AI returned an unexpected structure.")
    return value


def _normalize_question(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


QUESTION_STOP = {
    "the", "and", "for", "with", "what", "how", "why", "when", "which", "who",
    "is", "are", "was", "were", "of", "to", "in", "a", "an", "on", "at", "by",
    "explain", "define", "describe", "discuss", "list", "give", "state", "detail",
    "does", "do", "did", "can", "could", "should", "would", "this", "that",
}


def _question_tokens(text: str) -> set:
    words = re.findall(r"[a-z]{3,}|\d+", (text or "").lower())
    return {word[:-1] if word.endswith("s") and len(word) > 4 else word for word in words if word not in QUESTION_STOP}


def _similar_questions(left: str, right: str) -> bool:
    """Near-duplicate check: the same idea asked with different words."""
    a, b = _question_tokens(left), _question_tokens(right)
    if not a or not b:
        return False
    return len(a & b) / len(a | b) >= 0.75


def normalize_questions(items: List[Dict[str, Any]], requested: int) -> List[QuestionItem]:
    seen = set()
    seen_text: List[str] = []
    cleaned: List[QuestionItem] = []
    for index, item in enumerate(items):
        try:
            question = QuestionItem.parse_obj({**item, "question_id": item.get("question_id") or f"Q{index + 1}"})
        except ValidationError:
            continue
        text = re.sub(r"\s+", " ", question.question).strip()
        if not text.endswith("?"):
            text = text.rstrip(".") + "?"
        key = _normalize_question(text)
        if not key or key in seen:
            continue
        if any(_similar_questions(text, existing) for existing in seen_text):
            continue
        seen.add(key)
        seen_text.append(text)
        section = (question.section or "D").strip().upper()[:1]
        if section not in SECTION_NAMES:
            section = "D"
        marks = int(question.marks or 4)
        if marks not in ALLOWED_MARKS:
            marks = min(ALLOWED_MARKS, key=lambda m: abs(m - marks))
        cleaned.append(
            QuestionItem(
                question_id="Q0",
                topic=(question.topic or "General").strip()[:80],
                section=section,
                marks=marks,
                question=text[:600],
            )
        )
        if len(cleaned) >= min(requested, MAX_QUESTIONS):
            break
    # Group by section so the PDF never repeats a section heading.
    cleaned.sort(key=lambda q: ("ABCD".index(q.section), q.marks))
    for index, question in enumerate(cleaned, start=1):
        question.question_id = f"Q{index}"
    return cleaned


def _dedupe_paragraphs(values: List[str]) -> List[str]:
    seen = set()
    output: List[str] = []
    for value in values:
        text = _clean_text(str(value))
        if not text:
            continue
        key = _normalize_question(text)
        if not key or key in seen:
            continue
        seen.add(key)
        output.append(text)
    return output


CONTROL_TOKEN_RE = re.compile(r"<\|(?:im_start|im_end|endoftext|system|user|assistant)\|>|\[/?INST\]|<<SYS>>|<</SYS>>", re.I)
CODE_FENCE_RE = re.compile(r"```[A-Za-z0-9_+.-]*\s*\n?(.*?)```", re.S)


def validate_answer(question: str, block: AnswerBlock, marks: int) -> List[str]:
    warnings: List[str] = []
    body_parts = [block.introduction, block.definition, *block.explanation]
    body = " ".join(part for part in body_parts if part).strip()
    if not body and not block.steps:
        return ["answer is empty"]
    if CONTROL_TOKEN_RE.search(json.dumps(block.dict())):
        warnings.append("answer contained model control tokens")
    if re.search(r"\\(?:frac|sqrt|sum|int|begin|end)\b", body) and not block.formulas:
        warnings.append("formula text was found outside the formula field")
    without_code = CODE_FENCE_RE.sub("", body)
    if re.search(r"```|^#{1,6}\s", without_code, re.M):
        warnings.append("answer contained markdown that the PDF cannot render")

    stop = {"the", "and", "for", "with", "what", "is", "are", "of", "to", "in", "a", "an", "on", "how", "why", "explain", "define", "list", "give"}
    q_words = {w for w in re.findall(r"[a-z]{3,}", (question or "").lower()) if w not in stop}
    a_words = set(re.findall(r"[a-z]{3,}", body.lower()))
    overlap = (len(q_words & a_words) / len(q_words)) if q_words else 1.0
    if overlap < 0.1:
        warnings.append("answer may not match the question")

    words = len(re.findall(r"\w+", body))
    if marks >= 4 and words < 90:
        warnings.append("answer is short for the requested marks")
    if marks >= 8 and words < 180:
        warnings.append("long answer is short for the requested marks")
    if words > 1400:
        warnings.append("answer is very long")
    return warnings


# ---------------------------------------------------------------------------
# Generation
# ---------------------------------------------------------------------------

QUESTION_SYSTEM = (
    "You are an expert university examiner. Build exam-style questions from the "
    "supplied lecture transcript only. Do not add facts that the transcript does "
    "not contain. Return only JSON that matches this shape: "
    '{"questions":[{"question":"...","topic":"...","section":"A|B|C|D","marks":2}]} '
    "Section A = short answers (2 marks), Section B = long answers (8 marks), "
    "Section C = numerical problems (4 or 8 marks), Section D = conceptual "
    "questions (4 marks). Use clear grammar and no duplicates. "
    "Write every question in the requested output language, even when the "
    "transcript uses another language. Translate the content. "
)

ANSWER_SYSTEM = (
    "You are an expert university educator and academic content writer. "
    "Answer the exact question using the supplied transcript. Follow the marks. "
    "Use clear grammar, complete sentences and short paragraphs. "
    "Write formulas in LaTeX inside the formulas list. Show steps for numerical work. "
    "Never invent numbers that are not in the source. If the transcript does not "
    "cover part of the question, say so in the answer instead of making it up. "
    "Start with a direct answer. Never begin with 'In statistics', 'Today we will study', "
    "'When studying', or another generic lead-in. Do not repeat the same formula in "
    "every field. Match the length to the marks and stop when the answer is complete. "
    "Write every field in the requested output language. Translate the source "
    "content when the transcript uses another language. "
    "For programming questions, put the complete code ONLY inside a fenced block "
    "such as ```python ... ``` within the explanation array. Use real newlines "
    "and exactly four spaces for each indentation level. Do not put code in the "
    "example or steps fields. Never flatten code into one line. Example value: "
    '"explanation": ["```python\\ndef add(a, b):\\n    return a + b\\n```"] '
    "Return only JSON with these keys: introduction, definition, explanation "
    "(array of paragraphs), formulas (array), steps (array), example, conclusion. "
)


def _excerpt(transcript: str, question: str, limit: int = 6000) -> str:
    """A keyword-centred window of the transcript for one answer."""
    text = transcript or ""
    if len(text) <= limit:
        return text
    terms = {w for w in re.findall(r"[a-z]{4,}", question.lower())}
    sentences = re.split(r"(?<=[.!?])\s+", text)
    best_start, best_score = 0, -1
    window = max(6, limit // 220)
    for start in range(0, len(sentences), max(1, window // 2)):
        chunk = " ".join(sentences[start:start + window]).lower()
        score = sum(1 for term in terms if term in chunk)
        if score > best_score:
            best_start, best_score = start, score
    chosen = " ".join(sentences[best_start:best_start + window])
    if len(chosen) > limit:
        chosen = chosen[:limit]
    return chosen or text[:limit]


async def _request_questions(
    transcript: str,
    count: int,
    subject: Optional[str],
    topic: Optional[str],
    language: str,
    avoid: List[str],
) -> List[Dict[str, Any]]:
    avoid_text = ""
    if avoid:
        avoid_text = "\nDo not repeat or rephrase these existing questions:\n" + "\n".join(
            f"- {item}" for item in avoid[:12]
        )
    prompt = (
        f"Subject: {subject or 'not given'}\n"
        f"Topic: {topic or 'infer from the transcript'}\n"
        f"Output language: {language or 'English'}\n"
        "The transcript may use another language. Translate the questions into the "
        "output language and do not copy the transcript language.\n"
        f"Create exactly {count} questions. Prefer a mix of sections, but do not "
        "invent filler questions. Use the transcript:\n\n"
        f"{transcript[:30000]}{avoid_text}"
    )
    data = await _gemini_request(
        {
            "systemInstruction": {"parts": [{"text": QUESTION_SYSTEM}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.4,
                "maxOutputTokens": 3000,
                "responseMimeType": "application/json",
            },
        },
        timeout=GENERATION_TIMEOUT,
    )
    parsed = parse_json_payload(_response_text(data))
    raw_questions = parsed.get("questions") or []
    if not isinstance(raw_questions, list):
        raise VideoJobError("The AI returned questions in the wrong format.")
    return [item for item in raw_questions if isinstance(item, dict)]


async def generate_questions(
    transcript: str,
    count: int,
    subject: Optional[str],
    topic: Optional[str],
    language: str,
) -> List[QuestionItem]:
    """Ask in small batches so a long list cannot be cut off by the token limit."""
    total = min(count, MAX_QUESTIONS)
    collected: List[Dict[str, Any]] = []
    batch_size = 6
    unique: List[QuestionItem] = []
    for _attempt in range(4):
        unique = normalize_questions(collected, total)
        if len(unique) >= total:
            break
        want = min(batch_size, total - len(unique))
        known = [item.question for item in unique]
        try:
            batch = await _request_questions(transcript, want, subject, topic, language, known)
        except VideoJobError:
            if collected:
                logger.warning("Question batch failed; keeping %s valid questions", len(collected))
                break
            raise
        before = len(unique)
        target = (language or "").lower()
        if "english" in target and batch:
            # English output must not contain Hindi script at all.
            keep = all(language_ok(str(item.get("question") or ""), language) for item in batch)
        elif "hindi" in target and batch:
            # Hindi output may keep English technical terms, but needs Hindi text.
            keep = any(language_ok(str(item.get("question") or ""), language) for item in batch)
        else:
            keep = True
        if not keep:
            logger.warning("Question batch ignored: not written in %s", language)
            continue
        collected.extend(batch)
        # No new unique question: stop instead of asking again forever.
        if len(normalize_questions(collected, total)) <= before:
            break
        # Model supplied fewer usable questions than asked: stop instead of looping.
        if len(batch) < want:
            break
    questions = normalize_questions(collected, total)
    if not questions:
        raise VideoJobError(
            f"The AI did not return questions in {language or 'the selected language'}. Retry the video."
        )
    return questions


async def summarize_source(transcript: str, subject: Optional[str]) -> str:
    prompt = (
        "Summarise the educational content of this transcript in about 300 words. "
        "List the key definitions, formulas and examples. Do not add outside facts. "
        f"Subject: {subject or 'not given'}.\n\n{transcript[:30000]}"
    )
    try:
        data = await _gemini_request(
            {
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.2, "maxOutputTokens": 900},
            },
            timeout=GENERATION_TIMEOUT,
        )
        return _clean_text(_response_text(data))[:4000]
    except VideoJobError:
        return ""


async def generate_answer(
    question: QuestionItem,
    transcript: str,
    summary: str,
    subject: Optional[str],
    language: str,
) -> Tuple[AnswerBlock, List[str]]:
    source = _excerpt(transcript, question.question)
    prompt = (
        f"Subject: {subject or 'not given'}\n"
        f"Output language: {language or 'English'}\n"
        f"Marks: {question.marks}\n"
        f"Question: {question.question}\n"
        f"Source summary:\n{summary or 'not available'}\n\n"
        f"Relevant transcript:\n{source}\n\n"
        "For 2 marks: a direct definition or explanation with keywords. "
        "For 4 marks: introduction, definition, key points, a formula if relevant, "
        "an example, and a short conclusion (about 200 to 300 words). "
        "For 8 or 10 marks: introduction, definition, detailed explanation, "
        "properties, steps or derivation, formulas, a worked example and a "
        "conclusion (about 400 to 700 words). Do not pad with repetition. "
        f"Write every field in {language or 'English'}, even if the transcript is in "
        "another language. Translate the content. "
        "For code, put only a ```python fenced block in the first explanation item. "
        "Use real newlines and four spaces for each level. Do not put code in "
        "example, formulas or steps. "
        "For a numerical question, put Given, Required, Formula and Calculation "
        "in the steps list."
    )
    errors: List[str] = []
    for attempt in range(2):
        try:
            data = await _gemini_request(
                {
                    "systemInstruction": {"parts": [{"text": ANSWER_SYSTEM}]},
                    "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                    "generationConfig": {
                        "temperature": 0.3,
                        "maxOutputTokens": 2600,
                        "responseMimeType": "application/json",
                    },
                },
                timeout=GENERATION_TIMEOUT,
            )
            parsed = parse_json_payload(_response_text(data))
            block = AnswerBlock.parse_obj(
                {
                    "introduction": parsed.get("introduction", ""),
                    "definition": parsed.get("definition", ""),
                    "explanation": parsed.get("explanation") or [],
                    "formulas": parsed.get("formulas") or [],
                    "steps": parsed.get("steps") or [],
                    "example": parsed.get("example", ""),
                    "conclusion": parsed.get("conclusion", ""),
                }
            )
            block = AnswerBlock(
                introduction=_clean_text(block.introduction),
                definition=_clean_text(block.definition),
                explanation=_dedupe_paragraphs(block.explanation),
                formulas=_dedupe_paragraphs(block.formulas),
                steps=_dedupe_paragraphs(block.steps),
                example=_clean_text(block.example),
                conclusion=_clean_text(block.conclusion),
            )
            block = trim_answer(block, question.marks, question.section, question.question)
            if not language_ok(compose_answer_text(block), language):
                errors = [f"the answer must be written in {language}"]
                prompt += (
                    f"\n\nThe answer was not in {language}. Rewrite every field in "
                    f"{language}. Translate the source content."
                )
                continue
            warnings = validate_answer(question.question, block, question.marks)
            hard = [w for w in warnings if w in ("answer is empty", "answer contained model control tokens")]
            if not hard:
                return block, warnings
            errors = hard
        except (VideoJobError, ValidationError) as exc:
            errors = [str(exc)]

        prompt += "\n\nYour previous answer failed these checks: " + "; ".join(errors) + ". Fix them and return only JSON."

    raise VideoJobError("The AI could not produce a valid answer for this question.")


def _math_plain(value: str) -> str:
    """Readable plain text for previews (no LaTeX, no HTML tags)."""
    text = str(value or "")
    text = re.sub(r"\\bar\{([^{}]+)\}", lambda m: m.group(1) + "\u0304", text)
    text = re.sub(r"\\hat\{([^{}]+)\}", lambda m: m.group(1) + "\u0302", text)
    text = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"(\1)/(\2)", text)
    text = re.sub(r"\\sqrt\{([^{}]+)\}", r"sqrt(\1)", text)
    for command, symbol in {
        "\\sum": "Σ", "\\int": "∫", "\\times": "×", "\\cdot": "·",
        "\\div": "÷", "\\pm": "±", "\\leq": "≤", "\\geq": "≥",
        "\\neq": "≠", "\\approx": "≈", "\\infty": "∞", "\\partial": "∂",
        "\\alpha": "α", "\\beta": "β", "\\gamma": "γ", "\\delta": "δ",
        "\\theta": "θ", "\\lambda": "λ", "\\mu": "μ", "\\pi": "π",
        "\\rho": "ρ", "\\sigma": "σ", "\\phi": "φ", "\\omega": "ω",
    }.items():
        text = text.replace(command, symbol)
    text = re.sub(r"_\{([^{}]+)\}", r"_\1", text)
    text = re.sub(r"\^\{([^{}]+)\}", r"^\1", text)
    text = text.replace("\\(", "").replace("\\)", "").replace("\\[", "").replace("\\]", "")
    text = text.replace("$$", "").replace("$", "")
    text = re.sub(r"\\([A-Za-z]+)", r"\1", text)
    return text.strip()


GENERIC_OPENER = re.compile(
    r"^(in (?:statistics|mathematics|computer science|this (?:topic|lecture|video))|today we will|when studying|in the world of|understanding)\b",
    re.I,
)


FORMULA_REQUEST = re.compile(r"\b(formula|formulae|equation|expression)\b", re.I)


def trim_answer(block: AnswerBlock, marks: int, section: str, question: str = "") -> AnswerBlock:
    """Remove filler and keep the length close to the mark value."""
    intro = block.introduction
    if intro and GENERIC_OPENER.match(intro.strip()):
        intro = ""
    explanation = list(block.explanation)
    formulas = list(block.formulas)
    steps = list(block.steps)
    asks_formula = bool(FORMULA_REQUEST.search(question or ""))
    numerical = section == "C"
    if marks <= 2:
        explanation = explanation[:2]
        if numerical:
            # A numerical answer must keep Given, Required, Calculation, etc.
            formulas = formulas[:2]
            steps = steps[:8]
        else:
            # Keep the formula only when the question asks for it.
            formulas = formulas[:2] if asks_formula else []
            steps = []
    elif marks <= 4:
        explanation = explanation[:4]
        formulas = formulas[:3]
        steps = steps[:8] if numerical else steps[:5]
    else:
        explanation = explanation[:8]
        formulas = formulas[:4]
        steps = steps[:8]
    return AnswerBlock(
        introduction=intro,
        definition=block.definition,
        explanation=explanation,
        formulas=formulas,
        steps=steps,
        example=block.example,
        conclusion=block.conclusion,
    )


def compose_answer_text(block: AnswerBlock) -> str:
    """Fixed order composition. Never prints model prose in random order."""
    lines: List[str] = []
    if block.introduction:
        lines.append(block.introduction)
    if block.definition:
        lines.extend(["", "Definition:", block.definition])
    if block.explanation:
        lines.append("")
        lines.extend(block.explanation)
    if block.formulas:
        lines.extend(["", "Formula:" if len(block.formulas) == 1 else "Formulas:"])
        lines.extend(_math_plain(formula) for formula in block.formulas)
    if block.steps:
        lines.extend(["", "Steps:"])
        lines.extend(f"{index}. {step}" for index, step in enumerate(block.steps, start=1))
    if block.example:
        lines.extend(["", "Example:", block.example])
    if block.conclusion:
        lines.extend(["", "Conclusion:", block.conclusion])
    return "\n".join(line for line in lines if line is not None).strip()


def _iso(value: Optional[datetime]) -> Optional[str]:
    return value.isoformat() if value else None


def job_public(job: VideoStudyJob) -> Dict[str, Any]:
    steps = []
    order = [status for status, _label, _progress in STATUS_STEPS]
    current = order.index(job.status) if job.status in order else -1
    for index, (status, label, _progress) in enumerate(STATUS_STEPS):
        if job.status == JOB_FAILED:
            state = "done" if index < max(0, current) else "failed" if status == JOB_VALIDATING else "pending"
        elif job.status == JOB_COMPLETED:
            state = "done"
        else:
            state = "done" if index < current else "current" if index == current else "pending"
        steps.append({"status": status, "label": label, "state": state})
    return {
        "job_id": job.job_id,
        "status": job.status,
        "progress": job.progress,
        "message": job.message or "",
        "error": job.error or "",
        "title": job.title,
        "subject": job.subject or "",
        "topic": job.topic or "",
        "language": job.language,
        "requested_questions": job.requested_questions,
        "question_count": len(job.questions or []),
        "partial": bool(job.partial),
        "warnings": list(job.warnings or []),
        "steps": steps,
        "created_at": _iso(job.created_at),
        "completed_at": _iso(job.completed_at),
        "has_pdf": bool(job.pdf_key and job.status == JOB_COMPLETED),
    }


def job_questions_public(job: VideoStudyJob) -> List[Dict[str, Any]]:
    items = []
    for item in job.questions or []:
        items.append(
            {
                "question_id": item.get("question_id"),
                "topic": item.get("topic", ""),
                "section": item.get("section", ""),
                "marks": item.get("marks"),
                "question": item.get("question", ""),
                "answer": item.get("answer_text", ""),
                "valid": (item.get("validation") or {}).get("ok", True),
                "warnings": (item.get("validation") or {}).get("warnings", []),
            }
        )
    return items


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------

A4 = (595, 842)
MARGIN = 57  # about 20 mm
BODY_CSS = (
    "* { font-family: sans-serif; font-size: 10.5pt; line-height: 1.38; "
    "color: #1a1a1a; }"
    "p { margin: 0 0 6pt 0; }"
    ".label { font-weight: bold; color: #333333; margin: 8pt 0 3pt 0; }"
    ".formula { font-size: 11pt; font-style: italic; margin: 4pt 0 7pt 0; }"
    "pre.code { font-family: monospace; font-size: 9pt; white-space: pre-wrap; "
    "background: #f4f4f4; padding: 4pt; margin: 4pt 0 7pt 0; }"
    "sub, sup { font-size: 70%; line-height: 0; }"
    "sub { vertical-align: -0.25em; }"
    "sup { vertical-align: 0.45em; }"
    ".q { font-size: 12pt; font-weight: bold; margin: 0 0 2pt 0; }"
    ".meta { color: #555555; font-size: 9.5pt; margin: 0 0 6pt 0; }"
    "ol, ul { margin: 2pt 0 6pt 0; padding-left: 16pt; }"
    "li { margin-bottom: 3pt; }"
)


CODE_LINE_RE = re.compile(r"(?m)^\s*(?:def|class|for|while|if|elif|else|return|import|from|print|#)\b")


def _looks_like_code(value: str) -> bool:
    text = value or ""
    return "\n" in text and bool(CODE_LINE_RE.search(text))


def _reindent_code(value: str) -> str:
    """Repair missing Python indentation (one space per level) before drawing."""
    import ast

    code = (value or "").replace("\t", "    ").strip("\n")
    lines = code.splitlines()
    if len(lines) < 2:
        return code
    output: List[str] = []
    depth = 0
    previous_return = False
    for line in lines:
        stripped = line.strip()
        if not stripped:
            output.append("")
            # A blank line usually closes a top-level block.
            depth = 0
            previous_return = False
            continue
        if stripped.startswith(("elif ", "else:", "except", "finally")):
            depth = max(0, depth - 1)
        if stripped.startswith(("return", "break", "continue", "raise")) and depth >= 2 and previous_return:
            depth -= 1
        output.append("    " * depth + stripped)
        previous_return = stripped.startswith("return")
        if stripped.endswith(":"):
            depth += 1
            previous_return = False
    candidate = "\n".join(output)
    try:
        ast.parse(candidate)
    except SyntaxError:
        return code
    return candidate


def _split_code_fences(value: str) -> List[Tuple[str, str]]:
    """Split prose from fenced code so the PDF can keep code indentation."""
    text = str(value or "")
    parts: List[Tuple[str, str]] = []
    position = 0
    for match in CODE_FENCE_RE.finditer(text):
        before = text[position:match.start()].strip()
        if before:
            parts.append(("text", before))
        code = match.group(1).strip("\n")
        if code:
            parts.append(("code", code))
        position = match.end()
    tail = text[position:].strip()
    if tail:
        parts.append(("text", tail))
    return parts or [("text", text)]


def _math_html(value: str) -> str:
    text = html.escape(str(value or ""), quote=False)
    replacements = {
        r"\\bar\{([^{}]+)\}": r"\1&#772;",
        r"\\hat\{([^{}]+)\}": r"\1&#770;",
        r"\\frac\{([^{}]+)\}\{([^{}]+)\}": r"(\1)/(\2)",
        r"\\sqrt\{([^{}]+)\}": r"sqrt(\1)",
        r"\\sum": "Σ",
        r"\\int": "∫",
        r"\\times": "×",
        r"\\cdot": "·",
        r"\\div": "÷",
        r"\\pm": "±",
        r"\\leq": "≤",
        r"\\geq": "≥",
        r"\\neq": "≠",
        r"\\approx": "≈",
        r"\\infty": "∞",
        r"\\partial": "∂",
        r"\\alpha": "α",
        r"\\beta": "β",
        r"\\gamma": "γ",
        r"\\delta": "δ",
        r"\\theta": "θ",
        r"\\lambda": "λ",
        r"\\mu": "μ",
        r"\\pi": "π",
        r"\\rho": "ρ",
        r"\\sigma": "σ",
        r"\\phi": "φ",
        r"\\omega": "ω",
        r"\\bar": "",
    }
    for pattern, replacement in replacements.items():
        text = re.sub(pattern, replacement, text)
    text = re.sub(r"_\{([^{}]+)\}", r"<sub>\1</sub>", text)
    text = re.sub(r"\^\{([^{}]+)\}", r"<sup>\1</sup>", text)
    text = re.sub(r"_([A-Za-z0-9])", r"<sub>\1</sub>", text)
    text = re.sub(r"\^([A-Za-z0-9])", r"<sup>\1</sup>", text)
    text = text.replace("\\(", "").replace("\\)", "").replace("\\[", "").replace("\\]", "")
    text = text.replace("$$", "").replace("$", "")
    text = re.sub(r"\\([A-Za-z]+)", r"\1", text)
    return text.strip()


def _measure_html(markup: str, width: float, height: float) -> float:
    """Return spare height for markup in a box (negative means it does not fit)."""
    import fitz

    doc = fitz.open()
    try:
        page = doc.new_page(width=A4[0], height=A4[1])
        spare, _scale = page.insert_htmlbox(fitz.Rect(MARGIN, MARGIN, MARGIN + width, MARGIN + height), markup, css=BODY_CSS)
        return float(spare)
    finally:
        doc.close()


def _split_html(markup: str) -> List[str]:
    parts = re.findall(r"<p[^>]*>.*?</p>|<li[^>]*>.*?</li>", markup, flags=re.S)
    if len(parts) > 1:
        return parts
    text = re.sub(r"<[^>]+>", " ", markup)
    sentences = re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", text).strip())
    chunks: List[str] = []
    current = ""
    for sentence in sentences:
        candidate = f"{current} {sentence}".strip()
        if len(candidate) > 450 and current:
            chunks.append(f"<p>{html.escape(current)}</p>")
            current = sentence
        else:
            current = candidate
    if current:
        chunks.append(f"<p>{html.escape(current)}</p>")
    return chunks or [markup]


def build_video_pdf(job: VideoStudyJob, questions: List[Dict[str, Any]], generated_at: Optional[datetime] = None) -> bytes:
    import fitz

    doc = fitz.open()
    width = A4[0] - 2 * MARGIN
    state = {"page": doc.new_page(width=A4[0], height=A4[1]), "y": MARGIN}

    def new_page():
        state["page"] = doc.new_page(width=A4[0], height=A4[1])
        state["y"] = MARGIN

    def draw(markup: str, spacer: float = 7.0) -> None:
        page, y = state["page"], state["y"]
        remaining = A4[1] - MARGIN - y
        if remaining < 40:
            new_page()
            page, y = state["page"], state["y"]
            remaining = A4[1] - MARGIN - y
        spare = _measure_html(markup, width, remaining)
        if spare >= 0:
            page.insert_htmlbox(fitz.Rect(MARGIN, y, MARGIN + width, A4[1] - MARGIN), markup, css=BODY_CSS)
            state["y"] = y + (remaining - spare) + spacer
            return
        pieces = _split_html(markup)
        if len(pieces) > 1:
            for piece in pieces:
                if piece.lstrip().startswith("<li"):
                    piece = f"<ol>{piece}</ol>"
                draw(piece, spacer=2.0)
            return
        new_page()
        remaining = A4[1] - MARGIN - state["y"]
        page = state["page"]
        spare = _measure_html(markup, width, remaining)
        page.insert_htmlbox(fitz.Rect(MARGIN, state["y"], MARGIN + width, A4[1] - MARGIN), markup, css=BODY_CSS)
        state["y"] += max(0.0, remaining - spare) + spacer

    # Cover page
    cover = state["page"]
    cy = 170
    cover.insert_text((MARGIN, cy), "SmartPYQ", fontname="hebo", fontsize=13, color=(0.35, 0.35, 0.35))
    cy += 26
    cover.insert_text((MARGIN, cy), "VIDEO STUDY NOTES", fontname="hebo", fontsize=24, color=(0.08, 0.08, 0.08))
    cy += 34
    for line in _wrap_plain(job.title or "Video notes", 17, width):
        cover.insert_text((MARGIN, cy), line, fontname="hebo", fontsize=17, color=(0.15, 0.15, 0.15))
        cy += 22
    cy += 18
    stamp = generated_at or datetime.now(timezone.utc)
    facts = [
        ("Subject", job.subject or "Not given"),
        ("Topic", job.topic or "From the video"),
        ("Language", job.language or "English"),
        ("Generated date", stamp.strftime("%d %B %Y")),
        ("Total questions", str(len(questions))),
    ]
    for label, value in facts:
        cover.insert_text((MARGIN, cy), f"{label}: {value}", fontname="helv", fontsize=11, color=(0.25, 0.25, 0.25))
        cy += 20
    cover.insert_text(
        (MARGIN, A4[1] - 110),
        "AI-generated study notes from the uploaded video transcript. This is not an official answer key.",
        fontname="helv", fontsize=9, color=(0.4, 0.4, 0.4),
    )
    cover.insert_text(
        (MARGIN, A4[1] - 92),
        "Check important facts against your course material.",
        fontname="helv", fontsize=9, color=(0.4, 0.4, 0.4),
    )

    new_page()
    state["y"] += 6
    last_section = None
    for index, item in enumerate(questions, start=1):
        # Keep the question heading and its answer together on one page.
        if A4[1] - MARGIN - state["y"] < 130:
            new_page()
        section = (item.get("section") or "D").upper()
        if section != last_section:
            draw(f"<p style='font-size:13pt;font-weight:bold;color:#202020;margin-top:10pt'>{html.escape(SECTION_NAMES.get(section, 'Questions'))}</p>", spacer=4)
            last_section = section
        block = item.get("answer_block") or {}
        marks = item.get("marks")
        draw(
            f"<p class='q'>Question {index}: {_math_html(item.get('question', ''))}</p>"
            f"<p class='meta'>Marks: {marks} &nbsp;|&nbsp; Topic: {html.escape(str(item.get('topic') or 'General'))}</p>",
            spacer=4,
        )
        draw("<p class='label'>Answer:</p>", spacer=2)
        pieces: List[str] = []

        def add_text(value: str, label: str = "") -> None:
            for index, (kind, chunk) in enumerate(_split_code_fences(value)):
                if kind == "code" or _looks_like_code(chunk):
                    # The model sometimes returns code without fences or with
                    # one-space indentation. Repair both before drawing.
                    clean = _reindent_code(chunk)
                    pieces.append(f"<pre class='code'>{html.escape(clean, quote=False)}</pre>")
                else:
                    prefix = f"<span class='label'>{label}:</span> " if label and index == 0 else ""
                    pieces.append(f"<p>{prefix}{_math_html(chunk)}</p>")

        if block.get("introduction"):
            add_text(block["introduction"])
        if block.get("definition"):
            add_text(block["definition"], "Definition")
        for paragraph in block.get("explanation") or []:
            add_text(paragraph)
        if block.get("formulas"):
            for formula in block["formulas"]:
                if _looks_like_code(formula):
                    clean = _reindent_code(formula)
                    pieces.append(f"<pre class='code'>{html.escape(clean, quote=False)}</pre>")
                else:
                    pieces.append(f"<p><span class='formula'>{_math_html(formula)}</span></p>")
        if block.get("steps"):
            list_items: List[str] = []
            for number, step in enumerate(block["steps"], start=1):
                if _looks_like_code(step):
                    if list_items:
                        pieces.append(f"<ol>{''.join(list_items)}</ol>")
                        list_items = []
                    clean = _reindent_code(step)
                    pieces.append(f"<p>{number}. Code:</p>")
                    pieces.append(f"<pre class='code'>{html.escape(clean, quote=False)}</pre>")
                else:
                    list_items.append(f"<li>{_math_html(step)}</li>")
            if list_items:
                pieces.append(f"<ol>{''.join(list_items)}</ol>")
        if block.get("example"):
            add_text(block["example"], "Example")
        if block.get("conclusion"):
            add_text(block["conclusion"], "Conclusion")
        if not pieces:
            pieces.append("<p><i>Answer could not be validated. Check the partial report note.</i></p>")
        for piece in pieces:
            draw(piece, spacer=6 if piece.startswith("<pre") else 5)

    # Page numbers (skip cover)
    total = doc.page_count
    for page_index in range(1, total):
        page = doc.load_page(page_index)
        page.insert_text(
            (A4[0] - MARGIN - 52, A4[1] - 26),
            f"Page {page_index + 1} of {total}",
            fontname="helv", fontsize=8, color=(0.45, 0.45, 0.45),
        )

    buffer = __import__("io").BytesIO()
    # Do not subset fonts here: PyMuPDF's subsetter drops glyphs used by the
    # HTML fallback (Greek sigma, ff). Compress instead.
    doc.save(buffer, garbage=4, deflate=True)
    doc.close()
    return buffer.getvalue()


def _wrap_plain(text: str, size: float, width: float) -> List[str]:
    import fitz

    words = (text or "").split()
    lines: List[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if fitz.get_text_length(candidate, fontname="hebo", fontsize=size) <= width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def validate_pdf(pdf: bytes, questions: List[Dict[str, Any]]) -> List[str]:
    import fitz

    issues: List[str] = []
    try:
        doc = fitz.open(stream=pdf, filetype="pdf")
    except Exception:
        return ["PDF could not be opened"]
    try:
        if doc.page_count < 2:
            issues.append("PDF has no content pages")
        # HTML rendering can produce fi/fl ligatures, which break searchable
        # text and make a question look missing. Normalise before checking.
        text = "".join(page.get_text() for page in doc)
        text = text.replace("ﬁ", "fi").replace("ﬂ", "fl").replace("ﬀ", "ff")
        text = text.replace("ﬃ", "ffi").replace("ﬄ", "ffl").replace("–", "-").replace("’", "'")
        if len(text) < 300:
            issues.append("PDF text is too short")
        for item in questions:
            question = item.get("question") or ""
            # MuPDF's HTML text extraction corrupts Devanagari matras even when
            # the page looks correct. Skip the text-match check for such scripts.
            if DEVANAGARI_RE.search(question):
                continue
            words = re.findall(r"\w+", question.lower())[:6]
            if words and not all(word in text.lower() for word in words):
                issues.append(f"question missing from PDF: {item.get('question_id')}")
                break
        if "SmartPYQ" not in text:
            issues.append("cover page is missing")
    finally:
        doc.close()
    return issues


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------

def _now() -> datetime:
    return datetime.now(timezone.utc)


async def _set_status(db, job: VideoStudyJob, status: str, message: str, progress: int) -> None:
    job.status = status
    job.message = message
    job.progress = progress
    await db.commit()


async def _with_retry(operation, label: str):
    last: Optional[Exception] = None
    for attempt in range(STAGE_ATTEMPTS):
        try:
            return await operation()
        except TransientVideoError as exc:
            last = exc
            logger.warning("Video stage %s failed (attempt %s): %s", label, attempt + 1, exc)
            if attempt + 1 < STAGE_ATTEMPTS:
                await asyncio.sleep(2 * (attempt + 1))
    raise last or VideoJobError(f"{label} failed.")


def _job_path(job: VideoStudyJob) -> Path:
    root = Path(settings.LOCAL_STORAGE_PATH or "./storage").resolve()
    key = job.file_key or ""
    path = (root / key).resolve()
    if root not in path.parents or not path.is_file():
        raise VideoJobError("The uploaded file is missing. Upload the video again.")
    return path


async def process_video_job(db, job: VideoStudyJob) -> None:
    try:
        await _set_status(db, job, JOB_PROCESSING, "Reading the uploaded file.", 8)
        path = _job_path(job)
        mime = job.mime_type or "video/mp4"

        if not job.transcript:
            await _set_status(db, job, JOB_EXTRACTING, "Transcribing the video.", 25)
            transcript = await _with_retry(lambda: transcribe_video(path, mime), "transcription")
            job.transcript = transcript
            job.transcript_words = len(re.findall(r"\w+", transcript))
            await db.commit()
        else:
            await _set_status(db, job, JOB_EXTRACTING, "Using the saved transcript.", 25)

        transcript = job.transcript or ""
        validate_transcript(transcript)

        await _set_status(db, job, JOB_QUESTIONS, "Generating questions.", 45)
        count = max(1, min(int(job.requested_questions or 8), MAX_QUESTIONS))
        questions = await _with_retry(
            lambda: generate_questions(transcript, count, job.subject, job.topic, job.language),
            "question generation",
        )
        missing_questions = max(0, count - len(questions))
        if not job.source_summary:
            job.source_summary = await summarize_source(transcript, job.subject)
        await db.commit()

        await _set_status(db, job, JOB_ANSWERS, "Writing answers.", 60)
        db_questions: List[Dict[str, Any]] = []
        warnings: List[str] = []
        if missing_questions:
            warnings.append(
                f"Only {len(questions)} of {count} requested questions could be built from this video."
            )
        semaphore = asyncio.Semaphore(2)

        async def answer_one(question: QuestionItem) -> Dict[str, Any]:
            async with semaphore:
                try:
                    block, answer_warnings = await _with_retry(
                        lambda: generate_answer(question, transcript, job.source_summary or "", job.subject, job.language),
                        "answer generation",
                    )
                    text = compose_answer_text(block)
                    if len(text) < 60:
                        raise VideoJobError("The generated answer was empty or too short.")
                    return {
                        "question_id": question.question_id,
                        "topic": question.topic,
                        "section": question.section,
                        "marks": question.marks,
                        "question": question.question,
                        "answer_block": block.dict(),
                        "answer_text": text,
                        "validation": {"ok": not answer_warnings, "warnings": answer_warnings},
                    }
                except VideoJobError as exc:
                    logger.warning("Answer failed for %s: %s", question.question_id, exc)
                    return {
                        "question_id": question.question_id,
                        "topic": question.topic,
                        "section": question.section,
                        "marks": question.marks,
                        "question": question.question,
                        "answer_block": {},
                        "answer_text": "",
                        "validation": {"ok": False, "warnings": [str(exc)]},
                    }

        db_questions = list(await asyncio.gather(*(answer_one(q) for q in questions)))
        failed = [item for item in db_questions if not item.get("answer_text")]
        if failed:
            warnings.append(f"{len(failed)} of {len(db_questions)} answers could not be generated.")
        for item in db_questions:
            for warning in (item.get("validation") or {}).get("warnings", []):
                label = f"{item['question_id']}: {warning}"
                if label not in warnings:
                    warnings.append(label)

        job.questions = db_questions
        job.warnings = warnings
        job.partial = (
            bool(failed)
            or bool(missing_questions)
            or any(not (item.get("validation") or {}).get("ok", True) for item in db_questions)
        )
        await db.commit()

        await _set_status(db, job, JOB_VALIDATING, "Checking questions and answers.", 85)
        if not any(item.get("answer_text") for item in db_questions):
            raise VideoJobError("No answer passed validation. The video may not contain enough teaching content.")

        await _set_status(db, job, JOB_PREPARING, "Building the PDF.", 92)
        pdf = await asyncio.to_thread(build_video_pdf, job, db_questions, _now())
        issues = await asyncio.to_thread(validate_pdf, pdf, db_questions)
        if issues:
            logger.warning("Video PDF validation failed for %s: %s", job.job_id, issues)
            raise VideoJobError("The PDF did not pass its layout check. Retry the job.")

        stored = await report_storage.save_report(job.job_id, pdf)
        job.pdf_key = stored["key"]
        job.pdf_provider = stored["provider"]
        job.pdf_file_name = f"video_study_notes_{job.job_id[:8]}.pdf"
        job.status = JOB_COMPLETED
        job.progress = 100
        job.message = "Ready for download." if not job.partial else "Ready for download (partial)."
        job.error = None
        job.completed_at = _now()
        await db.commit()
        logger.info("Video job %s completed (%s questions)", job.job_id, len(db_questions))
    except VideoJobError as exc:
        await _fail(db, job, str(exc))
    except Exception:
        logger.exception("Video job %s failed unexpectedly", job.job_id)
        await _fail(db, job, "Something went wrong while building the notes. Retry the job.")


async def _fail(db, job: VideoStudyJob, message: str) -> None:
    job_id = job.id
    try:
        await db.rollback()
    except Exception:
        pass
    if job_id is not None:
        try:
            job = await db.get(VideoStudyJob, job_id) or job
        except Exception:
            pass
    job.status = JOB_FAILED
    job.error = message
    job.message = "Failed - retry available."
    job.progress = 0
    job.completed_at = _now()
    try:
        await db.commit()
    except Exception:
        logger.warning("Could not save video job failure", exc_info=True)


async def retry_job(db, job: VideoStudyJob) -> None:
    job.status = JOB_QUEUED
    job.error = None
    job.message = "Queued again."
    job.progress = 0
    job.attempts = 0
    await db.commit()


async def reset_stuck_jobs(db) -> int:
    jobs = (
        await db.execute(select(VideoStudyJob).where(VideoStudyJob.status.in_(ACTIVE_STATUSES)))
    ).scalars().all()
    for job in jobs:
        if job.attempts >= 2:
            job.status = JOB_FAILED
            job.error = "The job stopped too many times. Upload the video again."
            job.message = "Failed - retry available."
        else:
            job.status = JOB_QUEUED
            job.progress = 0
            job.message = "Queued again after a restart."
    if jobs:
        await db.commit()
    return len(jobs)


async def _claim(db) -> Optional[VideoStudyJob]:
    from sqlalchemy import update

    job = (
        await db.execute(
            select(VideoStudyJob)
            .where(VideoStudyJob.status == JOB_QUEUED)
            .order_by(VideoStudyJob.created_at.asc())
            .limit(1)
        )
    ).scalars().first()
    if job is None:
        return None
    result = await db.execute(
        update(VideoStudyJob)
        .where(VideoStudyJob.id == job.id, VideoStudyJob.status == JOB_QUEUED)
        .values(
            status=JOB_PROCESSING,
            attempts=VideoStudyJob.attempts + 1,
            progress=5,
            message="Starting.",
            error=None,
            started_at=_now(),
        )
    )
    if result.rowcount != 1:
        await db.rollback()
        return None
    await db.commit()
    await db.refresh(job)
    return job


async def process_next_job(db) -> Optional[str]:
    job = await _claim(db)
    if job is None:
        return None
    await process_video_job(db, job)
    return job.job_id


async def worker_loop() -> None:
    from app.core.database import AsyncSessionLocal

    try:
        async with AsyncSessionLocal() as db:
            await reset_stuck_jobs(db)
    except Exception:
        logger.warning("Could not requeue video jobs", exc_info=True)

    while True:
        try:
            async with AsyncSessionLocal() as db:
                job_id = await process_next_job(db)
            if job_id:
                continue
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.warning("Video worker loop error", exc_info=True)
        await asyncio.sleep(4)


def start_video_worker() -> asyncio.Task:
    return asyncio.create_task(worker_loop(), name="video-study-worker")


async def stop_video_worker(task: Optional[asyncio.Task]) -> None:
    if task is None:
        return
    task.cancel()
    try:
        await task
    except (asyncio.CancelledError, Exception):
        pass
