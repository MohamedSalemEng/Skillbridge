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
        RequiredSkill(skill_id=s.skill_id, name=s.skill.name, weight=s.weight)
        for s in sorted(opp.skills, key=lambda s: (-s.weight, s.skill.name))
    ]


def student_skill_ids(db: Session, student_id: int) -> set[int]:
    rows = db.execute(select(StudentSkill.skill_id).where(StudentSkill.student_id == student_id))
    return {r[0] for r in rows}


def match_for(opp: Opportunity, skill_ids: set[int]) -> MatchResult:
    return compute_match(skill_ids, required_skills(opp))


def match_out(result: MatchResult) -> MatchOut:
    def conv(items):
        return [MatchedSkillOut(skill_id=r.skill_id, name=r.name, weight=r.weight) for r in items]

    return MatchOut(
        score=result.score,
        matched=conv(result.matched),
        missing=conv(result.missing),
        matched_weight=result.matched_weight,
        total_weight=result.total_weight,
        explanation=result.explanation,
    )


def skills_out(opp: Opportunity, skill_ids: set[int] | None = None) -> list[RequiredSkillOut]:
    return [
        RequiredSkillOut(
            skill_id=r.skill_id,
            name=r.name,
            weight=r.weight,
            matched=None if skill_ids is None else r.skill_id in skill_ids,
        )
        for r in required_skills(opp)
    ]


def card_out(opp: Opportunity, skill_ids: set[int]) -> OpportunityCardOut:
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
