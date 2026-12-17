"""Rule-based weighted matching engine (UC-12, FR-22).

Pure Python: no web or database code, so it can be tested alone and improved later.

Each required skill has an importance weight (1 to 5) and a minimum proficiency level
(1 Beginner, 2 Intermediate, 3 Advanced, 4 Expert). For each required skill the student earns:

    weight                         if their level >= the minimum level
    weight x level / minimum level if they have the skill below the minimum (partial credit)
    0                              if they do not have the skill

    score = earned / sum of all weights x 100, rounded half up to a whole number

A listing whose skills all have the minimum level Beginner gives the same scores as before levels existed.
"""
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction

LEVELS = {1: "Beginner", 2: "Intermediate", 3: "Advanced", 4: "Expert"}
MAX_LEVEL = 4


@dataclass(frozen=True)
class RequiredSkill:
    skill_id: int
    name: str
    weight: int  # importance, 1 (nice to have) to 5 (essential)
    min_level: int = 1  # 1 Beginner .. 4 Expert


@dataclass(frozen=True)
class PartialSkill:
    skill: RequiredSkill
    level: int  # the student's level, below skill.min_level


@dataclass(frozen=True)
class MatchResult:
    score: int
    matched: list[RequiredSkill]  # present at or above the minimum level
    partial: list[PartialSkill]  # present but below the minimum level
    missing: list[RequiredSkill]  # not present
    matched_weight: Fraction  # earned importance (can be fractional with partial credit)
    total_weight: int
    explanation: str


def _levels(student_skills: Mapping[int, int] | Collection[int]) -> dict[int, int]:
    """Accept {skill_id: level}, or a plain set of skill ids (treated as fully proficient)."""
    if isinstance(student_skills, Mapping):
        return dict(student_skills)
    return {sid: MAX_LEVEL for sid in student_skills}


def compute_match(student_skills: Mapping[int, int] | Collection[int], required: Sequence[RequiredSkill]) -> MatchResult:
    if not required:
        # FR-12 forbids listings without required skills; never divide by zero.
        raise ValueError("an opportunity needs at least one required skill")

    have = _levels(student_skills)
    matched, partial, missing = [], [], []
    earned = Fraction(0)
    for r in required:
        level = have.get(r.skill_id)
        if level is None:
            missing.append(r)
        elif level >= r.min_level:
            matched.append(r)
            earned += r.weight
        else:
            partial.append(PartialSkill(r, level))
            earned += Fraction(r.weight * level, r.min_level)
    total_weight = sum(r.weight for r in required)

    # Exact fractions, rounding half up (so 2/3 gives 67 and 1/3 gives 33).
    ratio = earned * 100 / total_weight
    score = int(ratio + Fraction(1, 2))

    explanation = (
        f"You meet {len(matched)} of {len(required)} required skills, "
        f"covering {score}% of the importance."
    )
    if partial:
        explanation += " Below the level needed: " + ", ".join(
            f"{p.skill.name} ({LEVELS[p.level]}, needs {LEVELS[p.skill.min_level]})" for p in partial
        ) + "."
    if missing:
        explanation += " Missing: " + ", ".join(r.name for r in missing) + "."

    return MatchResult(
        score=score,
        matched=matched,
        partial=partial,
        missing=missing,
        matched_weight=earned,
        total_weight=total_weight,
        explanation=explanation,
    )
