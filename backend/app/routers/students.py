"""Student profile, skills and dashboard (UC-06, UC-07, UC-09; FR-07 to FR-09, FR-28)."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import require_student
from ..enums import ApplicationStatus, ListingStatus
from ..models import Application, Opportunity, OpportunitySkill, Skill, SkillLevelChange, StudentSkill, User
from ..schemas import OpportunityCardOut, SkillAddIn, StudentProfileIn, StudentProfileOut, StudentSkillOut
from ..services.goals import mark_if_reached
from ..services.listings import LISTING_OPTIONS, card_out, student_skill_ids
from .cv import cv_info

router = APIRouter(prefix="/students", tags=["Student"])


def _skills(db: Session, student_id: int) -> list[StudentSkillOut]:
    rows = db.execute(
        select(Skill.id, Skill.name, StudentSkill.level)
        .join(StudentSkill, StudentSkill.skill_id == Skill.id)
        .where(StudentSkill.student_id == student_id)
        .order_by(Skill.name)
    )
    return [StudentSkillOut(id=i, name=n, level=lv) for i, n, lv in rows]


def completeness(user: User, skills: list) -> tuple[int, list[str]]:
    """Six items, each worth the same: university, major, graduation year, career goals, interests, a skill."""
    p = user.student_profile
    checks = {
        "University": bool(p.university),
        "Major": bool(p.major),
        "Graduation year": p.graduation_year is not None,
        "Career goals": bool(p.career_goals),
        "Interests": bool(p.interests),
        "At least one skill": len(skills) > 0,
    }
    missing = [name for name, ok in checks.items() if not ok]
    return round(100 * (len(checks) - len(missing)) / len(checks)), missing


def _profile_out(db: Session, user: User) -> StudentProfileOut:
    skills = _skills(db, user.id)
    percent, missing = completeness(user, skills)
    p = user.student_profile
    return StudentProfileOut(
        full_name=user.full_name,
        email=user.email,
        university=p.university,
        major=p.major,
        graduation_year=p.graduation_year,
        career_goals=p.career_goals,
        interests=p.interests,
        skills=skills,
        completeness=percent,
        completeness_missing=missing,
        cv=cv_info(db, user.id),
    )


@router.get("/me", response_model=StudentProfileOut)
def get_profile(user: User = Depends(require_student), db: Session = Depends(get_db)):
    return _profile_out(db, user)


@router.put("/me", response_model=StudentProfileOut)
def update_profile(body: StudentProfileIn, user: User = Depends(require_student), db: Session = Depends(get_db)):
    """FR-07."""
    user.full_name = body.full_name
    p = user.student_profile
    p.university = body.university or None
    p.major = body.major or None
    p.graduation_year = body.graduation_year
    p.career_goals = body.career_goals or None
    p.interests = body.interests or None
    db.commit()
    return _profile_out(db, user)


@router.post("/me/skills", response_model=list[StudentSkillOut], status_code=201)
def add_skill(body: SkillAddIn, user: User = Depends(require_student), db: Session = Depends(get_db)):
    """FR-09: a skill must be on the shared list and can only be added once."""
    if db.get(Skill, body.skill_id) is None:
        raise HTTPException(404, "Skill not found in the skill list")
    if db.get(StudentSkill, (user.id, body.skill_id)) is not None:
        raise HTTPException(409, "Skill already added")
    db.add(StudentSkill(student_id=user.id, skill_id=body.skill_id, level=body.level))
    db.add(SkillLevelChange(student_id=user.id, skill_id=body.skill_id, level=body.level))
    try:
        mark_if_reached(db, user.id, body.skill_id, body.level)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Skill already added")
    return _skills(db, user.id)


@router.delete("/me/skills/{skill_id}", response_model=list[StudentSkillOut])
def remove_skill(skill_id: int, user: User = Depends(require_student), db: Session = Depends(get_db)):
    link = db.get(StudentSkill, (user.id, skill_id))
    if link is None:
        raise HTTPException(404, "Skill not in your list")
    db.delete(link)
    db.commit()
    return _skills(db, user.id)


class InDemandSkill(BaseModel):
    name: str
    listings: int  # open approved listings that require this skill
    have: bool  # the student already has it


class MySkillDemand(BaseModel):
    name: str
    level: int
    listings: int  # open listings that require this skill


class StudentDashboardOut(BaseModel):
    completeness: int
    completeness_missing: list[str]
    has_skills: bool
    recommended: list[OpportunityCardOut]
    application_counts: dict[str, int]
    in_demand_skills: list[InDemandSkill]
    my_skills: list[MySkillDemand]
    open_listing_count: int  # open approved listings, to show each skill's share


@router.get("/me/dashboard", response_model=StudentDashboardOut)
def dashboard(user: User = Depends(require_student), db: Session = Depends(get_db)):
    """FR-28: completeness, top 5 recommendations, application counts, most demanded skills."""
    skills = _skills(db, user.id)
    percent, missing = completeness(user, skills)
    skill_ids = student_skill_ids(db, user.id)

    open_listing = (Opportunity.status == ListingStatus.approved) & (Opportunity.deadline >= date.today())

    # Recommendations need skills: without any, every score would be 0, so none are shown.
    top = []
    if skill_ids:
        applied = select(Application.opportunity_id).where(Application.student_id == user.id)
        candidates = db.scalars(
            select(Opportunity).where(open_listing, Opportunity.id.not_in(applied)).options(*LISTING_OPTIONS)
        ).unique().all()
        cards = [card_out(o, skill_ids) for o in candidates]
        cards = [c for c in cards if c.match.score > 0]  # a 0% match is not a recommendation
        # Best match first; on a tie, more matched skills, then the closer deadline.
        cards.sort(key=lambda c: (-c.match.score, -len(c.match.matched), c.deadline, c.id))
        top = cards[:5]

    counts = {s.value: 0 for s in ApplicationStatus}
    rows = db.execute(
        select(Application.status, func.count()).where(Application.student_id == user.id).group_by(Application.status)
    )
    for status, n in rows:
        counts[status.value] = n

    # Demand per skill: how many open approved listings require it (ties: higher total weight, then name).
    n_listings = func.count(OpportunitySkill.opportunity_id)
    demand = db.execute(
        select(Skill.id, Skill.name, n_listings)
        .join(OpportunitySkill, OpportunitySkill.skill_id == Skill.id)
        .join(Opportunity, Opportunity.id == OpportunitySkill.opportunity_id)
        .where(open_listing)
        .group_by(Skill.id, Skill.name)
        .order_by(n_listings.desc(), func.sum(OpportunitySkill.weight).desc(), Skill.name)
    ).all()
    wanted = {sid: n for sid, _, n in demand}
    in_demand = [InDemandSkill(name=name, listings=n, have=sid in skill_ids) for sid, name, n in demand[:5]]
    # The student's own skills, strongest first, each with how many open listings want it.
    mine = sorted(skills, key=lambda k: (-k.level, -wanted.get(k.id, 0), k.name))
    my_skills = [MySkillDemand(name=k.name, level=k.level, listings=wanted.get(k.id, 0)) for k in mine]

    return StudentDashboardOut(
        completeness=percent,
        completeness_missing=missing,
        has_skills=bool(skills),
        recommended=top,
        my_skills=my_skills,
        application_counts=counts,
        in_demand_skills=in_demand,
        open_listing_count=db.scalar(select(func.count(Opportunity.id)).where(open_listing)) or 0,
    )
