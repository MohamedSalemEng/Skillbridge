"""Listing moderation (UC-24, UC-25, UC-26; FR-16 to FR-18)."""
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import require_admin
from ..enums import ListingStatus
from ..models import Opportunity
from ..schemas import AdminActionIn, AdminListingOut
from ..services import listings as L

router = APIRouter(prefix="/admin", tags=["Administration"], dependencies=[Depends(require_admin)])


def _out(opp: Opportunity) -> AdminListingOut:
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


@router.get("/listings", response_model=list[AdminListingOut])
def list_listings(
    status: Literal["pending_approval", "approved", "removed"] = "pending_approval",
    db: Session = Depends(get_db),
):
    """FR-16: listings by status. Pending: oldest first (first come, first reviewed).
    Approved and removed: most recent decision first."""
    if status == "pending_approval":
        order = (Opportunity.created_at, Opportunity.id)
    else:
        order = (Opportunity.reviewed_at.desc().nulls_last(), Opportunity.created_at.desc(), Opportunity.id.desc())
    rows = (
        db.scalars(
            select(Opportunity)
            .where(Opportunity.status == ListingStatus(status))
            .options(*L.LISTING_OPTIONS)
            .order_by(*order)
        )
        .unique()
        .all()
    )
    return [_out(o) for o in rows]


@router.get("/listings/{opportunity_id}", response_model=AdminListingOut)
def preview(opportunity_id: int, db: Session = Depends(get_db)):
    opp = L.load_listing(db, opportunity_id)
    if opp is None:
        raise HTTPException(404, "Listing not found")
    return _out(opp)


@router.patch("/listings/{opportunity_id}", response_model=AdminListingOut)
def decide(opportunity_id: int, body: AdminActionIn, db: Session = Depends(get_db)):
    """FR-17 (approve) and FR-18 (remove, with a required reason)."""
    opp = L.load_listing(db, opportunity_id)
    if opp is None:
        raise HTTPException(404, "Listing not found")

    if body.action == "approve":
        if opp.status != ListingStatus.pending_approval:
            raise HTTPException(409, "Listing is no longer pending approval")
        opp.status = ListingStatus.approved
        opp.removal_reason = None
        opp.reviewed_at = datetime.now(timezone.utc)
    else:
        reason = (body.reason or "").strip()
        if not 1 <= len(reason) <= 500:
            raise HTTPException(400, "A removal reason of 1 to 500 characters is required")
        if opp.status not in (ListingStatus.pending_approval, ListingStatus.approved):
            raise HTTPException(409, "Only a pending or approved listing can be removed")
        opp.status = ListingStatus.removed
        opp.removal_reason = reason
        opp.reviewed_at = datetime.now(timezone.utc)

    db.commit()
    return _out(opp)
