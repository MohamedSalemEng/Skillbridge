"""Opportunities: browse, details, post, edit, close, applicants
(UC-10, UC-11, UC-16 to UC-20; FR-12 to FR-15, FR-20, FR-21, FR-25)."""
import math
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from ..db import get_db
from ..deps import require_employer, require_student
from ..enums import ListingStatus, OpportunityType
from ..models import (
    Application,
    EmployerProfile,
    Opportunity,
    OpportunitySkill,
    Skill,
    StudentSkill,
    User,
)
from ..schemas import (
    AdminListingOut,
    ApplicantOut,
    MyListingOut,
    OpportunityDetailOut,
    OpportunityIn,
    OpportunityPage,
)
from ..services import listings as L
from ..services.matching import compute_match
from .skills import like_pattern

router = APIRouter(prefix="/opportunities", tags=["Opportunities"])
PAGE_SIZE = 10


# ---------- student: browse and details ----------
@router.get("", response_model=OpportunityPage)
def browse(
    q: str = Query(default="", max_length=100),
    type: OpportunityType | None = None,
    location: str = Query(default="", max_length=100),
    skill_id: int | None = None,
    sort: Literal["best_match", "newest", "deadline"] = "best_match",
    page: int = Query(default=1, ge=1),
    user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """FR-20: approved listings only; keyword, filters, sort and pages of 10."""
    stmt = (
        select(Opportunity)
        .join(User, Opportunity.employer_id == User.id)
        .join(EmployerProfile, EmployerProfile.user_id == User.id)
        .where(Opportunity.status == ListingStatus.approved)
        .options(*L.LISTING_OPTIONS)
    )
    if q.strip():
        like = like_pattern(q.strip())
        stmt = stmt.where(
            or_(
                Opportunity.title.ilike(like, escape="\\"),
                EmployerProfile.company_name.ilike(like, escape="\\"),
                Opportunity.skills.any(OpportunitySkill.skill.has(Skill.name.ilike(like, escape="\\"))),
            )
        )
    if type:
        stmt = stmt.where(Opportunity.type == type)
    if location.strip():
        stmt = stmt.where(Opportunity.location.ilike(like_pattern(location.strip()), escape="\\"))
    if skill_id is not None:
        stmt = stmt.where(Opportunity.skills.any(OpportunitySkill.skill_id == skill_id))

    found = db.scalars(stmt).unique().all()
    skill_ids = L.student_skill_ids(db, user.id)
    cards = [L.card_out(o, skill_ids) for o in found]

    if sort == "best_match":
        cards.sort(key=lambda c: (-c.match.score, c.deadline, c.id))
    elif sort == "newest":
        order = {o.id: o.created_at for o in found}
        cards.sort(key=lambda c: order[c.id], reverse=True)
    else:  # closest deadline
        cards.sort(key=lambda c: (c.deadline, c.id))

    total = len(cards)
    start = (page - 1) * PAGE_SIZE
    return OpportunityPage(
        items=cards[start : start + PAGE_SIZE],
        page=page,
        page_size=PAGE_SIZE,
        total=total,
        total_pages=max(1, math.ceil(total / PAGE_SIZE)),
    )


# ---------- employer: own listings (declared before /{id} so "mine" is not read as an id) ----------
@router.get("/mine", response_model=list[MyListingOut])
def my_listings(user: User = Depends(require_employer), db: Session = Depends(get_db)):
    """FR-15."""
    rows = db.scalars(
        select(Opportunity).where(Opportunity.employer_id == user.id).order_by(Opportunity.created_at.desc())
    ).all()
    counts = dict(
        db.execute(
            select(Application.opportunity_id, func.count())
            .join(Opportunity, Opportunity.id == Application.opportunity_id)
            .where(Opportunity.employer_id == user.id)
            .group_by(Application.opportunity_id)
        ).all()
    )
    return [
        MyListingOut(
            id=o.id,
            title=o.title,
            type=o.type,
            deadline=o.deadline,
            status=o.status,
            removal_reason=o.removal_reason,
            applicant_count=counts.get(o.id, 0),
        )
        for o in rows
    ]


@router.get("/mine/{opportunity_id}", response_model=AdminListingOut)
def my_listing(opportunity_id: int, user: User = Depends(require_employer), db: Session = Depends(get_db)):
    """The employer's own listing in full (used by the edit form)."""
    opp = L.get_owned_listing(db, opportunity_id, user)
    return AdminListingOut(
        id=opp.id,
        title=opp.title,
        company_name=L.company_name(opp),
        type=opp.type,
        location=opp.location,
        duration=opp.duration,
        deadline=opp.deadline,
        positions=opp.positions,
        description=opp.description,
        status=opp.status,
        removal_reason=opp.removal_reason,
        created_at=opp.created_at,
        reviewed_at=opp.reviewed_at,
        skills=L.skills_out(opp),
    )


def _check_skills_exist(db: Session, ids: list[int]) -> None:
    found = set(db.scalars(select(Skill.id).where(Skill.id.in_(ids))))
    unknown = sorted(set(ids) - found)
    if unknown:
        raise HTTPException(400, f"Unknown skill id(s): {unknown}")


@router.post("", response_model=MyListingOut, status_code=201)
def create_listing(body: OpportunityIn, user: User = Depends(require_employer), db: Session = Depends(get_db)):
    """FR-12: saved as Pending approval, invisible to students until an administrator approves."""
    _check_skills_exist(db, [s.skill_id for s in body.skills])
    opp = Opportunity(
        employer_id=user.id,
        title=body.title,
        type=body.type,
        description=body.description,
        location=body.location,
        duration=body.duration,
        deadline=body.deadline,
        positions=body.positions,
        status=ListingStatus.pending_approval,
        skills=[OpportunitySkill(skill_id=s.skill_id, weight=s.weight) for s in body.skills],
    )
    db.add(opp)
    db.commit()
    return MyListingOut(
        id=opp.id,
        title=opp.title,
        type=opp.type,
        deadline=opp.deadline,
        status=opp.status,
        removal_reason=None,
        applicant_count=0,
    )


@router.get("/{opportunity_id}", response_model=OpportunityDetailOut)
def details(opportunity_id: int, user: User = Depends(require_student), db: Session = Depends(get_db)):
    """FR-21 with the match from FR-22. Only Approved and Closed listings can be opened."""
    opp = L.load_listing(db, opportunity_id)
    if not L.visible_to_students(opp):
        raise HTTPException(404, "Listing not available")

    skill_ids = L.student_skill_ids(db, user.id)
    card = L.card_out(opp, skill_ids)
    has_applied = (
        db.scalar(
            select(Application.id).where(Application.student_id == user.id, Application.opportunity_id == opp.id)
        )
        is not None
    )

    reason = None
    if opp.status == ListingStatus.closed:
        reason = "This listing is closed"
    elif L.deadline_passed(opp):
        reason = "The application deadline has passed"
    elif has_applied:
        reason = "You have already applied"

    return OpportunityDetailOut(
        **card.model_dump(),
        description=opp.description,
        duration=opp.duration,
        status=opp.status,
        has_applied=has_applied,
        can_apply=reason is None,
        cannot_apply_reason=reason,
    )


# ---------- employer: edit, close, applicants ----------
@router.put("/{opportunity_id}", response_model=MyListingOut)
def edit_listing(
    opportunity_id: int,
    body: OpportunityIn,
    user: User = Depends(require_employer),
    db: Session = Depends(get_db),
):
    """FR-13: only while the listing is Pending approval."""
    opp = L.get_owned_listing(db, opportunity_id, user)
    if opp.status != ListingStatus.pending_approval:
        raise HTTPException(409, "Listing can no longer be edited")
    _check_skills_exist(db, [s.skill_id for s in body.skills])

    opp.title, opp.type, opp.description = body.title, body.type, body.description
    opp.location, opp.duration = body.location, body.duration
    opp.deadline, opp.positions = body.deadline, body.positions
    opp.skills.clear()
    db.flush()
    opp.skills.extend(OpportunitySkill(skill_id=s.skill_id, weight=s.weight) for s in body.skills)
    db.commit()
    return MyListingOut(
        id=opp.id,
        title=opp.title,
        type=opp.type,
        deadline=opp.deadline,
        status=opp.status,
        removal_reason=opp.removal_reason,
        applicant_count=0,
    )


@router.post("/{opportunity_id}/close", response_model=MyListingOut)
def close_listing(opportunity_id: int, user: User = Depends(require_employer), db: Session = Depends(get_db)):
    """FR-14: only an Approved listing can be closed. Existing applications stay visible."""
    opp = L.get_owned_listing(db, opportunity_id, user)
    if opp.status != ListingStatus.approved:
        raise HTTPException(409, "Only an approved listing can be closed")
    opp.status = ListingStatus.closed
    db.commit()
    count = db.scalar(select(func.count()).select_from(Application).where(Application.opportunity_id == opp.id))
    return MyListingOut(
        id=opp.id,
        title=opp.title,
        type=opp.type,
        deadline=opp.deadline,
        status=opp.status,
        removal_reason=opp.removal_reason,
        applicant_count=count or 0,
    )


@router.get("/{opportunity_id}/applications", response_model=list[ApplicantOut])
def applicants(opportunity_id: int, user: User = Depends(require_employer), db: Session = Depends(get_db)):
    """FR-25: applicants with match score and missing skills (uses UC-12 for each)."""
    opp = L.get_owned_listing(db, opportunity_id, user)
    required = L.required_skills(opp)

    apps = db.scalars(
        select(Application)
        .where(Application.opportunity_id == opp.id)
        .options(joinedload(Application.student).joinedload(User.student_profile))
        .order_by(Application.created_at)
    ).all()

    student_ids = [a.student_id for a in apps]
    skills_by_student: dict[int, list[tuple[int, str]]] = {sid: [] for sid in student_ids}
    if student_ids:
        for sid, skill_id, name in db.execute(
            select(StudentSkill.student_id, Skill.id, Skill.name)
            .join(Skill, Skill.id == StudentSkill.skill_id)
            .where(StudentSkill.student_id.in_(student_ids))
            .order_by(Skill.name)
        ):
            skills_by_student[sid].append((skill_id, name))

    out = []
    for a in apps:
        owned = skills_by_student[a.student_id]
        result = compute_match({sid for sid, _ in owned}, required)
        p = a.student.student_profile
        out.append(
            ApplicantOut(
                application_id=a.id,
                student_id=a.student_id,
                full_name=a.student.full_name,
                university=p.university if p else None,
                major=p.major if p else None,
                interests=p.interests if p else None,
                skills=[n for _, n in owned],
                match=L.match_out(result),
                status=a.status,
                created_at=a.created_at,
            )
        )
    return out
