"""SQLAlchemy models (the PostgreSQL schema)."""
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    LargeBinary,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, deferred, mapped_column, relationship
from sqlalchemy.sql.expression import false as sa_false

from .db import Base
from .enums import ApplicationStatus, InterviewMode, InterviewStatus, ListingStatus, OpportunityType, Role


def _enum(e):
    """Store enums as plain strings (no native PostgreSQL enum type), so migrations stay simple."""
    return Enum(e, native_enum=False, length=32, values_callable=lambda x: [m.value for m in x])


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)  # stored lower-case
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(120))
    role: Mapped[Role] = mapped_column(_enum(Role))
    is_active: Mapped[bool] = mapped_column(default=True)
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # FR-05
    # Raised when the password is reset (FR-06); login tokens carry it, so older ones stop working.
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # Secret part of the private calendar feed URL (FR-48); None until the user turns the feed on.
    calendar_token: Mapped[str | None] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    student_profile: Mapped["StudentProfile | None"] = relationship(
        back_populates="user", cascade="all, delete-orphan", uselist=False
    )
    employer_profile: Mapped["EmployerProfile | None"] = relationship(
        back_populates="user", cascade="all, delete-orphan", uselist=False
    )


class StudentProfile(Base):
    __tablename__ = "student_profiles"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    university: Mapped[str | None] = mapped_column(String(150))
    major: Mapped[str | None] = mapped_column(String(150))
    graduation_year: Mapped[int | None] = mapped_column(Integer)
    career_goals: Mapped[str | None] = mapped_column(Text)
    interests: Mapped[str | None] = mapped_column(Text)
    # Part A: target career for the learning roadmap, and the opt-in public portfolio link.
    career_id: Mapped[int | None] = mapped_column(ForeignKey("careers.id", ondelete="SET NULL"))
    portfolio_public: Mapped[bool] = mapped_column(Boolean, default=False, server_default=sa_false())
    portfolio_slug: Mapped[str | None] = mapped_column(String(40), unique=True)

    user: Mapped[User] = relationship(back_populates="student_profile")

    __table_args__ = (
        CheckConstraint(
            "graduation_year IS NULL OR graduation_year BETWEEN 2020 AND 2040",
            name="ck_student_graduation_year",
        ),
    )


class EmployerProfile(Base):
    __tablename__ = "employer_profiles"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    company_name: Mapped[str] = mapped_column(String(150))
    industry: Mapped[str | None] = mapped_column(String(100))
    size: Mapped[str | None] = mapped_column(String(50))
    website: Mapped[str | None] = mapped_column(String(255))
    location: Mapped[str | None] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)

    user: Mapped[User] = relationship(back_populates="employer_profile")


class Skill(Base):
    """The shared, seeded skill list used by students and employers."""

    __tablename__ = "skills"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)


class StudentSkill(Base):
    __tablename__ = "student_skills"

    student_id: Mapped[int] = mapped_column(
        ForeignKey("student_profiles.user_id", ondelete="CASCADE"), primary_key=True
    )
    skill_id: Mapped[int] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True)
    # 1 Beginner, 2 Intermediate, 3 Advanced, 4 Expert (FR-32)
    level: Mapped[int] = mapped_column(SmallInteger, default=2, server_default="2")

    skill: Mapped[Skill] = relationship()

    __table_args__ = (CheckConstraint("level BETWEEN 1 AND 4", name="ck_student_skill_level"),)


class Opportunity(Base):
    __tablename__ = "opportunities"

    id: Mapped[int] = mapped_column(primary_key=True)
    employer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(150))
    type: Mapped[OpportunityType] = mapped_column(_enum(OpportunityType))
    description: Mapped[str] = mapped_column(Text)
    location: Mapped[str] = mapped_column(String(120))
    duration: Mapped[str] = mapped_column(String(60))
    deadline: Mapped[date] = mapped_column(Date)
    positions: Mapped[int] = mapped_column(Integer)
    status: Mapped[ListingStatus] = mapped_column(
        _enum(ListingStatus), default=ListingStatus.pending_approval, index=True
    )
    removal_reason: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # When an administrator approved or removed the listing (used to show recent decisions first).
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    employer: Mapped[User] = relationship()
    skills: Mapped[list["OpportunitySkill"]] = relationship(
        back_populates="opportunity", cascade="all, delete-orphan"
    )

    __table_args__ = (CheckConstraint("positions >= 1", name="ck_opportunity_positions"),)


class OpportunitySkill(Base):
    __tablename__ = "opportunity_skills"

    opportunity_id: Mapped[int] = mapped_column(
        ForeignKey("opportunities.id", ondelete="CASCADE"), primary_key=True
    )
    skill_id: Mapped[int] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True)
    weight: Mapped[int] = mapped_column(Integer)
    # Minimum proficiency the employer expects: 1 Beginner .. 4 Expert (FR-12, FR-22)
    min_level: Mapped[int] = mapped_column(SmallInteger, default=1, server_default="1")

    opportunity: Mapped[Opportunity] = relationship(back_populates="skills")
    skill: Mapped[Skill] = relationship()

    __table_args__ = (
        CheckConstraint("weight BETWEEN 1 AND 5", name="ck_opportunity_skill_weight"),
        CheckConstraint("min_level BETWEEN 1 AND 4", name="ck_opportunity_skill_min_level"),
    )


class Application(Base):
    __tablename__ = "applications"

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    opportunity_id: Mapped[int] = mapped_column(ForeignKey("opportunities.id", ondelete="CASCADE"))
    status: Mapped[ApplicationStatus] = mapped_column(_enum(ApplicationStatus), default=ApplicationStatus.pending)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    # When the employer set the status to Accepted; the review window is counted from here.
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    student: Mapped[User] = relationship()
    opportunity: Mapped[Opportunity] = relationship()

    __table_args__ = (
        UniqueConstraint("student_id", "opportunity_id", name="uq_application_student_opportunity"),
        Index("ix_applications_opportunity", "opportunity_id"),
        Index("ix_applications_student", "student_id"),
    )


class Review(Base):
    """A student's review of the workplace after an accepted internship or project (FR-30, UC-29)."""

    __tablename__ = "reviews"

    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[int] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"), unique=True)
    employer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    rating: Mapped[int] = mapped_column(SmallInteger)
    would_recommend: Mapped[bool] = mapped_column(Boolean)
    comment: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    application: Mapped[Application] = relationship()

    __table_args__ = (CheckConstraint("rating BETWEEN 1 AND 5", name="ck_review_rating"),)


# ---------- Part A: skill development, roadmap, CV and portfolio ----------
class SkillLevelChange(Base):
    """Every time a student adds a skill or changes its level (progress over time, FR-32)."""

    __tablename__ = "skill_level_changes"

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("student_profiles.user_id", ondelete="CASCADE"))
    skill_id: Mapped[int] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"))
    level: Mapped[int] = mapped_column(SmallInteger)
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (Index("ix_skill_level_changes_student_skill", "student_id", "skill_id"),)


class LearningGoal(Base):
    """A target level for one skill, optionally by a date (FR-33)."""

    __tablename__ = "learning_goals"

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("student_profiles.user_id", ondelete="CASCADE"))
    skill_id: Mapped[int] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"))
    target_level: Mapped[int] = mapped_column(SmallInteger)
    target_date: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    achieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # When each reminder was last sent, so the same reminder is not sent twice.
    checkin_reminded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    due_soon_reminded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    overdue_reminded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    skill: Mapped[Skill] = relationship()
    steps: Mapped[list["GoalStep"]] = relationship(
        order_by="GoalStep.position", cascade="all, delete-orphan", passive_deletes=True
    )
    checkins: Mapped[list["GoalCheckin"]] = relationship(
        order_by="GoalCheckin.created_at.desc()", cascade="all, delete-orphan", passive_deletes=True
    )

    __table_args__ = (
        UniqueConstraint("student_id", "skill_id", name="uq_learning_goal_student_skill"),
        CheckConstraint("target_level BETWEEN 1 AND 4", name="ck_learning_goal_level"),
    )


class GoalStep(Base):
    """One step of a goal's plan: learn a level, practise, show it on the CV, raise the level."""

    __tablename__ = "goal_steps"

    id: Mapped[int] = mapped_column(primary_key=True)
    goal_id: Mapped[int] = mapped_column(ForeignKey("learning_goals.id", ondelete="CASCADE"), index=True)
    position: Mapped[int] = mapped_column(SmallInteger)
    kind: Mapped[str] = mapped_column(String(10))  # learn:<level> | practice | prove | level
    title: Mapped[str] = mapped_column(String(200))
    detail: Mapped[str] = mapped_column(Text)
    done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class GoalCheckin(Base):
    """A weekly check-in on a goal and the reply the student got."""

    __tablename__ = "goal_checkins"

    id: Mapped[int] = mapped_column(primary_key=True)
    goal_id: Mapped[int] = mapped_column(ForeignKey("learning_goals.id", ondelete="CASCADE"), index=True)
    mood: Mapped[str] = mapped_column(String(10))  # on_track | stuck | behind
    note: Mapped[str | None] = mapped_column(String(500))
    reply: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Career(Base):
    """A target career with the skills it needs, in stages (FR-35). Curated, seeded data."""

    __tablename__ = "careers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str] = mapped_column(Text)

    skills: Mapped[list["CareerSkill"]] = relationship(cascade="all, delete-orphan")
    projects: Mapped[list["ProjectIdea"]] = relationship(cascade="all, delete-orphan")


class CareerSkill(Base):
    __tablename__ = "career_skills"

    career_id: Mapped[int] = mapped_column(ForeignKey("careers.id", ondelete="CASCADE"), primary_key=True)
    skill_id: Mapped[int] = mapped_column(ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True)
    stage: Mapped[int] = mapped_column(SmallInteger)  # 1 Foundations, 2 Core, 3 Advanced
    target_level: Mapped[int] = mapped_column(SmallInteger)

    skill: Mapped[Skill] = relationship()


class ProjectIdea(Base):
    """A practice project that demonstrates the skills of one roadmap stage."""

    __tablename__ = "project_ideas"

    id: Mapped[int] = mapped_column(primary_key=True)
    career_id: Mapped[int] = mapped_column(ForeignKey("careers.id", ondelete="CASCADE"))
    stage: Mapped[int] = mapped_column(SmallInteger)
    title: Mapped[str] = mapped_column(String(150))
    description: Mapped[str] = mapped_column(Text)


class PortfolioProject(Base):
    """A project the student did, shown on the CV and portfolio (FR-36)."""

    __tablename__ = "portfolio_projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("student_profiles.user_id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(150))
    description: Mapped[str] = mapped_column(Text)
    link: Mapped[str | None] = mapped_column(String(255))
    skills_used: Mapped[str | None] = mapped_column(String(300))  # free text, e.g. "Python, FastAPI"
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)


class Certificate(Base):
    __tablename__ = "certificates"

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("student_profiles.user_id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(150))
    issuer: Mapped[str] = mapped_column(String(150))
    issued_on: Mapped[date | None] = mapped_column(Date)
    link: Mapped[str | None] = mapped_column(String(255))


class Experience(Base):
    __tablename__ = "experiences"

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("student_profiles.user_id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(120))
    organization: Mapped[str] = mapped_column(String(150))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)  # None = ongoing
    description: Mapped[str | None] = mapped_column(Text)


# ---------- Part B: hiring tools ----------
class Interview(Base):
    """An interview invitation for one application (FR-41 to FR-43). The employer offers time slots,
    the student confirms one or asks for other times; every step is kept in InterviewEvent."""

    __tablename__ = "interviews"

    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[int] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"), index=True)
    mode: Mapped[InterviewMode] = mapped_column(_enum(InterviewMode))
    location: Mapped[str] = mapped_column(String(255))  # meeting link, address or phone number
    duration_minutes: Mapped[int] = mapped_column(SmallInteger)
    note: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[InterviewStatus] = mapped_column(_enum(InterviewStatus), default=InterviewStatus.proposed)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # the slot the student confirmed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    application: Mapped[Application] = relationship()
    slots: Mapped[list["InterviewSlot"]] = relationship(
        cascade="all, delete-orphan", order_by="InterviewSlot.starts_at"
    )
    events: Mapped[list["InterviewEvent"]] = relationship(cascade="all, delete-orphan", order_by="InterviewEvent.id")

    __table_args__ = (CheckConstraint("duration_minutes BETWEEN 15 AND 240", name="ck_interview_duration"),)


class InterviewSlot(Base):
    __tablename__ = "interview_slots"

    id: Mapped[int] = mapped_column(primary_key=True)
    interview_id: Mapped[int] = mapped_column(ForeignKey("interviews.id", ondelete="CASCADE"), index=True)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class InterviewEvent(Base):
    """History of an interview: invited, confirmed, reschedule asked, new times, cancelled, completed."""

    __tablename__ = "interview_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    interview_id: Mapped[int] = mapped_column(ForeignKey("interviews.id", ondelete="CASCADE"), index=True)
    actor: Mapped[str] = mapped_column(String(16))  # "employer" or "student"
    action: Mapped[str] = mapped_column(String(32))
    detail: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PerformanceFeedback(Base):
    """The employer's evaluation of a student after the placement ended (FR-44). Hidden from
    everyone but the two of them until the student chooses to show it (FR-45)."""

    __tablename__ = "performance_feedback"

    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[int] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"), unique=True)
    employer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    rating: Mapped[int] = mapped_column(SmallInteger)
    technical: Mapped[int] = mapped_column(SmallInteger)
    communication: Mapped[int] = mapped_column(SmallInteger)
    teamwork: Mapped[int] = mapped_column(SmallInteger)
    reliability: Mapped[int] = mapped_column(SmallInteger)
    strengths: Mapped[str] = mapped_column(Text)
    improvements: Mapped[str | None] = mapped_column(Text)
    would_rehire: Mapped[bool] = mapped_column(Boolean)
    visible: Mapped[bool] = mapped_column(Boolean, default=False, server_default=sa_false())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    application: Mapped[Application] = relationship()

    __table_args__ = tuple(
        CheckConstraint(f"{c} BETWEEN 1 AND 5", name=f"ck_feedback_{c}")
        for c in ("rating", "technical", "communication", "teamwork", "reliability")
    )


class Notification(Base):
    """In-app notice (FR-46). Email is out of scope, so this is how users hear about changes."""

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    text: Mapped[str] = mapped_column(String(300))
    link: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (Index("ix_notifications_user_created", "user_id", "created_at"),)


class UploadedCv(Base):
    """A student's own CV file (FR-10, UC-08). One per student; a new upload replaces it.
    The bytes are only loaded when someone opens the file."""

    __tablename__ = "uploaded_cvs"

    student_id: Mapped[int] = mapped_column(ForeignKey("student_profiles.user_id", ondelete="CASCADE"), primary_key=True)
    filename: Mapped[str] = mapped_column(String(200))
    size: Mapped[int] = mapped_column(Integer)
    content: Mapped[bytes] = deferred(mapped_column(LargeBinary, nullable=False))
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class EmailToken(Base):
    """Single-use link for email verification (FR-05) or password reset (FR-06).
    Only a SHA-256 hash of the token is stored, so a database leak does not reveal working links."""

    __tablename__ = "email_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    purpose: Mapped[str] = mapped_column(String(10))  # "verify" or "reset"
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SentEmail(Base):
    """Every email the system sends. Without an SMTP server this is the development mailbox."""

    __tablename__ = "sent_emails"

    id: Mapped[int] = mapped_column(primary_key=True)
    to_address: Mapped[str] = mapped_column(String(255))
    subject: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    delivered: Mapped[bool] = mapped_column(Boolean, default=False)  # True once an SMTP server accepted it
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
