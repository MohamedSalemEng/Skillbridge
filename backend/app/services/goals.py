"""Goal coach (FR-33): turns a learning goal into a step plan, answers weekly check-ins, keeps track of the
pace towards the target date and sends reminders as in-app notifications.

Everything here is rule-based and works from data the system already holds: the level gap, the career
roadmaps' practice projects and the student's CV items. The caller commits.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from ..enums import ListingStatus
from ..models import (
    Career, CareerSkill, Certificate, GoalCheckin, GoalStep, LearningGoal, Opportunity, OpportunitySkill,
    PortfolioProject, ProjectIdea,
)
from .notify import notify

LEVEL_NAME = {1: "Beginner", 2: "Intermediate", 3: "Advanced", 4: "Expert"}
CHECKIN_EVERY = timedelta(days=7)
DUE_SOON_DAYS = 7
GOALS_LINK = "/student/growth?tab=goals"

# What each level asks for, as a step the student can work on.
LEARN_STEP = {
    1: ("Learn the basics of {s}",
        "Follow one beginner course or tutorial on {s} from start to finish, and make sure you know its core ideas "
        "and terms. Beginner means you can follow examples and explain what they do."),
    2: ("Use {s} on your own in small tasks",
        "Solve small problems with {s} without following a tutorial step by step: exercises, a kata, or a small "
        "change to one of your projects. Intermediate means you can do everyday tasks alone and look up the rest."),
    3: ("Build a complete feature with {s}",
        "Build something complete with {s} and follow good practice: clear structure, tests where they fit, and "
        "choices you can explain. Advanced means you can deliver real work with it and help others get started."),
    4: ("Master the hard parts of {s}",
        "Work on the hard cases of {s}: performance, debugging and design trade-offs. Review someone else's work or "
        "write a short guide. Expert means others come to you with questions about it."),
}

STUCK_TIP = {
    "learn": "Try a different source for the same topic, such as the official documentation or a short video, and "
             "write down the one question that blocks you, then search for exactly that.",
    "practice": "Cut the project down to its smallest version that works, finish that first, and add to it later.",
    "prove": "A short project entry is enough: what you built, how you used the skill, and a link if you have one.",
    "level": "Read the level description again. If most of it is true for you, raise the level; if not, the step "
             "before it shows what is still missing.",
}


# ---------- the plan ----------
def _practice_step(db: Session, skill_id: int, skill: str) -> tuple[str, str]:
    """A practice project from a career roadmap that uses the skill, or a general one."""
    row = db.execute(
        select(ProjectIdea, Career.name)
        .join(CareerSkill, (CareerSkill.career_id == ProjectIdea.career_id) & (CareerSkill.stage == ProjectIdea.stage))
        .join(Career, Career.id == ProjectIdea.career_id)
        .where(CareerSkill.skill_id == skill_id)
        .order_by(ProjectIdea.stage, ProjectIdea.id)
        .limit(1)
    ).first()
    if row:
        idea, career = row
        return (f"Practise: {idea.title}",
                f"{idea.description} This project from the {career} roadmap uses {skill}.")
    return (f"Practise: build a small project with {skill}",
            f"Pick something small you would use yourself and build it with {skill}. Keep it small enough to "
            "finish in one or two weeks.")


def _plan(db: Session, goal: LearningGoal, current: int | None) -> list[tuple[str, str, str]]:
    s = goal.skill.name
    steps = [(f"learn:{lv}", LEARN_STEP[lv][0].format(s=s), LEARN_STEP[lv][1].format(s=s))
             for lv in range((current or 0) + 1, goal.target_level + 1)]
    if steps:  # nothing to practise or prove when the level is already reached
        steps.append(("practice", *_practice_step(db, goal.skill_id, s)))
        steps.append(("prove", "Show it on your CV",
                      f"Add the project to CV & portfolio, or add a certificate for {s}. Employers see it with your "
                      "applications. This step is ticked for you when a project or certificate on your CV names the skill."))
    target = LEVEL_NAME[goal.target_level]
    steps.append(("level", f"Raise {s} to {target}",
                  f"When you can do what the {target} step describes, change {s} to {target} in Skills & progress. "
                  "The goal is then reached."))
    return steps


def build_plan(db: Session, goal: LearningGoal, current: int | None) -> None:
    """(Re)build the steps. Steps that keep the same title keep their tick."""
    done = {st.title: st.done_at for st in goal.steps}
    goal.steps.clear()
    db.flush()
    for i, (kind, title, detail) in enumerate(_plan(db, goal, current)):
        goal.steps.append(GoalStep(position=i, kind=kind, title=title, detail=detail, done_at=done.get(title)))
    if current is not None and current >= goal.target_level:
        for st in goal.steps:
            st.done_at = st.done_at or goal.achieved_at or datetime.now(timezone.utc)


def _has_cv_evidence(db: Session, goal: LearningGoal) -> bool:
    """A portfolio project or certificate that names the skill."""
    like = f"%{goal.skill.name}%"
    project = db.scalar(
        select(func.count(PortfolioProject.id)).where(
            PortfolioProject.student_id == goal.student_id,
            or_(PortfolioProject.title.ilike(like), PortfolioProject.description.ilike(like),
                PortfolioProject.skills_used.ilike(like)),
        )
    )
    cert = db.scalar(
        select(func.count(Certificate.id)).where(
            Certificate.student_id == goal.student_id, Certificate.name.ilike(like)
        )
    )
    return bool(project or cert)


def refresh(db: Session, goal: LearningGoal, current: int | None) -> None:
    """Make sure the plan exists and tick the steps the system can see are done."""
    if not goal.steps:
        build_plan(db, goal, current)
    now = datetime.now(timezone.utc)
    achieved = current is not None and current >= goal.target_level
    for st in goal.steps:
        if st.done_at:
            continue
        if achieved:  # a reached goal has its whole plan done
            st.done_at = goal.achieved_at or now
        elif st.kind.startswith("learn:") and current is not None and int(st.kind[6:]) <= current:
            st.done_at = now  # the student's level already covers this step
        elif st.kind == "prove" and _has_cv_evidence(db, goal):
            st.done_at = now


# ---------- progress and pace ----------
def progress(goal: LearningGoal) -> tuple[int, int]:
    return sum(1 for st in goal.steps if st.done_at), len(goal.steps)


def next_step(goal: LearningGoal) -> GoalStep | None:
    return next((st for st in goal.steps if not st.done_at), None)


def last_checkin_time(goal: LearningGoal) -> datetime:
    t = goal.checkins[0].created_at if goal.checkins else goal.created_at
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def next_checkin(goal: LearningGoal) -> date | None:
    if goal.achieved_at:
        return None
    return (last_checkin_time(goal) + CHECKIN_EVERY).date()


def checkin_due(goal: LearningGoal) -> bool:
    nxt = next_checkin(goal)
    return nxt is not None and nxt <= date.today()


def pace(goal: LearningGoal) -> tuple[str | None, str | None]:
    """(state, text): state is on_track, behind or overdue; None without a date or once achieved."""
    if goal.achieved_at or not goal.target_date:
        return None, None
    done, total = progress(goal)
    left = total - done
    today = date.today()
    days_left = (goal.target_date - today).days
    if days_left < 0:
        return "overdue", f"The date has passed with {left} {'step' if left == 1 else 'steps'} to go."
    start = (goal.created_at if goal.created_at.tzinfo else goal.created_at.replace(tzinfo=timezone.utc)).date()
    span = max((goal.target_date - start).days, 1)
    expected = min(max((today - start).days / span, 0), 1)
    state = "behind" if (done / total if total else 1) + 0.15 < expected else "on_track"
    if days_left == 0:
        text = f"Due today, {left} {'step' if left == 1 else 'steps'} to go."
    elif left == 0:
        text = "All steps are done before the date."
    else:
        every = days_left / left
        text = (f"About {round(7 / every)} steps a week to finish by the date." if every < 3.5
                else f"About one step every {round(every)} days to finish by the date.")
    return state, text


def suggested_date(goal: LearningGoal) -> date:
    """A realistic date at one step a week."""
    done, total = progress(goal)
    return date.today() + timedelta(weeks=max(total - done, 1))


# ---------- check-ins ----------
def reply_to(goal: LearningGoal, mood: str) -> tuple[str, date | None]:
    """The coach's answer to a check-in, and a new date to offer when the student is behind."""
    step = next_step(goal)
    nxt = f"“{step.title}”" if step else "your last step"
    if mood == "on_track":
        _, pace_text = pace(goal)
        return (f"Great, keep going. Your next step is {nxt}." + (f" {pace_text}" if pace_text else "")), None
    if mood == "stuck":
        tip = STUCK_TIP[step.kind.split(":")[0]] if step else STUCK_TIP["level"]
        return f"Being stuck is normal. Make {nxt} smaller: pick one part you can finish in 30 minutes today. {tip}", None
    # behind
    if goal.target_date:
        new = suggested_date(goal)
        done, total = progress(goal)
        left = total - done
        steps = f"{left} {'step' if left == 1 else 'steps'}"
        if new <= goal.target_date:
            return (f"You still have time. With {steps} left, one step a week finishes around "
                    f"{new.strftime('%d %b %Y')}, before your date. Plan {nxt} for this week."), None
        return (f"That's fine. With {steps} left, one step a week would finish around {new.strftime('%d %b %Y')}. "
                "You can move the target date to keep the plan realistic."), new
    return (f"There is no date on this goal, so there is no rush. Set aside a fixed time each week for {nxt}; "
            "a regular hour helps more than a long session now and then."), None


def add_checkin(db: Session, goal: LearningGoal, mood: str, note: str | None) -> tuple[GoalCheckin, date | None]:
    reply, new_date = reply_to(goal, mood)
    c = GoalCheckin(mood=mood, note=(note or "").strip() or None, reply=reply,
                    created_at=datetime.now(timezone.utc))
    goal.checkins.insert(0, c)
    return c, new_date


# ---------- reward ----------
def open_listings_for(db: Session, goal: LearningGoal, level: int) -> list[Opportunity]:
    """Open listings that need the skill at a level the student now has."""
    return list(
        db.scalars(
            select(Opportunity)
            .join(OpportunitySkill, OpportunitySkill.opportunity_id == Opportunity.id)
            .where(
                Opportunity.status == ListingStatus.approved,
                Opportunity.deadline >= date.today(),
                OpportunitySkill.skill_id == goal.skill_id,
                OpportunitySkill.min_level <= level,
            )
            .order_by(Opportunity.deadline, Opportunity.id)
        ).unique()
    )


def mark_if_reached(db: Session, student_id: int, skill_id: int, level: int) -> None:
    """Call whenever a student's level for a skill is set, from any page."""
    goal = db.scalar(select(LearningGoal).where(LearningGoal.student_id == student_id, LearningGoal.skill_id == skill_id))
    if goal and goal.achieved_at is None and level >= goal.target_level:
        goal.achieved_at = datetime.now(timezone.utc)
        refresh(db, goal, level)
        on_achieved(db, goal, level)


def on_achieved(db: Session, goal: LearningGoal, level: int) -> None:
    n = len(open_listings_for(db, goal, level))
    s = goal.skill.name
    text = f"Goal reached: {s} at {LEVEL_NAME[goal.target_level]}. Well done!"
    if n:
        text += f" {n} open {'listing asks' if n == 1 else 'listings ask'} for {s} now."
        notify(db, goal.student_id, text, f"/student/opportunities?skill_id={goal.skill_id}")
    else:
        notify(db, goal.student_id, text, GOALS_LINK)


# ---------- reminders ----------
def send_reminders(db: Session, student_id: int) -> int:
    """Check-in due, a week left, and date passed; each sent once. Called when the student loads notifications
    or goals, so no background job is needed. Returns how many were sent."""
    goals = db.scalars(
        select(LearningGoal).where(LearningGoal.student_id == student_id, LearningGoal.achieved_at.is_(None))
    ).all()
    now = datetime.now(timezone.utc)
    today = date.today()
    sent = 0
    for g in goals:
        s = g.skill.name
        if checkin_due(g) and _claim(db, g, LearningGoal.checkin_reminded_at, now, since=last_checkin_time(g)):
            notify(db, student_id, f"Time for a check-in on your {s} goal: how is it going?", GOALS_LINK)
            sent += 1
        if g.target_date:
            days_left = (g.target_date - today).days
            if 0 <= days_left <= DUE_SOON_DAYS and _claim(db, g, LearningGoal.due_soon_reminded_at, now):
                done, total = progress(g)
                when = "today" if days_left == 0 else f"in {days_left} {'day' if days_left == 1 else 'days'}"
                left = f", with {total - done} of {total} steps to go" if total else ""
                notify(db, student_id, f"Your {s} goal is due {when}{left}.", GOALS_LINK)
                sent += 1
            elif days_left < 0 and _claim(db, g, LearningGoal.overdue_reminded_at, now):
                notify(db, student_id, f"Your {s} goal passed its date. Move the date or check in to plan the "
                       "next step.", GOALS_LINK)
                sent += 1
    return sent


def _claim(db: Session, goal: LearningGoal, column, now: datetime, since: datetime | None = None) -> bool:
    """Mark a reminder as sent in one UPDATE, so two requests at the same moment (the goals page and the
    notification bell) cannot both send it: the second one waits for the first and then matches no row."""
    unsent = column.is_(None) if since is None else or_(column.is_(None), column < since)
    claimed = db.execute(
        update(LearningGoal).where(LearningGoal.id == goal.id, unsent).values({column.key: now})
        .execution_options(synchronize_session=False)
    ).rowcount == 1
    if claimed:
        setattr(goal, column.key, now)
    return claimed
