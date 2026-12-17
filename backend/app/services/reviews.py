"""When a student may review the workplace (FR-30, UC-29).

- Only an Accepted application can be reviewed, and only once.
- Internship: the review opens INTERNSHIP_WAIT_DAYS after the student was accepted,
  so they have worked there for a while.
- Project: the review opens when the project is done, counted as the acceptance date
  plus the listing's duration (for example "3 months").
"""
import re
from datetime import date, timedelta
from typing import Literal

from ..enums import ApplicationStatus, OpportunityType
from ..models import Application

INTERNSHIP_WAIT_DAYS = 30
UNIT_DAYS = {"day": 1, "week": 7, "month": 30, "year": 365}
_DURATION = re.compile(r"^\s*(\d+)\s*(day|week|month|year)s?\s*$", re.IGNORECASE)

ReviewState = Literal["not_applicable", "waiting", "open", "done"]


def duration_days(duration: str) -> int:
    """'3 months' -> 90. Text that does not follow the 'number unit' format counts as 30 days."""
    m = _DURATION.match(duration or "")
    if not m:
        return 30
    return max(1, int(m.group(1))) * UNIT_DAYS[m.group(2).lower()]


def opens_on(application: Application) -> date | None:
    """The first day the review may be written, or None when the application was never accepted."""
    if application.status != ApplicationStatus.accepted or application.accepted_at is None:
        return None
    start = application.accepted_at.date()
    opp = application.opportunity
    if opp.type == OpportunityType.project:
        return start + timedelta(days=duration_days(opp.duration))
    return start + timedelta(days=INTERNSHIP_WAIT_DAYS)


def state(application: Application, has_review: bool, today: date | None = None) -> tuple[ReviewState, date | None]:
    if has_review:
        return "done", None
    first_day = opens_on(application)
    if first_day is None:
        return "not_applicable", None
    if (today or date.today()) < first_day:
        return "waiting", first_day
    return "open", first_day


def placement_ends_on(application: Application) -> date | None:
    """Last day of an accepted placement: acceptance date plus the listing's duration (FR-44).
    The employer's performance feedback opens on this day, for internships and projects alike."""
    if application.status != ApplicationStatus.accepted or application.accepted_at is None:
        return None
    return application.accepted_at.date() + timedelta(days=duration_days(application.opportunity.duration))
