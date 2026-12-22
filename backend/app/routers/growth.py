"""Personal skill development (Part A): levels over time, learning goals, skills needed for target
internships, and the career learning roadmap. FR-32 to FR-35; UC-31 to UC-33."""
from datetime import date, datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from ..db import get_db
from ..deps import require_student
from ..enums import ApplicationStatus, ListingStatus
from ..models import (
    Application, Career, CareerSkill, LearningGoal, Opportunity, ProjectIdea, Skill, SkillLevelChange,
    StudentProfile, StudentSkill, User,
)
from ..services import goals as G
from ..services import listings as L
from ..services.matching import LEVELS

router = APIRouter(prefix="/growth", tags=["Skill growth"])

STAGE_TITLES = {1: "Foundations", 2: "Core skills", 3: "Advanced"}


# ---------- schemas ----------
class LevelPoint(BaseModel):
    level: int
    changed_at: datetime


class GoalStepOut(BaseModel):
    id: int
    kind: str  # learn:<level> | practice | prove | level
    title: str
    detail: str
    done: bool
    can_tick: bool  # the last step is ticked by reaching the level, not by hand


class GoalCheckinOut(BaseModel):
    id: int
    mood: str
    note: str | None
    reply: str
    created_at: datetime


class GoalListingOut(BaseModel):
    id: int
    title: str
    company: str


class GoalOut(BaseModel):
    id: int
    skill_id: int
    skill_name: str
    target_level: int
    target_date: date | None
    current_level: int | None
    status: str  # achieved | in_progress | overdue | not_started
    achieved_at: datetime | None
    # The coach (filled on the Goals tab; empty where only the summary is shown)
    steps: list[GoalStepOut] = []
    done_steps: int = 0
    total_steps: int = 0
    next_step: str | None = None
    pace: str | None = None  # on_track | behind | overdue
    pace_text: str | None = None
    checkin_due: bool = False
    next_checkin: date | None = None
    checkins: list[GoalCheckinOut] = []  # newest first, the last five
    open_listings: int = 0  # once achieved: open listings that need the skill at the reached level
    listings: list[GoalListingOut] = []


class StepIn(BaseModel):
    done: bool


class CheckinIn(BaseModel):
    mood: Literal["on_track", "stuck", "behind"]
    note: str | None = Field(default=None, max_length=500)


class CheckinResultOut(BaseModel):
    reply: str
    suggested_date: date | None
    goals: list[GoalOut]


class TrackedSkillOut(BaseModel):
    skill_id: int
    name: str
    level: int
    history: list[LevelPoint]  # oldest first
    goal: GoalOut | None


class LevelIn(BaseModel):
    level: int = Field(ge=1, le=4)


class GoalIn(BaseModel):
    skill_id: int
    target_level: int = Field(ge=1, le=4)
    target_date: date | None = None


class TargetSkillOut(BaseModel):
    skill_id: int
    name: str
    needed_by: int  # how many of the target listings require it
    listings: list[str]
    required_level: int  # the highest minimum level among them
    your_level: int | None
    status: str  # met | below | missing


class TargetSkillsOut(BaseModel):
    listing_count: int
    has_skills: bool = False
    skills: list[TargetSkillOut]


class CareerOut(BaseModel):
    id: int
    name: str
    description: str
    skill_count: int


class RoadmapSkill(BaseModel):
    skill_id: int
    name: str
    target_level: int
    your_level: int | None
    status: str  # met | below | missing


class RoadmapStage(BaseModel):
    stage: int
    title: str
    skills: list[RoadmapSkill]
    met: int
    total: int
    done: bool
    projects: list[dict]


class RoadmapOut(BaseModel):
    career: CareerOut | None
    stages: list[RoadmapStage]
    progress: int  # % of the career's skills at the target level
    missing_skills: int
    next_stage: int | None  # first stage not done yet


# ---------- helpers ----------
def _levels(db: Session, student_id: int) -> dict[int, int]:
    return L.student_skill_levels(db, student_id)


def _goal_status(goal: LearningGoal, current: int | None) -> str:
    if current is not None and current >= goal.target_level:
        return "achieved"
    if goal.target_date and goal.target_date < date.today():
        return "overdue"
    return "in_progress" if current is not None else "not_started"


def _goal_out(goal: LearningGoal, current: int | None) -> GoalOut:
    return GoalOut(
        id=goal.id, skill_id=goal.skill_id, skill_name=goal.skill.name, target_level=goal.target_level,
        target_date=goal.target_date, current_level=current, status=_goal_status(goal, current),
        achieved_at=goal.achieved_at,
    )


def _goal_full(db: Session, goal: LearningGoal, current: int | None) -> GoalOut:
    out = _goal_out(goal, current)
    done, total = G.progress(goal)
    state, text = G.pace(goal)
    nxt = G.next_step(goal)
    out.steps = [
        GoalStepOut(id=st.id, kind=st.kind, title=st.title, detail=st.detail, done=st.done_at is not None,
                    can_tick=st.kind != "level")
        for st in goal.steps
    ]
    out.done_steps, out.total_steps = done, total
    if out.status == "not_started" and (done or goal.checkins):
        out.status = "in_progress"  # working on the plan counts as started, even before the skill is added
    out.next_step = nxt.title if nxt else None
    out.pace, out.pace_text = state, text
    out.checkin_due = G.checkin_due(goal)
    out.next_checkin = G.next_checkin(goal)
    out.checkins = [
        GoalCheckinOut(id=c.id, mood=c.mood, note=c.note, reply=c.reply, created_at=c.created_at)
        for c in goal.checkins[:5]
    ]
    if goal.achieved_at and current is not None:
        found = G.open_listings_for(db, goal, current)
        out.open_listings = len(found)
        out.listings = [GoalListingOut(id=o.id, title=o.title, company=L.company_name(o)) for o in found[:3]]
    return out


def set_level(db: Session, student_id: int, skill_id: int, level: int) -> None:
    """Add the skill or change its level, record the history, and mark a goal achieved when reached."""
    link = db.get(StudentSkill, (student_id, skill_id))
    if link is None:
        db.add(StudentSkill(student_id=student_id, skill_id=skill_id, level=level))
    elif link.level == level:
        return
    else:
        link.level = level
    db.add(SkillLevelChange(student_id=student_id, skill_id=skill_id, level=level))
    G.mark_if_reached(db, student_id, skill_id, level)


# ---------- skill tracker (FR-32) ----------
@router.get("/skills", response_model=list[TrackedSkillOut])
def tracked_skills(user: User = Depends(require_student), db: Session = Depends(get_db)):
    rows = db.execute(
        select(Skill.id, Skill.name, StudentSkill.level)
        .join(StudentSkill, StudentSkill.skill_id == Skill.id)
        .where(StudentSkill.student_id == user.id)
        .order_by(StudentSkill.level.desc(), Skill.name)
    ).all()
    history: dict[int, list[LevelPoint]] = {}
    for sid, level, at in db.execute(
        select(SkillLevelChange.skill_id, SkillLevelChange.level, SkillLevelChange.changed_at)
        .where(SkillLevelChange.student_id == user.id)
        .order_by(SkillLevelChange.changed_at, SkillLevelChange.id)
    ):
        history.setdefault(sid, []).append(LevelPoint(level=level, changed_at=at))
    goals = {
        g.skill_id: g
        for g in db.scalars(
            select(LearningGoal).where(LearningGoal.student_id == user.id).options(selectinload(LearningGoal.skill))
        )
    }
    return [
        TrackedSkillOut(
            skill_id=sid, name=name, level=level, history=history.get(sid, []),
            goal=_goal_out(goals[sid], level) if sid in goals else None,
        )
        for sid, name, level in rows
    ]


@router.patch("/skills/{skill_id}", response_model=list[TrackedSkillOut])
def change_level(skill_id: int, body: LevelIn, user: User = Depends(require_student), db: Session = Depends(get_db)):
    if db.get(StudentSkill, (user.id, skill_id)) is None:
        raise HTTPException(404, "Skill not in your list")
    set_level(db, user.id, skill_id, body.level)
    db.commit()
    return tracked_skills(user, db)


# ---------- learning goals (FR-33) ----------
def _my_goal(db: Session, user: User, goal_id: int) -> LearningGoal:
    goal = db.get(LearningGoal, goal_id)
    if goal is None or goal.student_id != user.id:
        raise HTTPException(404, "Goal not found")
    return goal


@router.get("/goals", response_model=list[GoalOut])
def goals(user: User = Depends(require_student), db: Session = Depends(get_db)):
    """Each goal with its plan, pace and check-ins. Opening the goals also sends any reminder that is due."""
    levels = _levels(db, user.id)
    rows = db.scalars(
        select(LearningGoal).where(LearningGoal.student_id == user.id)
        .options(selectinload(LearningGoal.skill), selectinload(LearningGoal.steps), selectinload(LearningGoal.checkins))
    ).all()
    for g in rows:
        G.refresh(db, g, levels.get(g.skill_id))
    G.send_reminders(db, user.id)
    db.commit()
    out = [_goal_full(db, g, levels.get(g.skill_id)) for g in rows]
    order = {"overdue": 0, "in_progress": 1, "not_started": 2, "achieved": 3}
    return sorted(out, key=lambda g: (not g.checkin_due, order[g.status], g.target_date or date.max, g.skill_name))


@router.put("/goals", response_model=list[GoalOut])
def set_goal(body: GoalIn, user: User = Depends(require_student), db: Session = Depends(get_db)):
    """One goal per skill: setting it again replaces the target. The skill does not have to be owned yet."""
    if db.get(Skill, body.skill_id) is None:
        raise HTTPException(404, "Skill not found in the skill list")
    if body.target_date and body.target_date < date.today():
        raise HTTPException(400, "The target date must be today or later")
    goal = db.scalar(select(LearningGoal).where(LearningGoal.student_id == user.id, LearningGoal.skill_id == body.skill_id))
    current = _levels(db, user.id).get(body.skill_id)
    if current is not None and current >= body.target_level:
        raise HTTPException(409, f"You are already at {LEVELS[current]} in this skill; choose a higher target")
    if goal is None:
        goal = LearningGoal(student_id=user.id, skill_id=body.skill_id, target_level=body.target_level,
                            target_date=body.target_date, created_at=datetime.now(timezone.utc))
        db.add(goal)
        db.flush()
        db.refresh(goal)
        new_target = True
    else:
        new_target = goal.target_level != body.target_level
    if goal.target_date != body.target_date:
        goal.due_soon_reminded_at = goal.overdue_reminded_at = None
    goal.target_level = body.target_level
    goal.target_date = body.target_date
    goal.achieved_at = None
    if new_target or not goal.steps:
        G.build_plan(db, goal, current)
    db.commit()
    return goals(user, db)


@router.patch("/goals/{goal_id}/steps/{step_id}", response_model=list[GoalOut])
def tick_step(goal_id: int, step_id: int, body: StepIn, user: User = Depends(require_student),
              db: Session = Depends(get_db)):
    """Tick or untick a step of the plan. The last step follows the skill level instead."""
    goal = _my_goal(db, user, goal_id)
    step = next((st for st in goal.steps if st.id == step_id), None)
    if step is None:
        raise HTTPException(404, "Step not found")
    if step.kind == "level":
        raise HTTPException(409, "This step is done when you change the skill's level in Skills & progress")
    step.done_at = datetime.now(timezone.utc) if body.done else None
    db.commit()
    return goals(user, db)


@router.post("/goals/{goal_id}/checkins", response_model=CheckinResultOut, status_code=201)
def check_in(goal_id: int, body: CheckinIn, user: User = Depends(require_student), db: Session = Depends(get_db)):
    """Weekly check-in: how it is going, and a reply that fits. When behind, a realistic new date is offered."""
    goal = _my_goal(db, user, goal_id)
    if goal.achieved_at:
        raise HTTPException(409, "This goal is already reached")
    G.refresh(db, goal, _levels(db, user.id).get(goal.skill_id))
    checkin, new_date = G.add_checkin(db, goal, body.mood, body.note)
    db.commit()
    return CheckinResultOut(reply=checkin.reply, suggested_date=new_date, goals=goals(user, db))


@router.delete("/goals/{goal_id}", response_model=list[GoalOut])
def delete_goal(goal_id: int, user: User = Depends(require_student), db: Session = Depends(get_db)):
    goal = db.get(LearningGoal, goal_id)
    if goal is None or goal.student_id != user.id:
        raise HTTPException(404, "Goal not found")
    db.delete(goal)
    db.commit()
    return goals(user, db)


# ---------- skills for target internships (FR-34) ----------
@router.get("/target-skills", response_model=TargetSkillsOut)
def target_skills(user: User = Depends(require_student), db: Session = Depends(get_db)):
    """Target listings = open listings the student applied to (not rejected) plus their 5 best matches."""
    levels = _levels(db, user.id)
    open_listing = (Opportunity.status == ListingStatus.approved) & (Opportunity.deadline >= date.today())
    applied_ids = set(
        db.scalars(
            select(Application.opportunity_id).where(
                Application.student_id == user.id, Application.status != ApplicationStatus.rejected
            )
        )
    )
    candidates = db.scalars(select(Opportunity).where(open_listing).options(*L.LISTING_OPTIONS)).unique().all()
    applied = [o for o in candidates if o.id in applied_ids]
    others = sorted(
        (o for o in candidates if o.id not in applied_ids),
        key=lambda o: (-L.match_for(o, levels).score, o.deadline, o.id),
    )
    if levels:  # with no skills every score is 0, so "best matches" would be arbitrary
        others = [o for o in others if L.match_for(o, levels).score > 0]
    targets = applied + others[:5]

    agg: dict[int, TargetSkillOut] = {}
    for o in targets:
        for r in L.required_skills(o):
            t = agg.get(r.skill_id)
            if t is None:
                t = agg[r.skill_id] = TargetSkillOut(
                    skill_id=r.skill_id, name=r.name, needed_by=0, listings=[], required_level=1,
                    your_level=levels.get(r.skill_id), status="missing",
                )
            t.needed_by += 1
            t.listings.append(o.title)
            t.required_level = max(t.required_level, r.min_level)
    for t in agg.values():
        if t.your_level is None:
            t.status = "missing"
        else:
            t.status = "met" if t.your_level >= t.required_level else "below"
    order = {"missing": 0, "below": 1, "met": 2}
    skills = sorted(agg.values(), key=lambda t: (order[t.status], -t.needed_by, t.name))
    return TargetSkillsOut(listing_count=len(targets), has_skills=bool(levels), skills=skills)


# ---------- careers and roadmap (FR-35) ----------
def _career_out(c: Career) -> CareerOut:
    return CareerOut(id=c.id, name=c.name, description=c.description, skill_count=len(c.skills))


@router.get("/careers", response_model=list[CareerOut])
def careers(user: User = Depends(require_student), db: Session = Depends(get_db)):
    rows = db.scalars(select(Career).options(selectinload(Career.skills)).order_by(Career.name)).all()
    return [_career_out(c) for c in rows]


class CareerIn(BaseModel):
    career_id: int | None


@router.put("/career", response_model=RoadmapOut)
def choose_career(body: CareerIn, user: User = Depends(require_student), db: Session = Depends(get_db)):
    if body.career_id is not None and db.get(Career, body.career_id) is None:
        raise HTTPException(404, "Career not found")
    profile = db.get(StudentProfile, user.id)
    profile.career_id = body.career_id
    db.commit()
    return roadmap(user, db)


@router.get("/roadmap", response_model=RoadmapOut)
def roadmap(user: User = Depends(require_student), db: Session = Depends(get_db)):
    profile = db.get(StudentProfile, user.id)
    if profile.career_id is None:
        return RoadmapOut(career=None, stages=[], progress=0, missing_skills=0, next_stage=None)
    career = db.scalar(
        select(Career)
        .where(Career.id == profile.career_id)
        .options(selectinload(Career.skills).selectinload(CareerSkill.skill), selectinload(Career.projects))
    )
    levels = _levels(db, user.id)
    stages: list[RoadmapStage] = []
    total_met = 0
    missing = 0
    for stage in sorted({cs.stage for cs in career.skills}):
        items = []
        for cs in sorted((c for c in career.skills if c.stage == stage), key=lambda c: c.skill.name):
            mine = levels.get(cs.skill_id)
            status = "missing" if mine is None else ("met" if mine >= cs.target_level else "below")
            missing += status == "missing"
            items.append(RoadmapSkill(skill_id=cs.skill_id, name=cs.skill.name, target_level=cs.target_level,
                                      your_level=mine, status=status))
        met = sum(i.status == "met" for i in items)
        total_met += met
        projects = [{"title": p.title, "description": p.description} for p in career.projects if p.stage == stage]
        stages.append(RoadmapStage(stage=stage, title=STAGE_TITLES.get(stage, f"Stage {stage}"), skills=items,
                                   met=met, total=len(items), done=met == len(items), projects=projects))
    total = sum(s.total for s in stages)
    return RoadmapOut(
        career=_career_out(career), stages=stages, progress=round(100 * total_met / total) if total else 0,
        missing_skills=missing, next_stage=next((s.stage for s in stages if not s.done), None),
    )


@router.post("/roadmap/skills/{skill_id}/reached", response_model=RoadmapOut)
def reached(skill_id: int, user: User = Depends(require_student), db: Session = Depends(get_db)):
    """The student says they reached a roadmap skill's target level: the skill tracker is updated."""
    profile = db.get(StudentProfile, user.id)
    cs = db.get(CareerSkill, (profile.career_id, skill_id)) if profile.career_id else None
    if cs is None:
        raise HTTPException(404, "This skill is not on your roadmap")
    current = _levels(db, user.id).get(skill_id)
    if current is None or current < cs.target_level:
        set_level(db, user.id, skill_id, cs.target_level)
        db.commit()
    return roadmap(user, db)
