"""Historical counts must separate instances, papers and years."""

from app.ai.repetition.grouping import RepeatMember, build_repeat_groups


def test_occurrence_can_exceed_paper_and_year_counts():
    members = [
        RepeatMember(question_id="a", text="Consonant sounds", paper_key="p2023", year=2023),
        RepeatMember(question_id="b", text="Consonant sounds", paper_key="p2023", year=2023),
        RepeatMember(question_id="c", text="Consonant sounds", paper_key="p2024", year=2024),
    ]
    groups = build_repeat_groups(members)
    assert len(groups) == 1
    group = groups[0]
    assert group.distinct_paper_count == 2
    assert group.distinct_exam_year_count == 2
    assert len(group.members) == 3
    payload = group.to_dict()
    assert payload["occurrence_count"] == 3
    assert "Based on available" in payload["coverage_note"]


def test_missing_year_is_not_invented():
    members = [
        RepeatMember(question_id="a", text="Consonant sounds", paper_key="p1", year=None),
        RepeatMember(question_id="b", text="Consonant sounds", paper_key="p2", year=None),
    ]
    payload = build_repeat_groups(members)[0].to_dict()
    assert payload["distinct_exam_year_count"] == 0
    assert payload["observed_years"] == []
