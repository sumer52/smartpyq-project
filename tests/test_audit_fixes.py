"""Regression tests for fixes found in the production audit (chatbot + PDF)."""

import fitz

from app.routers.assistant import AssistantContext, merge_context, parse_subject
from app.services.study_report import build_report_pdf


def test_followup_phrase_is_not_taken_as_subject():
    assert parse_subject("Show me the repeated questions from those papers.", ["Botany"]) is None
    assert parse_subject("Give me the important questions from those papers.", ["Botany"]) is None


def test_followup_inherits_subject_from_history():
    history = [
        {"role": "user", "content": "Show me Botany papers."},
        {"role": "assistant", "content": "Here are the Botany papers."},
    ]
    merged = merge_context(
        "Show me the repeated questions from those papers.",
        AssistantContext(),
        ["Botany", "Physics"],
        history,
    )
    assert merged["subject"] == "Botany"


def test_explicit_subject_wins_over_history():
    history = [{"role": "user", "content": "Show me Botany papers."}]
    merged = merge_context(
        "Show me Physics papers instead of those", AssistantContext(), ["Botany", "Physics"], history
    )
    assert merged["subject"] == "Physics"


def test_followup_without_history_has_no_invented_subject():
    merged = merge_context(
        "Show me the repeated questions from those papers.",
        AssistantContext(),
        ["Botany", "Physics"],
        [{"role": "user", "content": "hello"}],
    )
    assert merged["subject"] is None


def test_pdf_keeps_devanagari_and_telugu_text():
    answer = "बल = द्रव्यमान × त्वरण।\nన్యూటన్ రెండవ నియమం: బలం = ద్రవ్యరాశి × త్వరణం."
    pdf = build_report_pdf(
        "भौतिक विज्ञान नोट्स",
        {"subject": "Physics"},
        [{"question": "न्यूटन का नियम क्या है?", "marks": 2, "answer": answer}],
        mode="answers",
    )
    doc = fitz.open(stream=pdf, filetype="pdf")
    text = "\n".join(page.get_text() for page in doc)
    assert "न्यूटन का नियम" in text
    assert "बल = द्रव्यमान × त्वरण" in text
    assert "న్యూటన్" in text
    assert "\ufffd" not in text
    assert len(doc) >= 2


def test_pdf_keeps_line_breaks_in_answers():
    answer = "Step 1: write the formula\nStep 2: put the values\n\nFinal answer: 42"
    pdf = build_report_pdf(
        "Steps",
        {},
        [{"question": "Show steps", "answer": answer}],
        mode="answers",
    )
    doc = fitz.open(stream=pdf, filetype="pdf")
    text = "\n".join(page.get_text() for page in doc)
    assert "Step 1: write the formula\nStep 2: put the values" in text
    assert "Final answer: 42" in text

def test_markdown_table_becomes_readable_bullets():
    from app.services.study_report import clean_answer_text

    raw = "| # | Feature | Indexing |\n| --- | --- | --- |\n| 1 | Speed | Fast |\n| 2 | Storage | Extra |"
    cleaned = clean_answer_text(raw)
    assert "|" not in cleaned
    assert "• 1; Feature: Speed; Indexing: Fast" in cleaned
    assert "• 2; Feature: Storage; Indexing: Extra" in cleaned

def test_pdf_does_not_repeat_marks_in_question():
    pdf = build_report_pdf(
        "Marks check",
        {},
        [{"question": "Define DBMS. (4 marks)", "marks": 4, "answer": "A DBMS is software that stores data."}],
        mode="questions",
    )
    doc = fitz.open(stream=pdf, filetype="pdf")
    text = "\n".join(page.get_text() for page in doc)
    assert "(4 marks) (4 marks)" not in text
    assert "Define DBMS. (4 marks)" in text
