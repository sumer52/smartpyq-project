"""Tests for the paper-metadata and per-question-mark fixes."""

from pathlib import Path

from app.services.document_analyzer import (
    detect_duration,
    detect_semester,
    detect_university,
    extract_metadata,
    extract_questions,
)
from app.utils.metadata_normalizer import (
    find_best_match,
    normalize_metadata,
    normalize_stream,
    CANONICAL_STREAMS,
)

ROOT = Path(__file__).resolve().parents[1]
REPLAY = ROOT / "benchmarks" / "ai" / "ou_page_replay.txt"
SOURCE = "https://www.osmaniaonline.com/papers/ba-bcom-bba-1-year-general-english-g-17382-jun-2025.pdf"


def test_duration_is_converted_to_minutes():
    assert detect_duration("Time: 3 Hours") == 180
    assert detect_duration("Duration: 90 minutes") == 90
    assert detect_duration("Time: 2 Hours 30 Minutes") == 150
    assert detect_duration("Max. Marks: 80") is None


def test_year_of_study_supplies_a_semester():
    # Annual OU paper: no "Semester" word, only "I - Year".
    assert detect_semester("B.A. / B.Com. I - Year (CDE) Examination, May/June 2025") == "sem1"
    assert detect_semester("B.Sc II Year Examination") == "sem3"
    # A printed semester always wins over the year fallback.
    assert detect_semester("III Year - Semester 5") == "sem5"


def test_university_from_page_text():
    assert detect_university("OSMANIA UNIVERSITY\nFACULTY OF ARTS") == "Osmania University"


def test_university_from_source_address():
    assert detect_university("FACULTY OF ARTS", source_url=SOURCE) == "Osmania University"
    assert detect_university("FACULTY OF ARTS") == ""


def test_ba_is_not_changed_to_bca():
    assert normalize_stream("B.A") == "B.A"
    assert normalize_stream("B.A.") == "B.A"
    assert normalize_stream("BA") == "B.A"
    assert normalize_stream("BCA") == "BCA"
    assert "B.A" in CANONICAL_STREAMS["ba"]

    metadata, corrections = normalize_metadata({"stream": "B.A"})
    assert metadata["stream"] == "B.A"
    assert not any(c["corrected"] == "BCA" for c in corrections)


def test_short_degree_names_need_a_close_match():
    # B.A and BCA score 0.67, which used to pass the 0.6 fuzzy threshold.
    assert find_best_match("B.A", ["BCA", "BBA"], threshold=0.55) is None
    assert find_best_match("BCA", ["BCA", "BBA"], threshold=0.55) == "BCA"


def test_specific_subject_name_is_not_shortened():
    metadata, _ = normalize_metadata({"subject": "General English"})
    assert metadata["subject"] == "General English"


def test_ou_page_metadata_and_marks():
    text = REPLAY.read_text(encoding="utf-8")
    metadata = extract_metadata(text, source_url=SOURCE)

    assert metadata.university == "Osmania University"
    assert metadata.duration_minutes == 180
    assert metadata.semester == "sem1"
    assert metadata.max_marks == 80
    assert "Part A 5x4=20" in metadata.part_pattern

    questions = extract_questions(text)
    assert len(questions) == 18

    part_a = [q for q in questions if q.section == "Part A"]
    part_b = [q for q in questions if q.section == "Part B"]
    assert len(part_a) == 8
    assert len(part_b) == 10
    assert all(q.marks == 4 for q in part_a)
    assert all(q.marks == 12 for q in part_b)
