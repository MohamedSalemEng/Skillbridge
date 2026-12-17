"""Helpers shared by the routers: loading listings and turning them into API output."""
from datetime import date

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from ..enums import ListingStatus
from ..models import Opportunity, OpportunitySkill, StudentSkill, User
from ..schemas import MatchedSkillOut, MatchOut, OpportunityCardOut, RequiredSkillOut
from .matching import MatchResult, RequiredSkill, compute_match

# Loads everything a listing needs in a few queries (no per-row lazy loading).
LISTING_OPTIONS = (
    joinedload(Opportunity.employer).joinedload(User.employer_profile),
    selectinload(Opportunity.skills).joinedload(OpportunitySkill.skill),
)


def company_name(opp: Opportunity) -> str:
    profile = opp.employer.employer_profile
    return profile.company_name if profile else opp.employer.full_name


def required_skills(opp: Opportunity) -> list[RequiredSkill]:
    return [
        RequiredSkill(skill_id=s.skill_id, name=s.skill.name, weight=s.weight, min_level=s.min_level)
        for s in sorted(opp.skills, key=lambda s: (-s.weight, s.skill.name))
    ]


def student_skill_levels(db: Session, student_id: int) -> dict[int, int]:
    """{skill_id: level} for one student."""
    rows = db.execute(select(StudentSkill.skill_id, StudentSkill.level).where(StudentSkill.student_id == student_id))
    return {sid: level for sid, level in rows}


# Older name kept for callers that only test membership ("skill_id in ...").
student_skill_ids = student_skill_levels


def match_for(opp: Opportunity, levels: dict[int, int]) -> MatchResult:
    return compute_match(levels, required_skills(opp))


def match_out(result: MatchResult) -> MatchOut:
    def conv(items, levels=None):
        return [
            MatchedSkillOut(skill_id=r.skill_id, name=r.name, weight=r.weight, min_level=r.min_level,
                            your_level=None if levels is None else levels[i])
            for i, r in enumerate(items)
        ]

    return MatchOut(
        score=result.score,
        matched=conv(result.matched),
        partial=conv([p.skill for p in result.partial], [p.level for p in result.partial]),
        missing=conv(result.missing),
        matched_weight=round(float(result.matched_weight), 2),
        total_weight=result.total_weight,
        explanation=result.explanation,
    )


def skills_out(opp: Opportunity, levels: dict[int, int] | None = None) -> list[RequiredSkillOut]:
    out = []
    for r in required_skills(opp):
        mine = None if levels is None else levels.get(r.skill_id)
        out.append(
            RequiredSkillOut(
                skill_id=r.skill_id,
                name=r.name,
                weight=r.weight,
                min_level=r.min_level,
                matched=None if levels is None else (mine is not None and mine >= r.min_level),
                partial=mine is not None and mine < r.min_level,
                your_level=mine,
            )
        )
    return out


def card_out(opp: Opportunity, skill_ids: dict[int, int]) -> OpportunityCardOut:
    """A listing as a student sees it in a list: details plus the student's match."""
    return OpportunityCardOut(
        id=opp.id,
        title=opp.title,
        company_name=company_name(opp),
        type=opp.type,
        location=opp.location,
        deadline=opp.deadline,
        positions=opp.positions,
        deadline_passed=deadline_passed(opp),
        skills=skills_out(opp, skill_ids),
        match=match_out(match_for(opp, skill_ids)),
    )


def deadline_passed(opp: Opportunity) -> bool:
    # A listing accepts applications up to and including its deadline date.
    return opp.deadline < date.today()


def load_listing(db: Session, opportunity_id: int) -> Opportunity | None:
    return db.execute(
        select(Opportunity).where(Opportunity.id == opportunity_id).options(*LISTING_OPTIONS)
    ).scalar_one_or_none()


def get_owned_listing(db: Session, opportunity_id: int, employer: User) -> Opportunity:
    """404 when missing, 403 when it belongs to another employer."""
    opp = load_listing(db, opportunity_id)
    if opp is None:
        raise HTTPException(404, "Listing not found")
    if opp.employer_id != employer.id:
        raise HTTPException(403, "This listing belongs to another employer")
    return opp


def visible_to_students(opp: Opportunity | None) -> bool:
    return opp is not None and opp.status in (ListingStatus.approved, ListingStatus.closed)
