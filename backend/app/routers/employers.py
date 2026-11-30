"""Company profile and employer dashboard (UC-15, UC-23; FR-11, FR-29)."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import require_employer
from ..enums import ApplicationStatus, ListingStatus
from ..models import Application, Opportunity, User
from ..schemas import EmployerProfileIn, EmployerProfileOut

router = APIRouter(prefix="/employers", tags=["Employer"])


@router.get("/me", response_model=EmployerProfileOut)
def get_profile(user: User = Depends(require_employer)):
    return user.employer_profile


@router.put("/me", response_model=EmployerProfileOut)
def update_profile(body: EmployerProfileIn, user: User = Depends(require_employer), db: Session = Depends(get_db)):
    """FR-11."""
    p = user.employer_profile
    p.company_name = body.company_name
    p.industry = body.industry or None
    p.size = body.size or None
    p.website = body.website
    p.location = body.location or None
    p.description = body.description or None
    db.commit()
    return p


class ListingRow(BaseModel):
    id: int
    title: str
    status: ListingStatus
    applicants: int


class EmployerDashboardOut(BaseModel):
    active_listings: int
    total_applicants: int
    applicants_by_status: dict[str, int]
    listings: list[ListingRow]


@router.get("/me/dashboard", response_model=EmployerDashboardOut)
def dashboard(user: User = Depends(require_employer), db: Session = Depends(get_db)):
    """FR-29: active listings, applicant counts and applicants per status."""
    opps = db.scalars(
        select(Opportunity).where(Opportunity.employer_id == user.id).order_by(Opportunity.created_at.desc())
    ).all()
    per_listing = dict(
        db.execute(
            select(Application.opportunity_id, func.count())
            .join(Opportunity, Opportunity.id == Application.opportunity_id)
            .where(Opportunity.employer_id == user.id)
            .group_by(Application.opportunity_id)
        ).all()
    )
    by_status = {s.value: 0 for s in ApplicationStatus}
    for status, n in db.execute(
        select(Application.status, func.count())
        .join(Opportunity, Opportunity.id == Application.opportunity_id)
        .where(Opportunity.employer_id == user.id)
        .group_by(Application.status)
    ):
        by_status[status.value] = n

    return EmployerDashboardOut(
        active_listings=sum(1 for o in opps if o.status == ListingStatus.approved),
        total_applicants=sum(by_status.values()),
        applicants_by_status=by_status,
        listings=[ListingRow(id=o.id, title=o.title, status=o.status, applicants=per_listing.get(o.id, 0)) for o in opps],
    )
