"""Calendar of everything with a date (FR-47, FR-48, UC-46, UC-47).

Nothing new is stored: the calendar gathers dates that already exist. For a student these are interviews
(and the times offered while one is still to be picked), application deadlines, placement start and end,
the day the workplace review opens, learning-goal dates and the next goal check-in. For an employer they are interviews, the
deadlines of their own listings, and the start and end of each accepted placement (when feedback opens).
The same events can be downloaded as an .ics file, or subscribed to through a private feed link, so they
show in Google Calendar, Outlook or Apple Calendar and stay up to date there.
"""
import secrets
from datetime import date, datetime, time, timedelta, timezone
from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from ..config import get_settings
from ..db import get_db
from ..deps import get_current_user
from ..enums import ApplicationStatus, InterviewStatus, ListingStatus, Role
from ..models import (
    Application,
    Interview,
    LearningGoal,
    Opportunity,
    OpportunitySkill,
    Review,
    StudentSkill,
    User,
)
from ..services import goals as G
from ..services import listings as L
from ..services import reviews as R
from ..services.goals import GOALS_LINK
from ..services.matching import LEVELS

router = APIRouter(prefix="/calendar", tags=["Calendar"])

Kind = Literal["interview", "interview_option", "deadline", "placement_start", "placement_end", "review_opens", "goal",
               "goal_checkin"]
MAX_DAYS = 400
OPEN_APPLICATION = (ApplicationStatus.pending, ApplicationStatus.shortlisted)
MODE_TEXT = {"online": "Online", "in_person": "In person", "phone": "Phone call"}


class CalendarEvent(BaseModel):
    id: str                       # stable, e.g. "interview-5"; also the .ics UID
    kind: Kind
    title: str
    detail: str | None = None
    all_day: bool
    day: date                     # all-day events
    starts_at: datetime | None = None  # timed events, UTC
    ends_at: datetime | None = None
    tentative: bool = False       # an offered interview time not picked yet
    done: bool = False            # a completed interview, a reached goal
    location: str | None = None
    link: str | None = None       # page in SkillBridge


def _range(start: date | None, end: date | None) -> tuple[date, date]:
    today = date.today()
    start = start or today.replace(day=1)
    end = end or start + timedelta(days=41)
    if end < start:
        raise HTTPException(400, "The end date must not be before the start date")
    if (end - start).days > MAX_DAYS:
        raise HTTPException(400, f"Ask for at most {MAX_DAYS} days at a time")
    return start, end


def _all_day(id: str, kind: Kind, day: date, title: str, detail: str | None, link: str, **kw) -> CalendarEvent:
    return CalendarEvent(id=id, kind=kind, title=title, detail=detail, all_day=True, day=day, link=link, **kw)


def _interview_events(db: Session, user: User, viewer: str) -> list[CalendarEvent]:
    stmt = (
        select(Interview).join(Application)
        .where(Interview.status.in_((InterviewStatus.proposed, InterviewStatus.confirmed, InterviewStatus.completed)))
        .options(
            joinedload(Interview.application).options(
                joinedload(Application.student), joinedload(Application.opportunity).options(*L.LISTING_OPTIONS)
            ),
            selectinload(Interview.slots),
        )
    )
    if viewer == "student":
        stmt = stmt.where(Application.student_id == user.id)
    else:
        stmt = stmt.join(Opportunity, Opportunity.id == Application.opportunity_id).where(Opportunity.employer_id == user.id)
    link = f"/{viewer}/interviews"
    now = datetime.now(timezone.utc)
    events = []
    for i in db.scalars(stmt).unique():
        a = i.application
        who = L.company_name(a.opportunity) if viewer == "student" else a.student.full_name
        length = timedelta(minutes=i.duration_minutes)
        detail = f"{who} · {MODE_TEXT[i.mode.value]} · {i.duration_minutes} min"
        if i.status == InterviewStatus.proposed:
            for s in i.slots:
                if s.starts_at <= now:
                    continue
                events.append(CalendarEvent(
                    id=f"slot-{s.id}", kind="interview_option", all_day=False, day=s.starts_at.date(),
                    starts_at=s.starts_at, ends_at=s.starts_at + length, tentative=True, location=i.location, link=link,
                    title=f"{'Pick a time' if viewer == 'student' else 'Offered time'}: {a.opportunity.title}",
                    detail=f"{who} · one of {len(i.slots)} offered times",
                ))
        elif i.scheduled_at:
            events.append(CalendarEvent(
                id=f"interview-{i.id}", kind="interview", all_day=False, day=i.scheduled_at.date(),
                starts_at=i.scheduled_at, ends_at=i.scheduled_at + length, location=i.location, link=link,
                done=i.status == InterviewStatus.completed,
                title=f"Interview: {a.opportunity.title}", detail=detail,
            ))
    return events


def _placement_events(apps: list[Application], viewer: str, reviewed: set[int]) -> list[CalendarEvent]:
    events = []
    for a in apps:
        if a.accepted_at is None:
            continue
        o = a.opportunity
        who = L.company_name(o) if viewer == "student" else a.student.full_name
        link = "/student/applications" if viewer == "student" else "/employer/feedback"
        events.append(_all_day(f"start-{a.id}", "placement_start", a.accepted_at.date(), f"Placement starts: {o.title}",
                               f"{who} · {o.duration}", link))
        ends = R.placement_ends_on(a)
        events.append(_all_day(
            f"end-{a.id}", "placement_end", ends, f"Placement ends: {o.title}",
            f"{who} · {'performance feedback opens' if viewer == 'employer' else 'last day'}", link,
        ))
        if viewer == "student" and a.id not in reviewed:
            opens = R.opens_on(a)
            if opens:
                events.append(_all_day(f"review-{a.id}", "review_opens", opens, f"Workplace review opens: {o.title}",
                                       f"Tell other students what working at {who} is like", "/student/applications"))
    return events


def student_events(db: Session, user: User) -> list[CalendarEvent]:
    events = _interview_events(db, user, "student")
    apps = db.scalars(
        select(Application).where(Application.student_id == user.id)
        .options(joinedload(Application.opportunity).options(*L.LISTING_OPTIONS), joinedload(Application.student))
    ).unique().all()
    applied = {a.opportunity_id for a in apps}
    for a in apps:
        if a.status in OPEN_APPLICATION and a.opportunity.status == ListingStatus.approved:
            o = a.opportunity
            events.append(_all_day(f"deadline-{o.id}", "deadline", o.deadline, f"Applications close: {o.title}",
                                   f"{L.company_name(o)} · you applied", f"/student/opportunities/{o.id}"))
    # Listings that need one of the student's skills and are still open: the "apply by" dates.
    mine = select(StudentSkill.skill_id).where(StudentSkill.student_id == user.id)
    for o in db.scalars(
        select(Opportunity)
        .where(Opportunity.status == ListingStatus.approved, Opportunity.deadline >= date.today(),
               Opportunity.id.in_(select(OpportunitySkill.opportunity_id).where(OpportunitySkill.skill_id.in_(mine))))
        .options(*L.LISTING_OPTIONS)
    ).unique():
        if o.id not in applied:
            events.append(_all_day(f"deadline-{o.id}", "deadline", o.deadline, f"Apply by: {o.title}",
                                   f"{L.company_name(o)} · matches your skills", f"/student/opportunities/{o.id}"))
    accepted = [a for a in apps if a.status == ApplicationStatus.accepted]
    reviewed = set(db.scalars(select(Review.application_id).where(Review.application_id.in_([a.id for a in accepted]))))
    events += _placement_events(accepted, "student", reviewed)
    for g in db.scalars(
        select(LearningGoal).where(LearningGoal.student_id == user.id)
        .options(joinedload(LearningGoal.skill), selectinload(LearningGoal.steps), selectinload(LearningGoal.checkins))
    ):
        if g.target_date:
            events.append(_all_day(f"goal-{g.id}", "goal", g.target_date, f"Goal: {g.skill.name} at {LEVELS[g.target_level]}",
                                   "Reached" if g.achieved_at else "Learning goal", GOALS_LINK, done=g.achieved_at is not None))
        nxt = G.next_checkin(g)
        if nxt:
            done, total = G.progress(g)
            steps = f"{done} of {total} steps done" if total else "Open the goal to see its plan"
            events.append(_all_day(f"goal-checkin-{g.id}", "goal_checkin", max(nxt, date.today()),
                                   f"Check in: {g.skill.name} goal", steps, GOALS_LINK))
    return events


def employer_events(db: Session, user: User) -> list[CalendarEvent]:
    events = _interview_events(db, user, "employer")
    counts = dict(db.execute(
        select(Application.opportunity_id, func.count()).join(Opportunity)
        .where(Opportunity.employer_id == user.id).group_by(Application.opportunity_id)
    ).all())
    for o in db.scalars(select(Opportunity).where(
        Opportunity.employer_id == user.id,
        Opportunity.status.in_((ListingStatus.approved, ListingStatus.pending_approval)),
    )):
        n = counts.get(o.id, 0)
        pending = " · waiting for approval" if o.status == ListingStatus.pending_approval else ""
        events.append(_all_day(f"deadline-{o.id}", "deadline", o.deadline, f"Applications close: {o.title}",
                               f"{n} {'applicant' if n == 1 else 'applicants'}{pending}", f"/employer/listings/{o.id}"))
    accepted = db.scalars(
        select(Application).join(Opportunity, Opportunity.id == Application.opportunity_id)
        .where(Opportunity.employer_id == user.id, Application.status == ApplicationStatus.accepted)
        .options(joinedload(Application.opportunity).options(*L.LISTING_OPTIONS), joinedload(Application.student))
    ).unique().all()
    events += _placement_events(accepted, "employer", set())
    return events


def _events_for(db: Session, user: User) -> list[CalendarEvent]:
    if user.role == Role.student:
        return student_events(db, user)
    if user.role == Role.employer:
        return employer_events(db, user)
    raise HTTPException(403, "The calendar is for students and employers")


def _in_range(e: CalendarEvent, start: date, end: date) -> bool:
    # Timed events are kept one day either side, so the browser can place them in the user's own time zone.
    if e.all_day:
        return start <= e.day <= end
    return start - timedelta(days=1) <= e.day <= end + timedelta(days=1)


def _sort_key(e: CalendarEvent):
    return (e.day, e.starts_at or datetime.combine(e.day, time.min, tzinfo=timezone.utc), e.title)


@router.get("", response_model=list[CalendarEvent])
def calendar(
    start: date | None = Query(default=None, description="First day, default the first of this month"),
    end: date | None = Query(default=None, description="Last day, default 6 weeks after start"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """FR-47: the user's events between two dates, in date order."""
    start, end = _range(start, end)
    return sorted((e for e in _events_for(db, user) if _in_range(e, start, end)), key=_sort_key)


# ---------- .ics export (FR-48) ----------
def _esc(text: str) -> str:
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _fold(line: str) -> list[str]:
    """RFC 5545: lines longer than 75 octets continue on the next line after a space."""
    out, data = [], line.encode()
    while len(data) > 75:
        cut = 75 if not out else 74
        while (data[cut] & 0xC0) == 0x80:  # never split a UTF-8 character
            cut -= 1
        out.append(data[:cut].decode())
        data = data[cut:]
    out.append(data.decode())
    return [out[0]] + [" " + x for x in out[1:]]


def _utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def to_ics(events: list[CalendarEvent], app_url: str) -> str:
    stamp = _utc(datetime.now(timezone.utc))
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//SkillBridge//Calendar//EN", "CALSCALE:GREGORIAN",
             "METHOD:PUBLISH", "X-WR-CALNAME:SkillBridge",
             # Ask subscribed calendars to check for changes every hour (each app decides how often it really does).
             "REFRESH-INTERVAL;VALUE=DURATION:PT1H", "X-PUBLISHED-TTL:PT1H"]
    for e in events:
        lines += ["BEGIN:VEVENT", f"UID:{e.id}@skillbridge", f"DTSTAMP:{stamp}"]
        if e.all_day:
            lines += [f"DTSTART;VALUE=DATE:{e.day:%Y%m%d}", f"DTEND;VALUE=DATE:{e.day + timedelta(days=1):%Y%m%d}",
                      "TRANSP:TRANSPARENT"]
        else:
            lines += [f"DTSTART:{_utc(e.starts_at)}", f"DTEND:{_utc(e.ends_at or e.starts_at)}"]
        lines.append(f"SUMMARY:{_esc(e.title)}")
        detail = " · ".join(x for x in (e.detail, f"{app_url}{e.link}" if e.link else None) if x)
        if detail:
            lines.append(f"DESCRIPTION:{_esc(detail)}")
        if e.location:
            lines.append(f"LOCATION:{_esc(e.location)}")
        if e.tentative:
            lines.append("STATUS:TENTATIVE")
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "\r\n".join(part for line in lines for part in _fold(line)) + "\r\n"


@router.get(".ics", response_class=Response)
def calendar_ics(
    start: date | None = None,
    end: date | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """FR-48: the same events as a file for Google Calendar, Outlook or Apple Calendar.
    By default from 30 days ago to a year ahead."""
    today = date.today()
    start, end = _range(start or today - timedelta(days=30), end or today + timedelta(days=365))
    events = sorted((e for e in _events_for(db, user) if _in_range(e, start, end)), key=_sort_key)
    body = to_ics(events, get_settings().app_url.rstrip("/"))
    return Response(body, media_type="text/calendar; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="skillbridge.ics"'})


# ---------- private feed for Google Calendar and other apps ----------
class FeedOut(BaseModel):
    enabled: bool
    url: str | None = None          # https://…/api/calendar/feed/<token>.ics
    webcal_url: str | None = None   # the same with webcal://, which calendar apps open as a subscription
    google_url: str | None = None   # opens Google Calendar's "add by URL" for this feed
    public: bool = False            # False while the address is localhost: Google cannot reach it


def _feed_out(user: User) -> FeedOut:
    if not user.calendar_token:
        return FeedOut(enabled=False)
    s = get_settings()
    base = (s.public_url or s.app_url).rstrip("/")
    url = f"{base}/api/calendar/feed/{user.calendar_token}.ics"
    webcal = "webcal://" + url.split("://", 1)[1]
    host = base.split("://", 1)[-1].split("/", 1)[0].split(":", 1)[0]
    public = host not in ("localhost", "127.0.0.1", "0.0.0.0") and not host.endswith(".localhost")
    # Google is given the https link itself when there is one; webcal:// would make it try plain http first.
    google_cid = url if url.startswith("https://") else webcal
    return FeedOut(enabled=True, url=url, webcal_url=webcal, public=public,
                   google_url="https://calendar.google.com/calendar/r?cid=" + quote(google_cid, safe=""))


@router.get("/feed", response_model=FeedOut)
def feed_settings(user: User = Depends(get_current_user)):
    return _feed_out(user)


@router.post("/feed", response_model=FeedOut)
def make_feed(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Turn the feed on, or give it a new link: the old link stops working at once."""
    user.calendar_token = secrets.token_urlsafe(24)
    db.commit()
    return _feed_out(user)


@router.delete("/feed", response_model=FeedOut)
def stop_feed(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user.calendar_token = None
    db.commit()
    return _feed_out(user)


@router.get("/feed/{token}.ics", response_class=Response, include_in_schema=False)
def feed(token: str, db: Session = Depends(get_db)):
    """The subscription itself. The secret link is the only key, because calendar apps cannot log in;
    it shows the same events as the calendar page, from 30 days ago to a year ahead."""
    user = db.scalar(select(User).where(User.calendar_token == token)) if len(token) >= 20 else None
    if user is None or not user.is_active:
        raise HTTPException(404, "Calendar feed not found")
    today = date.today()
    start, end = today - timedelta(days=30), today + timedelta(days=365)
    events = sorted((e for e in _events_for(db, user) if _in_range(e, start, end)), key=_sort_key)
    return Response(to_ics(events, get_settings().app_url.rstrip("/")), media_type="text/calendar; charset=utf-8",
                    headers={"Cache-Control": "no-cache"})
