"""Repeat classification: four labels and hard negatives."""

from app.ai.repetition import (
    EXACT,
    NEAR_DUPLICATE,
    SAME_TOPIC,
    UNRELATED,
    classify_pair,
)
from app.ai.repetition.grouping import RepeatMember, build_repeat_groups
from app.services.question_extractor import guess_topic


def classify(a: str, b: str):
    return classify_pair(a, b, topic_left=guess_topic(a), topic_right=guess_topic(b))


def test_exact_ignores_only_formatting():
    verdict = classify("Consonant sounds", "Consonant sounds.")
    assert verdict.label == EXACT


def test_near_duplicate_paraphrase():
    verdict = classify(
        "Relationship between Swami and his grandmother",
        "Describe the relationship between Swami and his grandmother.",
    )
    assert verdict.label == NEAR_DUPLICATE


def test_same_topic_but_different_operation():
    verdict = classify("Differentiate x^2.", "Integrate x^2.")
    assert verdict.label == SAME_TOPIC
    assert verdict.conflicts


def test_unrelated_questions():
    verdict = classify("Consonant sounds", "Significance of the statue in Lawley Road")
    assert verdict.label == UNRELATED


def test_operator_change_blocks_a_repeat_label():
    verdict = classify("Solve x + 2 = 5.", "Solve x - 2 = 5.")
    assert verdict.label == SAME_TOPIC


def test_grouping_does_not_chain_merge():
    members = [
        RepeatMember(question_id="a", text="Define a binary search tree.", topic="trees & graphs"),
        RepeatMember(question_id="b", text="Define binary search tree.", topic="trees & graphs"),
        RepeatMember(question_id="c", text="Define a binary tree.", topic="trees & graphs"),
    ]
    groups = build_repeat_groups(members)
    assert len(groups) == 1
    ids = {m.question_id for m in groups[0].members}
    assert ids == {"a", "b"}
    assert "c" not in ids


def test_identical_questions_in_two_papers_are_exact_repeats():
    members = [
        RepeatMember(question_id="a", text="Consonant sounds", paper_key="p1", year=2024),
        RepeatMember(question_id="b", text="Consonant sounds", paper_key="p2", year=2025),
    ]
    groups = build_repeat_groups(members)
    assert len(groups) == 1
    assert groups[0].relation == EXACT
    assert groups[0].distinct_paper_count == 2
    assert groups[0].distinct_exam_year_count == 2
