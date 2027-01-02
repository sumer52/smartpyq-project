"""Osmania University sample-paper pattern (user-supplied, 2027-01-01).

Applied to sample/demo papers for ALL streams (B.Sc, B.Com, BCA, BBA) per
the user's "all stream same" clarification. This is the sample format used
by SmartPYQ placeholders; the exact structure may vary by subject and
regulation, and model papers are never presented as authentic PYQs.

    Part A — Short Answer: 8 questions given, answer any 5,
             4 marks each = 20 marks (different units;
             definitions / short explanations / formulas / short problems)
    Part B — Long Answer: 10 questions given, answer 5,
             12 marks each = 60 marks (usually one per unit with
             internal choice; detailed answers / derivations /
             programs / numerical problems)
    Total: 18 questions given, answer 10, 80 marks.
"""

PART_A_GIVEN = 8
PART_A_ANSWER = 5
PART_A_MARKS_EACH = 4
PART_A_TOTAL = PART_A_ANSWER * PART_A_MARKS_EACH  # 20

PART_B_GIVEN = 10
PART_B_ANSWER = 5
PART_B_MARKS_EACH = 12
PART_B_TOTAL = PART_B_ANSWER * PART_B_MARKS_EACH  # 60

TOTAL_GIVEN = PART_A_GIVEN + PART_B_GIVEN  # 18
TOTAL_ANSWER = PART_A_ANSWER + PART_B_ANSWER  # 10
TOTAL_MARKS = PART_A_TOTAL + PART_B_TOTAL  # 80

PATTERN_VARY_NOTE = (
    "Note: the exact structure may vary by subject and regulation."
)

PART_A_TYPES = ("definition", "short explanation", "formula", "short problem")
PART_B_TYPES = (
    "detailed explanation",
    "derivation",
    "program",
    "numerical problem",
)
_UNITS = ("I", "II", "III", "IV", "V")


def part_a_slots():
    """8 honest placeholder slots (unit + type), no invented questions."""
    return [
        {
            "number": i + 1,
            "unit": _UNITS[i % len(_UNITS)],
            "type": PART_A_TYPES[i % len(PART_A_TYPES)],
            "marks": PART_A_MARKS_EACH,
        }
        for i in range(PART_A_GIVEN)
    ]


def part_b_slots():
    """10 placeholder slots: internal-choice pairs, one pair per unit."""
    slots = []
    for i in range(PART_B_GIVEN):
        number = PART_A_GIVEN + i + 1
        pair_start = PART_A_GIVEN + (i // 2) * 2 + 1
        slots.append(
            {
                "number": number,
                "unit": _UNITS[i // 2],
                "type": PART_B_TYPES[i % len(PART_B_TYPES)],
                "marks": PART_B_MARKS_EACH,
                "choice_with": pair_start + 1 if number == pair_start else pair_start,
            }
        )
    return slots


def pattern_summary() -> str:
    return (
        f"Part A: answer any {PART_A_ANSWER} of {PART_A_GIVEN} "
        f"({PART_A_MARKS_EACH} marks each, {PART_A_TOTAL} marks). "
        f"Part B: answer {PART_B_ANSWER} of {PART_B_GIVEN} "
        f"({PART_B_MARKS_EACH} marks each, {PART_B_TOTAL} marks). "
        f"Total: answer {TOTAL_ANSWER} of {TOTAL_GIVEN} questions, "
        f"{TOTAL_MARKS} marks."
    )


def sample_paper_lines(*, subject, stream, specialization, semester_label, year):
    """Full sample-paper text: header, instructions, Part A/B slots.

    One small sample notice near the top; question slots are labelled
    placeholders by unit/type — no invented subject questions.
    """
    from app.services.paper_provenance import DEMO_NOTICE

    lines = [
        "Osmania University",
        f"{stream} {specialization} — {semester_label}",
        f"Subject: {subject} ({year})",
        f"Max. Marks: {TOTAL_MARKS}",
        DEMO_NOTICE,
        "",
        "Instructions:",
        f"1. Part A: answer any {PART_A_ANSWER} of the {PART_A_GIVEN} "
        f"short-answer questions ({PART_A_MARKS_EACH} marks each, "
        f"{PART_A_TOTAL} marks).",
        f"2. Part B: answer {PART_B_ANSWER} of the {PART_B_GIVEN} "
        f"long-answer questions ({PART_B_MARKS_EACH} marks each, "
        f"{PART_B_TOTAL} marks), with internal choice in each unit.",
        f"3. Answer {TOTAL_ANSWER} questions in all, for {TOTAL_MARKS} marks.",
        "Model practice questions by unit and type — practise with your "
        "syllabus topics for each unit. Not real exam questions.",
        PATTERN_VARY_NOTE,
        "",
        f"PART A — Short Answer ({PART_A_TOTAL} marks)",
        f"Answer any {PART_A_ANSWER} of the following {PART_A_GIVEN} "
        f"questions. Each question carries {PART_A_MARKS_EACH} marks.",
    ]
    for slot in part_a_slots():
        lines.append(
            f"{slot['number']}. {subject} — Unit {slot['unit']}: write a "
            f"short {slot['type']} answer on one key topic from this unit. "
            f"({slot['marks']} marks)"
        )
    lines += [
        "",
        f"PART B — Long Answer ({PART_B_TOTAL} marks)",
        f"Answer {PART_B_ANSWER} of the following {PART_B_GIVEN} questions, "
        f"choosing one from each unit (internal choice). Each question "
        f"carries {PART_B_MARKS_EACH} marks.",
    ]
    for slot in part_b_slots():
        lines.append(
            f"{slot['number']}. {subject} — Unit {slot['unit']}: discuss "
            f"one main topic from this unit in detail ({slot['type']}), "
            f"with examples where suitable. OR choice with "
            f"Q{slot['choice_with']}. ({slot['marks']} marks)"
        )
    lines += ["", f"Total: {TOTAL_MARKS} marks. {PATTERN_VARY_NOTE}"]
    return lines
