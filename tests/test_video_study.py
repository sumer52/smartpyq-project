"""Tests for the video-to-Q&A pipeline.

The model calls are fake here. The pipeline, validation, PDF and API are real.
"""

import json
from pathlib import Path

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.models.video_study import (
    JOB_COMPLETED,
    JOB_FAILED,
    JOB_QUEUED,
    VideoStudyJob,
)
from app.services import report_storage, video_study
from app.services.video_study import (
    AnswerBlock,
    QuestionItem,
    build_video_pdf,
    compose_answer_text,
    generate_answer,
    generate_questions,
    normalize_questions,
    parse_json_payload,
    process_video_job,
    validate_answer,
    validate_pdf,
)

pytestmark = pytest.mark.asyncio


TRANSCRIPT = (
    "Today we study stratified random sampling. The population is divided into "
    "strata that do not overlap. A simple random sample is taken from each "
    "stratum. Proportional allocation gives each stratum a share of the sample "
    "equal to its share of the population. The stratified mean is the weighted "
    "average of the stratum means. The weights are the population proportions. "
    "For example, if a class has sixty girls and forty boys, a sample of ten "
    "students takes six girls and four boys. This method often gives a smaller "
    "variance than simple random sampling. Always define the strata before you "
    "select the sample. Record the sampling frame and the allocation method."
)


def _question(qid="Q1", section="A", marks=2, text="Define stratified random sampling."):
    return QuestionItem(question_id=qid, topic="Sampling", section=section, marks=marks, question=text)


def _block():
    return AnswerBlock(
        introduction="Stratified random sampling is a probability sampling method.",
        definition="The population is divided into non-overlapping groups called strata.",
        explanation=[
            "A simple random sample is drawn from each stratum.",
            "The samples are combined to form the final sample.",
        ],
        formulas=[r"\bar{y}_{st}=\sum_{h=1}^{L}W_h\bar{y}_h"],
        steps=["Given: N = 100 students.", "Required: sample size 10."],
        example="60 girls and 40 boys give 6 girls and 4 boys in a sample of 10.",
        conclusion="It often gives a smaller variance than simple random sampling.",
    )


async def _make_job(db_session, tmp_path, status=JOB_QUEUED, transcript=None):
    root = Path(settings.LOCAL_STORAGE_PATH or "./storage").resolve() / "video_jobs"
    root.mkdir(parents=True, exist_ok=True)
    path = root / "test-video.mp4"
    path.write_bytes(b"fake-video-bytes" * 100)
    job = VideoStudyJob(
        job_id="test-video-job",
        status=status,
        progress=0,
        message="queued",
        title="Stratified Sampling",
        subject="Statistics",
        topic="Sampling",
        language="English",
        requested_questions=2,
        original_filename="lecture.mp4",
        file_key="video_jobs/test-video.mp4",
        mime_type="video/mp4",
        file_size=path.stat().st_size,
        transcript=transcript,
        questions=[],
        warnings=[],
    )
    db_session.add(job)
    await db_session.commit()
    await db_session.refresh(job)
    return job, path


# ---------------------------------------------------------------------------
# Parsing and validation
# ---------------------------------------------------------------------------

def test_parse_json_tolerates_fences_and_commentary():
    assert parse_json_payload('```json\n{"questions": []}\n```') == {"questions": []}
    assert parse_json_payload('Here you go: {"questions": [1]} done') == {"questions": [1]}
    assert parse_json_payload('[{"question": "Q?"}]') == {"questions": [{"question": "Q?"}]}
    with pytest.raises(video_study.VideoJobError):
        parse_json_payload("not json at all")


def test_normalize_questions_dedupes_sorts_and_fixes_metadata():
    raw = [
        {"question": "Define stratified sampling.", "section": "b", "marks": 5, "topic": "Sampling"},
        {"question": "Define stratified random sampling in detail.", "section": "A", "marks": 2},
        {"question": "State two advantages of stratified sampling.", "section": "z", "marks": 4},
        {"text": "missing question"},
    ]
    questions = normalize_questions(raw, requested=8)
    assert len(questions) == 3
    assert [q.section for q in questions] == ["A", "B", "D"]
    assert [q.question_id for q in questions] == ["Q1", "Q2", "Q3"]
    # 5 marks snaps to the nearest allowed value (4).
    assert questions[1].marks == 4
    assert questions[0].question.endswith("?")


async def test_question_generation_splits_large_requests(monkeypatch):
    calls = []

    async def fake_batch(transcript, count, subject, topic, language, avoid):
        calls.append((count, len(avoid)))
        base = len(calls) * 20
        return [
            {
                "question": f"Question {base + index} about stratified sampling?",
                "topic": "Sampling",
                "section": "D",
                "marks": 4,
            }
            for index in range(count)
        ]

    monkeypatch.setattr(video_study, "_request_questions", fake_batch)
    questions = await generate_questions(TRANSCRIPT, 10, None, None, "English")
    assert len(questions) == 10
    assert len(calls) == 2
    assert max(count for count, _avoid in calls) <= 6
    assert calls[1][1] == 6  # second batch is told what is already there


def test_normalize_questions_drops_near_duplicates():
    items = [
        {"question": "How does Neyman allocation determine the sample size for a stratum?", "marks": 4},
        {"question": "Explain how Neyman allocation determines the sample size for a given stratum?", "marks": 4},
        {"question": "What is proportional allocation?", "marks": 2},
    ]
    questions = normalize_questions(items, 3)
    assert len(questions) == 2
    assert questions[0].question.startswith("What is proportional")


def test_trim_answer_removes_filler_and_extra_formulas():
    block = _block()
    block.introduction = "In statistics, sampling is important."
    trimmed = video_study.trim_answer(block, 2, "A")
    assert trimmed.introduction == ""
    assert trimmed.formulas == []
    assert trimmed.steps == []
    assert len(trimmed.explanation) <= 2

    numerical = video_study.trim_answer(_block(), 4, "C")
    assert numerical.steps


def test_two_mark_formula_question_keeps_the_formula():
    block = _block()
    trimmed = video_study.trim_answer(block, 2, "A", "What is the formula for the stratified mean?")
    assert trimmed.formulas
    assert trimmed.formulas[0].startswith("\\bar")

    # A 2-mark question that does not ask for a formula still drops it.
    plain = video_study.trim_answer(block, 2, "A", "What is stratified sampling?")
    assert plain.formulas == []


def test_numerical_answers_keep_given_required_and_calculation():
    block = _block()
    block.steps = [
        "Given: N = 100, n = 10.",
        "Required: sample size for each stratum.",
        "Formula: n_h = n * N_h / N.",
        "Substitution: n_h = 10 * 60 / 100.",
        "Calculation: girls = 6, boys = 4.",
        "Final Answer: 6 girls and 4 boys.",
    ]
    for marks in (2, 4, 8):
        trimmed = video_study.trim_answer(block, marks, "C", "Calculate the sample size.")
        assert any(step.startswith("Given:") for step in trimmed.steps)
        assert any(step.startswith("Required:") for step in trimmed.steps)
        assert any(step.startswith("Calculation:") for step in trimmed.steps)

    # A 2-mark numerical question keeps a formula without being asked for it.
    assert video_study.trim_answer(block, 2, "C", "Calculate the sample size.").formulas


def test_compose_answer_uses_fixed_order():
    block = _block()
    text = compose_answer_text(block)
    positions = [text.index(label) for label in ("Definition:", "Formula:", "Steps:", "Example:", "Conclusion:")]
    assert positions == sorted(positions)
    assert "\\bar" not in text
    assert "1. Given: N = 100 students." in text


def test_validate_answer_flags_empty_short_and_unrelated():
    warnings = validate_answer("Define sampling.", AnswerBlock(), 2)
    assert warnings == ["answer is empty"]

    short = AnswerBlock(introduction="It is a method.", definition="A method.")
    warnings = validate_answer("Define stratified random sampling.", short, 8)
    assert any("short" in w for w in warnings)

    unrelated = AnswerBlock(
        introduction="The French Revolution began in 1789 and changed Europe.",
        definition="It was a political change.",
        explanation=["Many events followed."],
    )
    warnings = validate_answer("Define stratified random sampling.", unrelated, 4)
    assert any("may not match" in w for w in warnings)


def test_math_html_keeps_symbols_and_escapes_markup():
    markup = video_study._math_html(r"\frac{60}{100} \times 10 = 6, x_{h}^{2}, \bar{y}_{st} < 7")
    assert "(60)/(100)" in markup
    assert "×" in markup
    assert "<sub>h</sub>" in markup
    assert "<sup>2</sup>" in markup
    assert "&lt;" in markup
    assert "\\frac" not in markup


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------

async def test_pdf_contains_questions_answers_and_page_numbers(db_session, tmp_path):
    import fitz

    job, _path = await _make_job(db_session, tmp_path)
    questions = [
        {
            **_question(text="Define stratified random sampling.").dict(),
            "answer_block": _block().dict(),
            "answer_text": compose_answer_text(_block()),
            "validation": {"ok": True, "warnings": []},
        },
        {
            **_question(qid="Q2", section="B", marks=8, text="Explain proportional allocation.").dict(),
            "answer_block": _block().dict(),
            "answer_text": compose_answer_text(_block()),
            "validation": {"ok": True, "warnings": []},
        },
    ]
    pdf = build_video_pdf(job, questions)
    assert pdf[:4] == b"%PDF"
    assert validate_pdf(pdf, questions) == []

    doc = fitz.open(stream=pdf, filetype="pdf")
    text = "".join(page.get_text() for page in doc)
    # The HTML renderer emits typographic ligatures (fi, fl). Keep the PDF
    # searchable in tests by normalising them, as validate_pdf does.
    text = text.replace("ﬁ", "fi").replace("ﬂ", "fl")
    assert "VIDEO STUDY NOTES" in text
    assert "Question 1" in text and "Question 2" in text
    assert "Definition:" in text
    assert "Σ" in text and "\bar" not in text
    assert "<sub>" not in text
    assert len(pdf) < 2_000_000  # subset fonts; a 2-page note is not megabytes
    assert "Page 2 of" in text
    assert doc.page_count >= 2
    doc.close()


def test_reindent_code_repairs_one_space_python():
    code = "def add(a, b):\n if b != 0:\n return a + b\n return b\n\nfor number in range(1, 6):\n print(add(number, 2))"
    fixed = video_study._reindent_code(code)
    assert "    if b != 0:" in fixed
    assert "        return a + b" in fixed
    assert "    return b" in fixed
    assert "    print(add(number, 2))" in fixed
    compile(fixed, "<test>", "exec")

    with_top_level = "def add(a, b):\n if b != 0:\n return a + b\n return b\n\nprint(add(2, 3))"
    fixed_top = video_study._reindent_code(with_top_level)
    assert "\nprint(add(2, 3))" in fixed_top
    compile(fixed_top, "<test>", "exec")


async def test_math_transcript_formulas_and_symbols_survive_pdf(db_session, tmp_path):
    import fitz

    job, _path = await _make_job(db_session, tmp_path)
    block = AnswerBlock(
        introduction="The stratified mean is a weighted average of the stratum means.",
        definition="The variance of the sample mean is sigma squared over n.",
        explanation=[
            "The stratified mean uses population weights.",
            "The variance formula uses the population variance.",
        ],
        formulas=[
            r"\bar{y}_{st}=\sum_{h=1}^{L}W_h\bar{y}_h",
            r"\sigma^2=\frac{1}{N}\sum_{i=1}^{N}(x_i-\mu)^2",
        ],
        steps=[],
        example="For two strata, W_1 = 0.6 and W_2 = 0.4.",
        conclusion="The weighted mean equals the stratified estimate.",
    )
    questions = [
        {
            **_question(section="B", marks=8, text="Derive the stratified mean formula.").dict(),
            "answer_block": block.dict(),
            "answer_text": compose_answer_text(block),
            "validation": {"ok": True, "warnings": []},
        }
    ]
    pdf = build_video_pdf(job, questions)
    doc = fitz.open(stream=pdf, filetype="pdf")
    text = "".join(page.get_text() for page in doc).replace("ﬁ", "fi")
    doc.close()

    assert "Σ" in text
    assert "σ" in text and "μ" in text
    assert "(1)/(N)" in text
    assert "ȳ" in text or "y\u0304" in text
    assert "\\frac" not in text and "\\bar" not in text
    assert "<sub>" not in text and "<sup>" not in text
    assert "$`" not in text and "```" not in text


async def test_cs_transcript_code_stays_intact_in_pdf(db_session, tmp_path):
    import fitz

    job, _path = await _make_job(db_session, tmp_path)
    code = """```python
def add(a, b):
    if a <= b and b != 0:
        return a + b
    return b

print(add(2, 3))
print(x_1)
```"""
    block = AnswerBlock(
        introduction="The function returns the sum of two numbers.",
        definition="A function is a reusable block of code.",
        explanation=["The function checks the values before it adds them.", code],
        formulas=[],
        steps=[],
        example="add(2, 3) returns 5.",
        conclusion="The code keeps its indentation and symbols.",
    )
    assert not any("markdown" in w for w in validate_answer(block.introduction, block, 8))
    questions = [
        {
            **_question(section="B", marks=8, text="Explain the add function with code.").dict(),
            "answer_block": block.dict(),
            "answer_text": compose_answer_text(block),
            "validation": {"ok": True, "warnings": []},
        }
    ]
    pdf = build_video_pdf(job, questions)
    doc = fitz.open(stream=pdf, filetype="pdf")
    text = "".join(page.get_text() for page in doc)

    assert "def add(a, b):" in text
    assert "    if a <= b and b != 0:" in text
    assert "        return a + b" in text
    assert "print(add(2, 3))" in text
    assert "print(x_1)" in text  # code is not converted into math subscripts
    assert "```" not in text

    code_fonts = []
    for page in doc:
        for span in page.get_text("dict")["blocks"]:
            for line in span.get("lines", []):
                for item in line["spans"]:
                    if "def add" in item["text"]:
                        code_fonts.append(item["font"])
    doc.close()
    assert code_fonts and any("Mono" in font for font in code_fonts)


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------

async def test_pipeline_completes_and_writes_pdf(db_session, tmp_path, monkeypatch):
    job, _path = await _make_job(db_session, tmp_path)

    async def fake_transcribe(path, mime):
        return TRANSCRIPT

    async def fake_questions(transcript, count, subject, topic, language):
        return [
            _question(),
            _question("Q2", "B", 8, "Explain proportional allocation with an example."),
        ]

    async def fake_summary(transcript, subject):
        return "Summary of stratified sampling."

    async def fake_answer(question, transcript, summary, subject, language):
        return _block(), []

    monkeypatch.setattr(video_study, "transcribe_video", fake_transcribe)
    monkeypatch.setattr(video_study, "generate_questions", fake_questions)
    monkeypatch.setattr(video_study, "summarize_source", fake_summary)
    monkeypatch.setattr(video_study, "generate_answer", fake_answer)

    await process_video_job(db_session, job)
    await db_session.refresh(job)

    assert job.status == JOB_COMPLETED
    assert job.progress == 100
    assert job.partial is False
    assert len(job.questions) == 2
    assert all(item["answer_text"] for item in job.questions)
    assert job.pdf_key
    pdf_path = report_storage.local_download_path(job.pdf_key)
    assert pdf_path.read_bytes()[:4] == b"%PDF"


async def test_empty_transcript_fails_with_clear_message(db_session, tmp_path, monkeypatch):
    job, _path = await _make_job(db_session, tmp_path)

    async def fake_transcribe(path, mime):
        return "NO_SPEECH"

    monkeypatch.setattr(video_study, "transcribe_video", fake_transcribe)
    await process_video_job(db_session, job)
    await db_session.refresh(job)

    assert job.status == JOB_FAILED
    assert "no readable speech" in job.error.lower()
    assert job.questions == []


async def test_short_transcript_is_rejected(db_session, tmp_path, monkeypatch):
    job, _path = await _make_job(db_session, tmp_path)

    async def fake_transcribe(path, mime):
        return "Only a few words."

    monkeypatch.setattr(video_study, "transcribe_video", fake_transcribe)
    await process_video_job(db_session, job)
    await db_session.refresh(job)
    assert job.status == JOB_FAILED
    assert "too short" in job.error.lower()


async def test_partial_answers_are_reported(db_session, tmp_path, monkeypatch):
    job, _path = await _make_job(db_session, tmp_path)

    async def fake_transcribe(path, mime):
        return TRANSCRIPT

    async def fake_questions(transcript, count, subject, topic, language):
        return [_question(), _question("Q2", "B", 8, "Explain proportional allocation.")]

    async def fake_answer(question, transcript, summary, subject, language):
        if question.question_id == "Q2":
            raise video_study.VideoJobError("invalid JSON from model")
        return _block(), []

    monkeypatch.setattr(video_study, "transcribe_video", fake_transcribe)
    monkeypatch.setattr(video_study, "generate_questions", fake_questions)
    monkeypatch.setattr(video_study, "summarize_source", lambda *a: _empty())
    monkeypatch.setattr(video_study, "_with_retry", _no_retry)
    monkeypatch.setattr(video_study, "generate_answer", fake_answer)

    await process_video_job(db_session, job)
    await db_session.refresh(job)
    assert job.status == JOB_COMPLETED
    assert job.partial is True
    assert job.warnings
    assert job.progress == 100


async def _empty():
    return ""


async def _no_retry(operation, label):
    return await operation()


# ---------------------------------------------------------------------------
# API
# ---------------------------------------------------------------------------

async def test_upload_rejects_wrong_file_type(client):
    response = await client.post(
        "/api/v1/video/jobs",
        files={"file": ("notes.txt", b"hello", "text/plain")},
        data={"title": "Test"},
    )
    assert response.status_code == 415


async def test_upload_duplicate_returns_same_job(client):
    files = {"file": ("lecture.mp4", b"fake-video-bytes" * 100, "video/mp4")}
    data = {"title": "Duplicate test", "subject": "Statistics", "questions": "2"}
    first = await client.post("/api/v1/video/jobs", files=files, data=data)
    assert first.status_code == 202, first.text

    files = {"file": ("lecture.mp4", b"fake-video-bytes" * 100, "video/mp4")}
    second = await client.post("/api/v1/video/jobs", files=files, data=data)
    assert second.status_code == 200
    assert second.json()["duplicate"] is True
    assert second.json()["job_id"] == first.json()["job_id"]


async def test_status_endpoint_hides_transcript(client, db_session):
    job, _path = await _make_job(db_session, tmp_path=None)
    response = await client.get(f"/api/v1/video/jobs/{job.job_id}")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == JOB_QUEUED
    assert "transcript" not in body
    assert body["steps"][0]["label"] == "Video processing"
