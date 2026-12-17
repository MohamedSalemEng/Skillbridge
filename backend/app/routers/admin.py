"""Administration: listing moderation (UC-24 to UC-26; FR-16 to FR-18), user accounts and platform
statistics (UC-27, UC-28; FR-19)."""
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from ..db import get_db
from ..deps import require_admin
from ..enums import ApplicationStatus, InterviewStatus, ListingStatus, Role
from ..models import Application, EmployerProfile, Interview, Opportunity, User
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


# ---------- UC-27 Manage User Accounts ----------
class AdminUserOut(BaseModel):
    id: int
    full_name: str
    email: str
    role: Role
    company_name: str | None
    is_active: bool
    email_verified: bool
    created_at: datetime


class AdminUsersOut(BaseModel):
    total: int
    page: int
    pages: int
    items: list[AdminUserOut]


PAGE_SIZE = 20


def _user_out(u: User) -> AdminUserOut:
    return AdminUserOut(
        id=u.id, full_name=u.full_name, email=u.email, role=u.role,
        company_name=u.employer_profile.company_name if u.employer_profile else None,
        is_active=u.is_active, email_verified=u.email_verified_at is not None, created_at=u.created_at,
    )


@router.get("/users", response_model=AdminUsersOut)
def list_users(
    q: str | None = Query(default=None, max_length=100, description="Part of the name, email or company"),
    role: Literal["student", "employer", "admin"] | None = None,
    status: Literal["active", "suspended", "unverified"] | None = None,
    page: int = Query(default=1, ge=1),
    db: Session = Depends(get_db),
):
    """Steps 1 and 2: newest accounts first, 20 a page."""
    stmt = select(User).outerjoin(EmployerProfile, EmployerProfile.user_id == User.id)
    if q and q.strip():
        like = f"%{q.strip().lower()}%"
        stmt = stmt.where(or_(func.lower(User.full_name).like(like), User.email.like(like),
                              func.lower(EmployerProfile.company_name).like(like)))
    if role:
        stmt = stmt.where(User.role == Role(role))
    if status == "active":
        stmt = stmt.where(User.is_active.is_(True))
    elif status == "suspended":
        stmt = stmt.where(User.is_active.is_(False))
    elif status == "unverified":
        stmt = stmt.where(User.email_verified_at.is_(None))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.options(joinedload(User.employer_profile))
        .order_by(User.created_at.desc(), User.id.desc())
        .offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE)
    ).unique().all()
    return AdminUsersOut(total=total, page=page, pages=max(1, -(-total // PAGE_SIZE)), items=[_user_out(u) for u in rows])


def _target(db: Session, user_id: int, admin: User) -> User:
    u = db.get(User, user_id)
    if u is None:
        raise HTTPException(404, "User not found")  # flow 6a
    if u.id == admin.id or u.role == Role.admin:
        raise HTTPException(403, "Administrator accounts cannot be changed here")
    return u


@router.post("/users/{user_id}/suspend", response_model=AdminUserOut)
def suspend(user_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """A suspended user cannot log in (UC-02 flow 3b) and their open session stops working at once."""
    u = _target(db, user_id, admin)
    u.is_active = False
    db.commit()
    return _user_out(u)


@router.post("/users/{user_id}/reactivate", response_model=AdminUserOut)
def reactivate(user_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    u = _target(db, user_id, admin)
    u.is_active = True
    db.commit()
    return _user_out(u)


@router.delete("/users/{user_id}", status_code=204)
def delete_user(user_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Removes the account and everything that belongs to it (profile, listings, applications, reviews)."""
    db.delete(_target(db, user_id, admin))
    db.commit()


# ---------- UC-28 View Platform Statistics ----------
class StatsOut(BaseModel):
    students: int
    employers: int
    pending_listings: int
    approved_listings: int
    new_users_30_days: int
    suspended_users: int
    unverified_users: int
    applications: int
    applications_by_status: dict[str, int]
    accepted_placements: int
    upcoming_interviews: int


@router.get("/stats", response_model=StatsOut)
def stats(db: Session = Depends(get_db)):
    """The four counts of UC-28, plus a few more for context."""
    def count(stmt) -> int:
        return db.scalar(stmt) or 0

    users_by_role = dict(db.execute(select(User.role, func.count()).group_by(User.role)).all())
    listings = dict(db.execute(select(Opportunity.status, func.count()).group_by(Opportunity.status)).all())
    apps = dict(db.execute(select(Application.status, func.count()).group_by(Application.status)).all())
    now = datetime.now(timezone.utc)
    return StatsOut(
        students=users_by_role.get(Role.student, 0),
        employers=users_by_role.get(Role.employer, 0),
        pending_listings=listings.get(ListingStatus.pending_approval, 0),
        approved_listings=listings.get(ListingStatus.approved, 0),
        new_users_30_days=count(select(func.count()).select_from(User).where(User.created_at >= now - timedelta(days=30))),
        suspended_users=count(select(func.count()).select_from(User).where(User.is_active.is_(False))),
        unverified_users=count(select(func.count()).select_from(User).where(User.email_verified_at.is_(None))),
        applications=sum(apps.values()),
        applications_by_status={s.value: apps.get(s, 0) for s in ApplicationStatus},
        accepted_placements=apps.get(ApplicationStatus.accepted, 0),
        upcoming_interviews=count(select(func.count()).select_from(Interview).where(
            Interview.status == InterviewStatus.confirmed, Interview.scheduled_at > now)),
    )
