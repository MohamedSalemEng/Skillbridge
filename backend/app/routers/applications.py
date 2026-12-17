"""Applying and tracking (UC-13, UC-14, UC-21; FR-23, FR-24, FR-26)."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from ..db import get_db
from ..deps import require_employer, require_student
from ..enums import ApplicationStatus, ListingStatus
from ..models import Application, Opportunity, Review, User
from ..schemas import ApplicationIn, ApplicationOut, ApplicationStatusIn
from ..services import listings as L
from ..services import reviews as R
from ..services.notify import notify
from .interviews import cancel_open_interviews

router = APIRouter(prefix="/applications", tags=["Applications"])

STATUS_TEXT = {
    ApplicationStatus.pending: "Pending",
    ApplicationStatus.under_review: "Under review",
    ApplicationStatus.shortlisted: "Shortlisted",
    ApplicationStatus.accepted: "Accepted",
    ApplicationStatus.rejected: "Not selected",
}


def _out(a: Application, opp: Opportunity, my_rating: int | None = None) -> ApplicationOut:
    state, first_day = R.state(a, my_rating is not None)
    return ApplicationOut(
        id=a.id,
        opportunity_id=opp.id,
        title=opp.title,
        company_name=L.company_name(opp),
        type=opp.type,
        status=a.status,
        created_at=a.created_at,
        review_state=state,
        review_opens_on=first_day,
        my_rating=my_rating,
    )


@router.post("", response_model=ApplicationOut, status_code=201)
def apply(body: ApplicationIn, user: User = Depends(require_student), db: Session = Depends(get_db)):
    """FR-23: the listing must be Approved, open and before its deadline, and not applied to before."""
    opp = L.load_listing(db, body.opportunity_id)
    if opp is None or opp.status in (ListingStatus.pending_approval, ListingStatus.removed):
        raise HTTPException(404, "Listing not available")
    if opp.status == ListingStatus.closed:
        raise HTTPException(400, "This listing is closed")
    if L.deadline_passed(opp):
        raise HTTPException(400, "The application deadline has passed")

    already = db.scalar(
        select(Application.id).where(Application.student_id == user.id, Application.opportunity_id == opp.id)
    )
    if already is not None:
        raise HTTPException(409, "Already applied")

    application = Application(student_id=user.id, opportunity_id=opp.id, status=ApplicationStatus.pending)
    db.add(application)
    try:
        db.commit()
    except IntegrityError:  # double click / two tabs: the unique constraint is the last line of defence
        db.rollback()
        raise HTTPException(409, "Already applied")
    return _out(application, opp)


@router.get("/me", response_model=list[ApplicationOut])
def my_applications(
    status: ApplicationStatus | None = None,
    user: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """FR-24."""
    stmt = (
        select(Application)
        .where(Application.student_id == user.id)
        .options(joinedload(Application.opportunity).options(*L.LISTING_OPTIONS))
        .order_by(Application.created_at.desc())
    )
    if status:
        stmt = stmt.where(Application.status == status)
    apps = db.scalars(stmt).unique().all()
    ratings = dict(
        db.execute(
            select(Review.application_id, Review.rating).where(Review.application_id.in_([a.id for a in apps]))
        ).all()
    ) if apps else {}
    return [_out(a, a.opportunity, ratings.get(a.id)) for a in apps]


@router.patch("/{application_id}/status", response_model=ApplicationOut)
def update_status(
    application_id: int,
    body: ApplicationStatusIn,
    user: User = Depends(require_employer),
    db: Session = Depends(get_db),
):
    """FR-26: the employer decides; the system never changes a status by itself."""
    application = db.scalar(
        select(Application)
        .where(Application.id == application_id)
        .options(joinedload(Application.opportunity).options(*L.LISTING_OPTIONS))
    )
    if application is None:
        raise HTTPException(404, "Application not found")
    if application.opportunity.employer_id != user.id:
        raise HTTPException(403, "This application belongs to another employer's listing")
    if body.status == ApplicationStatus.accepted and application.status != ApplicationStatus.accepted:
        application.accepted_at = datetime.now(timezone.utc)  # the review window starts here (FR-30)
    elif body.status != ApplicationStatus.accepted:
        application.accepted_at = None
    changed = application.status != body.status
    application.status = body.status
    if changed:
        opp = application.opportunity
        if body.status in (ApplicationStatus.accepted, ApplicationStatus.rejected):
            cancel_open_interviews(db, application, f"Application {body.status.value}")
        notify(
            db, application.student_id,
            f"{L.company_name(opp)} updated your application for {opp.title}: {STATUS_TEXT[body.status]}.",
            "/student/applications",
        )
    db.commit()
    return _out(application, application.opportunity)
