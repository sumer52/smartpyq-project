"""Normalisation must never merge materially different questions."""

from app.ai.normalization.core import (
    command_verb,
    meaning_conflicts,
    normalize_text,
    numbers,
    operators,
)


def test_formatting_only_variants_are_equal():
    assert normalize_text("Significance of the statue in 'Lawley Road'") == normalize_text(
        "Significance of the statue in Lawley Road."
    )
    assert normalize_text("Effective presentation skills") == normalize_text(
        "EFFECTIVE PRESENTATION SKILLS"
    )


def test_exponents_are_preserved_and_different():
    assert normalize_text("Differentiate x².") == "differentiate x^2"
    assert normalize_text("Differentiate x³.") == "differentiate x^3"
    assert meaning_conflicts("Differentiate x².", "Differentiate x³.")


def test_operators_are_meaning_bearing():
    assert "+" in operators("Solve x + 2 = 5.")
    assert "-" in operators("Solve x - 2 = 5.")
    assert meaning_conflicts("Solve x + 2 = 5.", "Solve x - 2 = 5.")


def test_differentiate_is_not_integrate():
    assert command_verb("Differentiate x^2.").value == "differentiate"
    assert command_verb("Integrate x^2.").value == "integrate"
    assert meaning_conflicts("Differentiate x^2.", "Integrate x^2.")


def test_binary_tree_is_not_binary_search_tree():
    conflicts = meaning_conflicts("Define a binary tree.", "Define a binary search tree.")
    assert conflicts and "key concept" in conflicts[0]


def test_different_algorithms_are_not_the_same_question():
    assert meaning_conflicts("Explain quicksort.", "Explain mergesort.")


def test_numbers_are_extracted():
    assert numbers("Solve 3x + 2 = 11.") == ["3", "2", "11"]
