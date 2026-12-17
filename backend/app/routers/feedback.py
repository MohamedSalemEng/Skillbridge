"""Performance feedback on students after a placement (FR-44, FR-45, UC-43, UC-44).

The employer rates an accepted student once the placement has ended (acceptance date plus the listing's
duration). The feedback is private: only the employer and the student see it, until the student chooses to
show it on their portfolio and to other employers they apply to.
"""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from ..db import get_db
from ..deps import require_employer, require_student
from ..enums import ApplicationStatus
from ..models import Application, Opportunity, PerformanceFeedback, User
from ..schemas import FeedbackIn, FeedbackOut, FeedbackVisibilityIn, PlacementOut
from ..services import listings as L
from ..services.notify import notify
from ..services.reviews import placement_ends_on

router = APIRouter(prefix="/feedback", tags=["Performance feedback"])

_APP = (joinedload(Application.opportunity).options(*L.LISTING_OPTIONS), joinedload(Application.student))


def out(f: PerformanceFeedback) -> FeedbackOut:
    a = f.application
    return FeedbackOut(
        id=f.id, application_id=a.id, opportunity_title=a.opportunity.title,
        company_name=L.company_name(a.opportunity), student_name=a.student.full_name,
        rating=f.rating, technical=f.technical, communication=f.communication, teamwork=f.teamwork,
        reliability=f.reliability, strengths=f.strengths, improvements=f.improvements,
        would_rehire=f.would_rehire, visible=f.visible, created_at=f.created_at,
    )


def _with_app(stmt):
    return stmt.options(joinedload(PerformanceFeedback.application).options(*_APP))


@router.get("/placements", response_model=list[PlacementOut])
def placements(user: User = Depends(require_employer), db: Session = Depends(get_db)):
    """Accepted students on the employer's listings: open for feedback first, then waiting, then done."""
    apps = db.scalars(
        select(Application)
        .join(Opportunity, Opportunity.id == Application.opportunity_id)
        .where(Opportunity.employer_id == user.id, Application.status == ApplicationStatus.accepted)
        .options(*_APP)
    ).unique().all()
    given = {
        f.application_id: f
        for f in db.scalars(_with_app(select(PerformanceFeedback).where(PerformanceFeedback.employer_id == user.id))).unique()
    }
    today = date.today()
    rows = []
    for a in apps:
        ends = placement_ends_on(a)
        f = given.get(a.id)
        state = "done" if f else ("open" if ends and ends <= today else "waiting")
        rows.append(PlacementOut(
            application_id=a.id, student_name=a.student.full_name, opportunity_title=a.opportunity.title,
            type=a.opportunity.type, accepted_at=a.accepted_at, ends_on=ends, state=state,
            feedback=out(f) if f else None,
        ))
    order = {"open": 0, "waiting": 1, "done": 2}
    rows.sort(key=lambda r: (order[r.state], r.ends_on or date.max, r.student_name))
    return rows


@router.post("", response_model=FeedbackOut, status_code=201)
def give_feedback(body: FeedbackIn, user: User = Depends(require_employer), db: Session = Depends(get_db)):
    """FR-44: only for the employer's own accepted students, once the placement has ended, and only once."""
    a = db.scalar(select(Application).where(Application.id == body.application_id).options(*_APP))
    if a is None or a.opportunity.employer_id != user.id:
        raise HTTPException(404, "Placement not found")
    ends = placement_ends_on(a)
    if ends is None:
        raise HTTPException(409, "Feedback can only be given for an accepted student")
    if date.today() < ends:
        raise HTTPException(409, f"Feedback opens when the placement ends, on {ends.isoformat()}")
    if db.scalar(select(PerformanceFeedback.id).where(PerformanceFeedback.application_id == a.id)) is not None:
        raise HTTPException(409, "Feedback was already given for this placement")

    f = PerformanceFeedback(employer_id=user.id, student_id=a.student_id, visible=False, **body.model_dump())
    f.application = a
    db.add(f)
    notify(db, a.student_id, f"{L.company_name(a.opportunity)} left feedback on your work in {a.opportunity.title}.", "/student/cv#feedback")
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Feedback was already given for this placement")
    return out(f)


@router.get("/me", response_model=list[FeedbackOut])
def my_feedback(user: User = Depends(require_student), db: Session = Depends(get_db)):
    rows = db.scalars(
        _with_app(select(PerformanceFeedback).where(PerformanceFeedback.student_id == user.id))
        .order_by(PerformanceFeedback.created_at.desc())
    ).unique().all()
    return [out(f) for f in rows]


@router.patch("/{feedback_id}/visibility", response_model=FeedbackOut)
def set_visibility(feedback_id: int, body: FeedbackVisibilityIn, user: User = Depends(require_student), db: Session = Depends(get_db)):
    """FR-45: the student decides whether the feedback is shown."""
    f = db.scalar(_with_app(select(PerformanceFeedback).where(PerformanceFeedback.id == feedback_id)))
    if f is None or f.student_id != user.id:
        raise HTTPException(404, "Feedback not found")
    f.visible = body.visible
    db.commit()
    return out(f)


def visible_feedback(db: Session, student_ids: list[int]) -> dict[int, list[PerformanceFeedback]]:
    """Feedback each student chose to show, newest first."""
    result: dict[int, list[PerformanceFeedback]] = {sid: [] for sid in student_ids}
    if not student_ids:
        return result
    for f in db.scalars(
        _with_app(select(PerformanceFeedback).where(
            PerformanceFeedback.student_id.in_(student_ids), PerformanceFeedback.visible.is_(True)
        )).order_by(PerformanceFeedback.created_at.desc())
    ).unique():
        result[f.student_id].append(f)
    return result
