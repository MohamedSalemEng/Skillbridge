"""Rule-based weighted matching engine (UC-12, FR-22).

Pure Python: no web or database code, so it can be tested alone and improved later.

    score = (sum of weights of required skills the student has
             / sum of weights of all required skills) x 100, rounded to a whole number
"""
from collections.abc import Collection, Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class RequiredSkill:
    skill_id: int
    name: str
    weight: int  # importance, 1 (nice to have) to 5 (essential)


@dataclass(frozen=True)
class MatchResult:
    score: int
    matched: list[RequiredSkill]
    missing: list[RequiredSkill]
    matched_weight: int
    total_weight: int
    explanation: str


def compute_match(student_skill_ids: Collection[int], required: Sequence[RequiredSkill]) -> MatchResult:
    if not required:
        # FR-12 forbids listings without required skills; never divide by zero.
        raise ValueError("an opportunity needs at least one required skill")

    have = set(student_skill_ids)
    matched = [r for r in required if r.skill_id in have]
    missing = [r for r in required if r.skill_id not in have]
    total_weight = sum(r.weight for r in required)
    matched_weight = sum(r.weight for r in matched)

    # Integer arithmetic, rounding half up (so 2/3 gives 67 and 1/3 gives 33).
    score = (matched_weight * 200 + total_weight) // (2 * total_weight)

    explanation = (
        f"You have {len(matched)} of {len(required)} required skills, "
        f"covering {score}% of the importance."
    )
    if missing:
        explanation += " Missing: " + ", ".join(r.name for r in missing) + "."

    return MatchResult(
        score=score,
        matched=matched,
        missing=missing,
        matched_weight=matched_weight,
        total_weight=total_weight,
        explanation=explanation,
    )
