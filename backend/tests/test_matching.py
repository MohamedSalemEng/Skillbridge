"""Unit tests for the matching module (UC-12, FR-22). No database needed."""
import pytest

from app.services.matching import RequiredSkill, compute_match

PY = RequiredSkill(1, "Python", 5)
SQL = RequiredSkill(2, "SQL", 3)
REACT = RequiredSkill(3, "React", 2)


def test_documented_example_gives_70_percent():
    r = compute_match({1, 3}, [PY, SQL, REACT])  # (5 + 2) / 10
    assert r.score == 70
    assert [s.name for s in r.matched] == ["Python", "React"]
    assert [s.name for s in r.missing] == ["SQL"]
    assert r.matched_weight == 7 and r.total_weight == 10
    assert "2 of 3" in r.explanation and "70%" in r.explanation and "SQL" in r.explanation


def test_all_skills_gives_100():
    assert compute_match({1, 2, 3}, [PY, SQL, REACT]).score == 100


def test_no_skills_gives_0_and_everything_missing():
    r = compute_match(set(), [PY, SQL, REACT])
    assert r.score == 0
    assert len(r.missing) == 3 and r.matched == []


def test_extra_student_skills_do_not_change_the_score():
    assert compute_match({1, 2, 3, 99, 100}, [PY, SQL, REACT]).score == 100


@pytest.mark.parametrize(
    "have, expected",
    [({1}, 33), ({1, 2}, 67)],  # 1/3 -> 33, 2/3 -> 67 (rounded to the nearest whole number)
)
def test_rounding(have, expected):
    required = [RequiredSkill(1, "A", 1), RequiredSkill(2, "B", 1), RequiredSkill(3, "C", 1)]
    assert compute_match(have, required).score == expected


def test_weights_matter():
    heavy, light = RequiredSkill(1, "Heavy", 5), RequiredSkill(2, "Light", 1)
    assert compute_match({1}, [heavy, light]).score == 83
    assert compute_match({2}, [heavy, light]).score == 17


def test_no_required_skills_is_an_error_not_a_division_by_zero():
    with pytest.raises(ValueError):
        compute_match({1}, [])
