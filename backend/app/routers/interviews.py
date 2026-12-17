"""Interview scheduling (FR-41 to FR-43, UC-40 to UC-42).

The employer invites an applicant with one to five time slots. The student confirms one slot or asks
for other times; the employer can then offer new slots. Either side can cancel, and the employer marks
a held interview as completed. Every step is stored as an event, so both sides see the full history.
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from ..db import get_db
from ..deps import get_current_user, require_employer, require_student
from ..enums import ACTIVE_INTERVIEW, ApplicationStatus, InterviewStatus, Role
from ..models import Application, Interview, InterviewEvent, InterviewSlot, Opportunity, User
from ..schemas import CancelIn, ConfirmIn, InterviewEventOut, InterviewIn, InterviewOut, MessageIn, NewSlotsIn, SlotOut
from ..services import listings as L
from ..services.notify import notify

router = APIRouter(prefix="/interviews", tags=["Interviews"])

OPEN_APPLICATION = (ApplicationStatus.pending, ApplicationStatus.under_review, ApplicationStatus.shortlisted)
_LOAD = (
    joinedload(Interview.application).options(
        joinedload(Application.student),
        joinedload(Application.opportunity).options(*L.LISTING_OPTIONS),
    ),
    selectinload(Interview.slots),
    selectinload(Interview.events),
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def out(i: Interview) -> InterviewOut:
    a = i.application
    return InterviewOut(
        id=i.id,
        application_id=a.id,
        opportunity_id=a.opportunity_id,
        opportunity_title=a.opportunity.title,
        company_name=L.company_name(a.opportunity),
        student_name=a.student.full_name,
        mode=i.mode,
        location=i.location,
        duration_minutes=i.duration_minutes,
        note=i.note,
        status=i.status,
        scheduled_at=i.scheduled_at,
        slots=[SlotOut(id=s.id, starts_at=s.starts_at) for s in i.slots],
        events=[InterviewEventOut(actor=e.actor, action=e.action, detail=e.detail, created_at=e.created_at) for e in i.events],
        created_at=i.created_at,
    )


def _load(db: Session, interview_id: int, user: User) -> Interview:
    """The interview, if this user is its student or the employer who owns the listing."""
    i = db.scalar(select(Interview).where(Interview.id == interview_id).options(*_LOAD))
    if i is None:
        raise HTTPException(404, "Interview not found")
    a = i.application
    if user.id not in (a.student_id, a.opportunity.employer_id):
        raise HTTPException(404, "Interview not found")
    return i


def _event(i: Interview, actor: str, action: str, detail: str | None = None) -> None:
    i.events.append(InterviewEvent(actor=actor, action=action, detail=detail))


def _link_for(role: str) -> str:
    return "/student/interviews" if role == "student" else "/employer/interviews"


def _tell_student(db: Session, i: Interview, text: str) -> None:
    notify(db, i.application.student_id, text, _link_for("student"))


def _tell_employer(db: Session, i: Interview, text: str) -> None:
    notify(db, i.application.opportunity.employer_id, text, _link_for("employer"))


def _reload(db: Session, i: Interview) -> InterviewOut:
    db.commit()
    db.expire_all()
    return out(db.scalar(select(Interview).where(Interview.id == i.id).options(*_LOAD)))


# ---------- employer ----------
@router.post("", response_model=InterviewOut, status_code=201)
def invite(body: InterviewIn, user: User = Depends(require_employer), db: Session = Depends(get_db)):
    """FR-41: only for the employer's own applicants who are still being considered, one open invitation at a time."""
    a = db.scalar(
        select(Application).where(Application.id == body.application_id)
        .options(joinedload(Application.opportunity).options(*L.LISTING_OPTIONS), joinedload(Application.student))
    )
    if a is None or a.opportunity.employer_id != user.id:
        raise HTTPException(404, "Application not found")
    if a.status not in OPEN_APPLICATION:
        raise HTTPException(409, "Interviews can only be scheduled while the application is still being considered")
    active = db.scalar(
        select(Interview.id).where(Interview.application_id == a.id, Interview.status.in_(ACTIVE_INTERVIEW))
    )
    if active is not None:
        raise HTTPException(409, "This applicant already has an open interview invitation")

    i = Interview(
        application_id=a.id, mode=body.mode, location=body.location,
        duration_minutes=body.duration_minutes, note=body.note, status=InterviewStatus.proposed,
    )
    i.application = a
    i.slots = [InterviewSlot(starts_at=t) for t in body.slots]
    _event(i, "employer", "invited", f"{len(body.slots)} time slot(s) offered")
    db.add(i)
    _tell_student(db, i, f"{L.company_name(a.opportunity)} invited you to an interview for {a.opportunity.title}. Pick a time.")
    return _reload(db, i)


@router.post("/{interview_id}/slots", response_model=InterviewOut)
def offer_new_slots(interview_id: int, body: NewSlotsIn, user: User = Depends(require_employer), db: Session = Depends(get_db)):
    """FR-42: reschedule. The old slots are replaced and the student picks again."""
    i = _load(db, interview_id, user)
    if i.application.opportunity.employer_id != user.id:
        raise HTTPException(404, "Interview not found")
    if i.status not in ACTIVE_INTERVIEW:
        raise HTTPException(409, "This interview is already cancelled or completed")
    i.slots.clear()
    db.flush()
    i.slots.extend(InterviewSlot(starts_at=t) for t in body.slots)
    i.status, i.scheduled_at = InterviewStatus.proposed, None
    if body.note:
        i.note = body.note
    _event(i, "employer", "new_times", body.note or f"{len(body.slots)} new time slot(s) offered")
    _tell_student(db, i, f"{L.company_name(i.application.opportunity)} offered new interview times for {i.application.opportunity.title}.")
    return _reload(db, i)


@router.post("/{interview_id}/complete", response_model=InterviewOut)
def complete(interview_id: int, user: User = Depends(require_employer), db: Session = Depends(get_db)):
    i = _load(db, interview_id, user)
    if i.application.opportunity.employer_id != user.id:
        raise HTTPException(404, "Interview not found")
    if i.status != InterviewStatus.confirmed or i.scheduled_at is None or i.scheduled_at > _now():
        raise HTTPException(409, "Only a confirmed interview whose time has come can be marked as completed")
    i.status = InterviewStatus.completed
    _event(i, "employer", "completed")
    return _reload(db, i)


# ---------- student ----------
@router.post("/{interview_id}/confirm", response_model=InterviewOut)
def confirm(interview_id: int, body: ConfirmIn, user: User = Depends(require_student), db: Session = Depends(get_db)):
    """FR-42: the student picks one of the offered slots."""
    i = _load(db, interview_id, user)
    if i.application.student_id != user.id:
        raise HTTPException(404, "Interview not found")
    if i.status != InterviewStatus.proposed:
        raise HTTPException(409, "There is no time to confirm for this interview")
    slot = next((s for s in i.slots if s.id == body.slot_id), None)
    if slot is None:
        raise HTTPException(404, "Time slot not found")
    if slot.starts_at <= _now():
        raise HTTPException(409, "That time has already passed. Ask for other times instead.")
    i.status, i.scheduled_at = InterviewStatus.confirmed, slot.starts_at
    _event(i, "student", "confirmed", slot.starts_at.isoformat())
    _tell_employer(db, i, f"{user.full_name} confirmed the interview for {i.application.opportunity.title}.")
    return _reload(db, i)


@router.post("/{interview_id}/reschedule", response_model=InterviewOut)
def ask_for_other_times(interview_id: int, body: MessageIn, user: User = Depends(require_student), db: Session = Depends(get_db)):
    """FR-42: none of the slots work, or a confirmed time no longer does."""
    i = _load(db, interview_id, user)
    if i.application.student_id != user.id:
        raise HTTPException(404, "Interview not found")
    if i.status not in (InterviewStatus.proposed, InterviewStatus.confirmed):
        raise HTTPException(409, "This interview cannot be rescheduled now")
    if i.status == InterviewStatus.confirmed and i.scheduled_at and i.scheduled_at <= _now():
        raise HTTPException(409, "The interview time has already passed")
    i.status, i.scheduled_at = InterviewStatus.reschedule_requested, None
    _event(i, "student", "reschedule_requested", body.message)
    _tell_employer(db, i, f"{user.full_name} asked for other interview times for {i.application.opportunity.title}.")
    return _reload(db, i)


# ---------- both ----------
@router.post("/{interview_id}/cancel", response_model=InterviewOut)
def cancel(interview_id: int, body: CancelIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    i = _load(db, interview_id, user)
    if i.status not in ACTIVE_INTERVIEW:
        raise HTTPException(409, "This interview is already cancelled or completed")
    i.status = InterviewStatus.cancelled
    actor = "student" if user.role == Role.student else "employer"
    _event(i, actor, "cancelled", body.reason)
    title = i.application.opportunity.title
    if actor == "student":
        _tell_employer(db, i, f"{user.full_name} cancelled the interview for {title}.")
    else:
        _tell_student(db, i, f"{L.company_name(i.application.opportunity)} cancelled the interview for {title}.")
    return _reload(db, i)


@router.get("", response_model=list[InterviewOut])
def my_interviews(
    opportunity_id: int | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """FR-43: a student's own interviews, or every interview on an employer's listings, newest first."""
    stmt = select(Interview).join(Application).options(*_LOAD).order_by(Interview.created_at.desc(), Interview.id.desc())
    if user.role == Role.student:
        stmt = stmt.where(Application.student_id == user.id)
    elif user.role == Role.employer:
        stmt = stmt.join(Opportunity, Opportunity.id == Application.opportunity_id).where(Opportunity.employer_id == user.id)
    else:
        raise HTTPException(403, "Only students and employers have interviews")
    if opportunity_id is not None:
        stmt = stmt.where(Application.opportunity_id == opportunity_id)
    return [out(i) for i in db.scalars(stmt).unique().all()]


@router.get("/{interview_id}", response_model=InterviewOut)
def one(interview_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return out(_load(db, interview_id, user))


def cancel_open_interviews(db: Session, application: Application, reason: str) -> None:
    """Used when an application is rejected or accepted: open invitations no longer make sense."""
    for i in db.scalars(
        select(Interview).where(Interview.application_id == application.id, Interview.status.in_(ACTIVE_INTERVIEW))
    ):
        i.status = InterviewStatus.cancelled
        db.add(InterviewEvent(interview_id=i.id, actor="employer", action="cancelled", detail=reason))
