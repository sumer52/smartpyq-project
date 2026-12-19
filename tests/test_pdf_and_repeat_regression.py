"""PDF export and conservative repeat matching regressions."""
import fitz
from app.services.study_pdf import make_study_pdf
from app.services.analysis_service import repeat_pair, _cluster_similar


def test_shared_section_boilerplate_is_not_a_repeat():
    suffix = " (4 marks) PART B · Answer ALL questions. 6 × 8 = 48 marks"
    assert not repeat_pair("Define schema and instance." + suffix, "Differentiate between DELETE and TRUNCATE." + suffix)
    assert _cluster_similar(["Define schema and instance." + suffix, "Differentiate between DELETE and TRUNCATE." + suffix], .65) == []


def test_rephrased_indexing_is_a_repeat():
    assert repeat_pair("Explain indexing in databases and when it improves query performance.",
                       "Explain indexing in databases and its impact on query performance.")
    assert not repeat_pair("Calculate the resistance at 12 volts.", "Calculate the resistance at 24 volts.")


def test_pdf_contains_questions_answers_and_multiple_pages():
    pdf = make_study_pdf([
        {"role": "user", "content": "Explain DBMS"},
        {"role": "assistant", "content": "## DBMS\nA database management system.\n\n| Term | Meaning |\n|---|---|\n| SQL | Structured Query Language |\n\n" + ("Database revision notes.\n" * 150)},
    ])
    assert pdf.startswith(b"%PDF")
    with fitz.open(stream=pdf, filetype="pdf") as doc:
        extracted = "".join(page.get_text() for page in doc)
        assert len(doc) > 1
        assert "SmartPYQ Study Notes" in extracted
        assert "Explain DBMS" in extracted
        assert "Structured Query Language" in extracted
        assert "AI-generated" in extracted
