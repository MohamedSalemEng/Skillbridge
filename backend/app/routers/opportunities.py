"""Opportunities: browse, details, post, edit, close, applicants
(UC-10, UC-11, UC-16 to UC-20; FR-12 to FR-15, FR-20, FR-21, FR-25)."""
import math
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from ..db import get_db
from ..deps import require_employer, require_student
from ..enums import ListingStatus, OpportunityType
from ..models import (
    Application,
    Certificate,
    EmployerProfile,
    Experience,
    Interview,
    PortfolioProject,
    UploadedCv,
    Opportunity,
    OpportunitySkill,
    Skill,
    StudentSkill,
    User,
)
from ..enums import ACTIVE_INTERVIEW, ApplicationStatus
from ..schemas import (
    AdminListingOut,
    ApplicantOut,
    CandidateOut,
    CompareFeedbackOut,
    CompareItemOut,
    CompareOut,
    CompareSkillOut,
    FeedbackSummaryOut,
    InterviewBriefOut,
    StudentSkillOut,
    MyListingOut,
    OpportunityDetailOut,
    OpportunityIn,
    OpportunityPage,
)
from ..services import listings as L
from ..services.matching import compute_match
from .skills import like_pattern

from .feedback import visible_feedback
from .reviews import company_summary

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
    """FR-20: approved listings still open for applications; keyword, filters, sort and pages of 10."""
    stmt = (
        select(Opportunity)
        .join(User, Opportunity.employer_id == User.id)
        .join(EmployerProfile, EmployerProfile.user_id == User.id)
        .where(Opportunity.status == ListingStatus.approved, Opportunity.deadline >= date.today())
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
        skills=[OpportunitySkill(skill_id=s.skill_id, weight=s.weight, min_level=s.min_level) for s in body.skills],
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
    """FR-21 with the match from FR-22. Open listings can be opened by any student; a Closed listing or one
    past its deadline only by a student who applied to it, so they can still see what they applied for."""
    opp = L.load_listing(db, opportunity_id)
    if not L.visible_to_students(opp):
        raise HTTPException(404, "Listing not available")
    has_applied = (
        db.scalar(
            select(Application.id).where(Application.student_id == user.id, Application.opportunity_id == opp.id)
        )
        is not None
    )
    if not has_applied and (opp.status == ListingStatus.closed or L.deadline_passed(opp)):
        raise HTTPException(404, "Listing not available")

    skill_ids = L.student_skill_ids(db, user.id)
    card = L.card_out(opp, skill_ids)

    rating, review_count = company_summary(db, opp.employer_id)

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
        employer_id=opp.employer_id,
        company_rating=rating,
        company_review_count=review_count,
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
    opp.skills.extend(OpportunitySkill(skill_id=s.skill_id, weight=s.weight, min_level=s.min_level) for s in body.skills)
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


def _count_by_student(db: Session, model, student_ids: list[int]) -> dict[int, int]:
    rows = db.execute(
        select(model.student_id, func.count()).where(model.student_id.in_(student_ids)).group_by(model.student_id)
    )
    return dict(rows.all())


def _latest_interviews(db: Session, app_ids: list[int]) -> dict[int, Interview]:
    """Per application: the open interview if there is one, otherwise the most recent."""
    best: dict[int, Interview] = {}
    for i in db.scalars(select(Interview).where(Interview.application_id.in_(app_ids)).order_by(Interview.id)):
        cur = best.get(i.application_id)
        if cur is None or i.status in ACTIVE_INTERVIEW or cur.status not in ACTIVE_INTERVIEW:
            best[i.application_id] = i
    return best


def _brief(i: Interview | None) -> InterviewBriefOut | None:
    return InterviewBriefOut(id=i.id, status=i.status, scheduled_at=i.scheduled_at) if i else None


def _parse_skill_filters(values: list[str]) -> list[tuple[int, int]]:
    """'12' or '12:3' (skill 12 at level 3 or above)."""
    out = []
    for v in values:
        sid, _, lvl = v.partition(":")
        try:
            skill_id, level = int(sid), int(lvl or 1)
        except ValueError:
            raise HTTPException(400, f"Invalid skill filter '{v}'")
        if not 1 <= level <= 4:
            raise HTTPException(400, "Skill level must be between 1 and 4")
        out.append((skill_id, level))
    return out


@router.get("/{opportunity_id}/applications", response_model=list[ApplicantOut])
def applicants(
    opportunity_id: int,
    skill: list[str] = Query(default=[], description="Required skill, as id or id:min_level; repeat for several"),
    min_score: int | None = Query(default=None, ge=0, le=100),
    university: str | None = Query(default=None, max_length=150),
    grad_from: int | None = None,
    grad_to: int | None = None,
    min_projects: int | None = Query(default=None, ge=0),
    has_experience: bool | None = None,
    status: ApplicationStatus | None = None,
    sort: Literal["score", "recent", "name", "graduation"] = "score",
    user: User = Depends(require_employer),
    db: Session = Depends(get_db),
):
    """FR-25 with FR-39: applicants with match score, filtered by skills and proficiency, university,
    graduation year, portfolio projects, experience, compatibility score and status."""
    opp = L.get_owned_listing(db, opportunity_id, user)
    required = L.required_skills(opp)
    skill_filters = _parse_skill_filters(skill)

    apps = db.scalars(
        select(Application)
        .where(Application.opportunity_id == opp.id)
        .options(joinedload(Application.student).joinedload(User.student_profile))
        .order_by(Application.created_at)
    ).all()
    if not apps:
        return []

    student_ids = [a.student_id for a in apps]
    skills_by_student: dict[int, list[tuple[int, str, int]]] = {sid: [] for sid in student_ids}
    for sid, skill_id, name, level in db.execute(
        select(StudentSkill.student_id, Skill.id, Skill.name, StudentSkill.level)
        .join(Skill, Skill.id == StudentSkill.skill_id)
        .where(StudentSkill.student_id.in_(student_ids))
        .order_by(StudentSkill.level.desc(), Skill.name)
    ):
        skills_by_student[sid].append((skill_id, name, level))
    projects = _count_by_student(db, PortfolioProject, student_ids)
    experience = _count_by_student(db, Experience, student_ids)
    certificates = _count_by_student(db, Certificate, student_ids)
    feedback = visible_feedback(db, student_ids)
    interviews = _latest_interviews(db, [a.id for a in apps])
    with_cv = set(db.scalars(select(UploadedCv.student_id).where(UploadedCv.student_id.in_(student_ids))))

    out = []
    uni = (university or "").strip().lower()
    for a in apps:
        owned = skills_by_student[a.student_id]
        levels = {sid: level for sid, _, level in owned}
        result = compute_match(levels, required)
        p = a.student.student_profile
        grad = p.graduation_year if p else None

        if status and a.status != status:
            continue
        if min_score is not None and result.score < min_score:
            continue
        if any(levels.get(sid, 0) < lvl for sid, lvl in skill_filters):
            continue
        if uni and uni not in ((p.university or "").lower() if p else ""):
            continue
        if grad_from is not None and (grad is None or grad < grad_from):
            continue
        if grad_to is not None and (grad is None or grad > grad_to):
            continue
        if min_projects is not None and projects.get(a.student_id, 0) < min_projects:
            continue
        if has_experience is not None and (experience.get(a.student_id, 0) > 0) != has_experience:
            continue

        fb = feedback[a.student_id]
        out.append(
            ApplicantOut(
                application_id=a.id,
                student_id=a.student_id,
                full_name=a.student.full_name,
                university=p.university if p else None,
                major=p.major if p else None,
                graduation_year=grad,
                interests=p.interests if p else None,
                skills=[n for _, n, _ in owned],
                skill_levels=[StudentSkillOut(id=sid, name=n, level=lv) for sid, n, lv in owned],
                project_count=projects.get(a.student_id, 0),
                experience_count=experience.get(a.student_id, 0),
                certificate_count=certificates.get(a.student_id, 0),
                portfolio_slug=p.portfolio_slug if p and p.portfolio_public else None,
                has_cv=a.student_id in with_cv,
                feedback=FeedbackSummaryOut(
                    average=round(sum(f.rating for f in fb) / len(fb), 1), count=len(fb),
                    would_rehire=sum(f.would_rehire for f in fb),
                ) if fb else None,
                interview=_brief(interviews.get(a.id)),
                match=L.match_out(result),
                status=a.status,
                created_at=a.created_at,
            )
        )

    keys = {
        "score": lambda r: (-r.match.score, r.created_at),
        "recent": lambda r: (-r.created_at.timestamp(),),
        "name": lambda r: (r.full_name.lower(),),
        "graduation": lambda r: (r.graduation_year is None, r.graduation_year or 0, -r.match.score),
    }
    out.sort(key=keys[sort])
    return out


@router.get("/{opportunity_id}/compare", response_model=CompareOut)
def compare(
    opportunity_id: int,
    ids: list[int] = Query(description="Two to four application ids on this listing"),
    user: User = Depends(require_employer),
    db: Session = Depends(get_db),
):
    """FR-40: two to four applicants side by side against the listing's required skills."""
    opp = L.get_owned_listing(db, opportunity_id, user)
    ids = list(dict.fromkeys(ids))
    if not 2 <= len(ids) <= 4:
        raise HTTPException(400, "Choose between 2 and 4 applicants to compare")
    apps = db.scalars(
        select(Application)
        .where(Application.id.in_(ids), Application.opportunity_id == opp.id)
        .options(joinedload(Application.student).joinedload(User.student_profile))
    ).all()
    if len(apps) != len(ids):
        raise HTTPException(404, "Every compared applicant must have applied to this listing")
    apps.sort(key=lambda a: ids.index(a.id))

    required = L.required_skills(opp)
    required_ids = {r.skill_id for r in required}
    student_ids = [a.student_id for a in apps]
    feedback = visible_feedback(db, student_ids)
    interviews = _latest_interviews(db, ids)

    def items(model, order, fmt):
        rows: dict[int, list[CompareItemOut]] = {sid: [] for sid in student_ids}
        for x in db.scalars(select(model).where(model.student_id.in_(student_ids)).order_by(*order)):
            rows[x.student_id].append(fmt(x))
        return rows

    def period(start, end):
        if start is None:
            return None
        return f"{start:%b %Y} to {end:%b %Y}" if end else f"Since {start:%b %Y}"

    projects = items(PortfolioProject, (PortfolioProject.end_date.desc().nulls_first(), PortfolioProject.id.desc()),
                     lambda x: CompareItemOut(title=x.title, detail=x.skills_used))
    experience = items(Experience, (Experience.start_date.desc(),),
                       lambda x: CompareItemOut(title=f"{x.role}, {x.organization}", detail=period(x.start_date, x.end_date)))
    certificates = items(Certificate, (Certificate.issued_on.desc().nulls_last(),),
                         lambda x: CompareItemOut(title=x.name, detail=x.issuer))

    candidates = []
    for a in apps:
        owned = db.execute(
            select(Skill.id, Skill.name, StudentSkill.level).join(StudentSkill, StudentSkill.skill_id == Skill.id)
            .where(StudentSkill.student_id == a.student_id).order_by(StudentSkill.level.desc(), Skill.name)
        ).all()
        levels = {sid: lv for sid, _, lv in owned}
        p = a.student.student_profile
        candidates.append(CandidateOut(
            application_id=a.id,
            full_name=a.student.full_name,
            university=p.university if p else None,
            major=p.major if p else None,
            graduation_year=p.graduation_year if p else None,
            status=a.status,
            match=L.match_out(compute_match(levels, required)),
            levels={r.skill_id: levels.get(r.skill_id) for r in required},
            other_skills=[n for sid, n, _ in owned if sid not in required_ids],
            projects=projects[a.student_id],
            experience=experience[a.student_id],
            certificates=certificates[a.student_id],
            feedback=[
                CompareFeedbackOut(company_name=L.company_name(f.application.opportunity), rating=f.rating,
                                   would_rehire=f.would_rehire, strengths=f.strengths)
                for f in feedback[a.student_id]
            ],
            interview=_brief(interviews.get(a.id)),
        ))
    return CompareOut(
        required=[CompareSkillOut(skill_id=r.skill_id, name=r.name, weight=r.weight, min_level=r.min_level) for r in required],
        candidates=candidates,
    )
