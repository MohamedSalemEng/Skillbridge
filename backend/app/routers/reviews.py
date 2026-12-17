"""Workplace reviews (UC-29; FR-30)."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from ..db import get_db
from ..deps import get_current_user, require_employer, require_student
from ..enums import OpportunityType, Role
from ..models import Application, EmployerProfile, Opportunity, Review, User
from ..schemas import CompanyReviewsOut, ReviewIn, ReviewOut
from ..services import reviews as R

router = APIRouter(prefix="/reviews", tags=["Reviews"])


def _review_out(r: Review) -> ReviewOut:
    opp = r.application.opportunity
    return ReviewOut(
        id=r.id,
        rating=r.rating,
        would_recommend=r.would_recommend,
        comment=r.comment,
        # Reviews are anonymous to everyone; the label only says the reviewer really worked there.
        reviewer="Verified intern" if opp.type == OpportunityType.internship else "Verified project member",
        opportunity_title=opp.title,
        created_at=r.created_at,
    )


def company_summary(db: Session, employer_id: int) -> tuple[float | None, int]:
    avg, count = db.execute(
        select(func.avg(Review.rating), func.count(Review.id)).where(Review.employer_id == employer_id)
    ).one()
    return (round(float(avg), 1) if avg is not None else None), count


@router.post("", response_model=ReviewOut, status_code=201)
def write_review(body: ReviewIn, user: User = Depends(require_student), db: Session = Depends(get_db)):
    """FR-30: one review per accepted application, once the review window has opened."""
    application = db.scalar(
        select(Application)
        .where(Application.id == body.application_id)
        .options(joinedload(Application.opportunity))
    )
    if application is None:
        raise HTTPException(404, "Application not found")
    if application.student_id != user.id:
        raise HTTPException(403, "You can only review your own placements")
    existing = db.scalar(select(Review.id).where(Review.application_id == application.id))
    state, first_day = R.state(application, existing is not None)
    if state == "done":
        raise HTTPException(409, "You have already reviewed this placement")
    if state == "not_applicable":
        raise HTTPException(409, "Only an accepted placement can be reviewed")
    if state == "waiting":
        raise HTTPException(409, f"You can review this placement from {first_day.isoformat()}")

    review = Review(
        application_id=application.id,
        employer_id=application.opportunity.employer_id,
        rating=body.rating,
        would_recommend=body.would_recommend,
        comment=body.comment,
    )
    db.add(review)
    try:
        db.commit()
    except IntegrityError:  # two submissions at the same moment: the unique constraint decides
        db.rollback()
        raise HTTPException(409, "You have already reviewed this placement")
    db.refresh(review)
    return _review_out(review)


@router.get("/my-company", response_model=CompanyReviewsOut)
def my_company_reviews(user: User = Depends(require_employer), db: Session = Depends(get_db)):
    """The employer reads the reviews of their own company."""
    return _company(db, user.id)


@router.get("/company/{employer_id}", response_model=CompanyReviewsOut)
def company_reviews(employer_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Any signed-in user can read a company's reviews; newest first."""
    return _company(db, employer_id)


def _company(db: Session, employer_id: int) -> CompanyReviewsOut:
    profile = db.get(EmployerProfile, employer_id)
    if profile is None:
        raise HTTPException(404, "Company not found")
    rows = db.scalars(
        select(Review)
        .where(Review.employer_id == employer_id)
        .options(joinedload(Review.application).joinedload(Application.opportunity))
        .order_by(Review.created_at.desc(), Review.id.desc())
    ).all()
    average, count = company_summary(db, employer_id)
    recommend = round(100 * sum(r.would_recommend for r in rows) / count) if count else None
    return CompanyReviewsOut(
        employer_id=employer_id,
        company_name=profile.company_name,
        average=average,
        count=count,
        recommend_percent=recommend,
        reviews=[_review_out(r) for r in rows],
    )
