"""Segmentation fixtures for OU-style papers."""

from app.ai.segmentation.segmenter import segment_text


PAPER = """
FACULTY OF ARTS
B.A. / B.Com. I-Year Examination, May/June 2025
Subject: General English
PART-A (5x4 = 20 Marks)
Note: Answer any five questions.
1. Significance of the statue in 'Lawley Road'
2. Consonant sounds
PART-B (5x12= 60 Marks)
Note: Answer the following questions.
9. a) How does R.K. Narayan use satire in 'Lawley Road'?
(OR)
b) Explain the different vowel sounds in English.
10. a) Explain the themes in 'Romance of a Busy Broker'.
(OR)
b) Explain the use of symbolism.
"""


def test_sections_and_subparts_are_attached():
    units = segment_text(PAPER, paper_key="test")
    assert [u.section for u in units[:2]] == ["Part A", "Part A"]
    assert units[2].section == "Part B"
    numbers = [u.question_no for u in units]
    assert "1" in numbers and "9(a)" in numbers and "9(b)" in numbers


def test_internal_or_creates_a_choice_group():
    units = segment_text(PAPER, paper_key="test")
    first = next(u for u in units if u.question_no == "9(a)")
    second = next(u for u in units if u.question_no == "9(b)")
    assert first.choice_group and first.choice_group == second.choice_group
    assert {first.option_label, second.option_label} == {"A", "B"}


def test_question_text_keeps_math_and_wording():
    units = segment_text("1. Differentiate x^2 with respect to x.", paper_key="m")
    assert "x^2" in units[0].reviewed_text
    assert units[0].normalized_text.startswith("differentiate")


def test_instruction_lines_are_not_questions():
    units = segment_text(PAPER, paper_key="test")
    joined = " ".join(u.reviewed_text.lower() for u in units)
    assert "answer any five questions" not in joined
    assert "answer the following questions" not in joined


def test_diagram_dependency_is_flagged():
    units = segment_text("1. Draw the circuit diagram shown below.", paper_key="p")
    assert units[0].needs_visual_review is True
