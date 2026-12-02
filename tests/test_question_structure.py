"""Structure extraction: sections, numbering, marks, OR groups, continuation."""

from app.services.question_structure import (
    extract_latex,
    extract_marks,
    parse_question_paper,
)


SAMPLE = """Code No. 2023
B.Sc. DEGREE EXAMINATIONS, NOVEMBER 2024
DATA STRUCTURES

SECTION A

1. Define a stack. (4 marks)
2. Explain the operations on a queue. (4 marks)
3. Write the algorithm for binary search. (4 marks)

SECTION B

4. (a) Traverse the following tree.
   (b) Write the inorder sequence. (6 marks)
5. (a) Explain hashing with an example.
   (OR)
   (b) Describe collision resolution. (6 marks)
6. Discuss the time complexity of merge sort. (6 marks)
"""


def test_sections_and_marks():
    parsed = parse_question_paper(SAMPLE)
    assert [q.section for q in parsed.questions][:3] == ["Section A"] * 3
    assert any(q.section == "Section B" for q in parsed.questions)
    assert parsed.questions[0].number == "1"
    assert parsed.questions[0].marks == 4
    assert "stack" in parsed.questions[0].text.lower()


def test_subquestions_keep_parent():
    parsed = parse_question_paper(SAMPLE)
    subs = [q for q in parsed.questions if q.sub_label]
    assert subs, "expected sub-questions"
    assert all(q.parent_number for q in subs)
    assert subs[0].number == "4(a)"
    assert subs[1].number == "4(b)"


def test_or_creates_choice_group_with_options():
    parsed = parse_question_paper(SAMPLE)
    choice = [q for q in parsed.questions if q.choice_group]
    assert len(choice) == 2, [q.number for q in choice]
    group = choice[0].choice_group
    assert choice[0].choice_group == choice[1].choice_group == group
    assert {choice[0].option_label, choice[1].option_label} == {"A", "B"}
    assert choice[0].parent_number == choice[1].parent_number == "5"


def test_question_continues_across_page_break():
    text = (
        "SECTION A\n"
        "1. Discuss the rel-\n"
        "ationship between processes and threads and\n"
        "2. Define deadlock. (4 marks)\n"
    )
    parsed = parse_question_paper(text)
    assert len(parsed.questions) == 2
    assert "relationship between processes" in parsed.questions[0].text
    assert parsed.questions[1].number == "2"


def test_marks_variants():
    assert extract_marks("Explain stacks (5M)") == 5
    assert extract_marks("Explain stacks [5]") == 5
    assert extract_marks("Explain stacks 5 Marks") == 5
    assert extract_marks("Explain stacks") is None
    # Part schemes are not question marks.
    assert extract_marks("8 x 4 = 32") is None


def test_year_and_header_lines_are_not_questions():
    text = (
        "B.Sc. DEGREE EXAMINATIONS, NOVEMBER 2024\n"
        "2023\n"
        "SECTION A\n"
        "1. State the purpose of an index. (4 marks)\n"
        "2. Define normalisation. (4 marks)\n"
    )
    parsed = parse_question_paper(text)
    assert [q.number for q in parsed.questions] == ["1", "2"]


def test_inline_or_is_split():
    text = (
        "SECTION A\n"
        "1. (a) Write a recursive function for factorial. (OR) "
        "(b) Write an iterative version. (5 marks)\n"
        "2. Define recursion. (4 marks)\n"
    )
    parsed = parse_question_paper(text)
    options = [q for q in parsed.questions if q.choice_group]
    assert len(options) == 2
    assert {q.option_label for q in options} == {"A", "B"}


def test_roman_sublabels():
    text = (
        "SECTION A\n"
        "1. Answer the following:\n"
        "   (i) Define a graph.\n"
        "   (ii) What is a spanning tree?\n"
        "2. Define a tree. (4 marks)\n"
    )
    parsed = parse_question_paper(text)
    subs = [q for q in parsed.questions if q.sub_label in ("i", "ii")]
    assert len(subs) == 2
    assert subs[0].number == "1(i)"
    assert subs[1].number == "1(ii)"


def test_math_is_preserved_not_stripped():
    text = (
        "SECTION A\n"
        "1. Evaluate $\\int_0^1 x^2 dx$. (4 marks)\n"
        "2. Find the eigenvalues of $\\begin{pmatrix} 1 & 2 \\\\ 3 & 4 \\end{pmatrix}$.\n"
    )
    parsed = parse_question_paper(text)
    assert "\\int" in parsed.questions[0].text
    assert any("\\int" in s for s in parsed.questions[0].latex)
    assert parsed.questions[1].latex, "matrix LaTeX should be captured"


def test_extract_latex_deduplicates():
    text = "Solve $x^2$ and again $x^2$ with $\\frac{1}{2}$."
    snippets = extract_latex(text)
    assert snippets.count("$x^2$") == 1
    assert any("frac" in s for s in snippets)


def test_empty_text_returns_nothing():
    parsed = parse_question_paper("")
    assert parsed.questions == []
    assert parsed.sections == []


def test_persistent_extractor_uses_structure_parser():
    """The analysis pipeline (which writes Question rows) must get the same
    structure, not the old single-pattern parser."""
    from app.services.question_extractor import extract_questions_from_text

    questions = extract_questions_from_text(SAMPLE)
    assert [q.question_number for q in questions][:2] == ["1", "2"]
    assert any(q.section == "Section B" for q in questions)
    assert any(q.marks == 6 for q in questions)
    assert all(q.original_text and q.normalized_text for q in questions)
    # No fabricated paragraph questions from the legacy fallback.
    assert all(q.question_number for q in questions)


def test_persistent_extractor_falls_back_for_unnumbered_text():
    from app.services.question_extractor import extract_questions_from_text

    text = "Explain normalization with examples. Discuss its advantages in detail."
    questions = extract_questions_from_text(text)
    assert questions, "fallback should still produce a record"
