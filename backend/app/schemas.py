"""Request and response schemas (validation happens here, on the server)."""
import re
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from .enums import ApplicationStatus, InterviewMode, InterviewStatus, ListingStatus, OpportunityType, Role


class _In(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)


# ---------- authentication ----------
class RegisterIn(_In):
    role: Literal["student", "employer"]
    full_name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    confirm_password: str
    company_name: str | None = Field(default=None, max_length=150)

    @model_validator(mode="after")
    def _check(self):
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match")
        if self.role == "employer" and not self.company_name:
            raise ValueError("Company name is required for employers")
        return self


class LoginIn(BaseModel):
    email: str
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: Role
    full_name: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    full_name: str
    role: Role


class EmailIn(BaseModel):
    email: str = Field(max_length=255)


class LinkTokenIn(BaseModel):
    token: str = Field(min_length=1, max_length=200)


class ResetPasswordIn(_In):
    token: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=8, max_length=72)
    confirm_password: str

    @model_validator(mode="after")
    def _check(self):
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match")
        return self


class MessageOut(BaseModel):
    message: str


# ---------- skills ----------
class SkillOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str


class SkillAddIn(BaseModel):
    skill_id: int
    level: int = Field(default=2, ge=1, le=4)  # 1 Beginner, 2 Intermediate, 3 Advanced, 4 Expert


class StudentSkillOut(BaseModel):
    id: int
    name: str
    level: int


# ---------- profiles ----------
class StudentProfileIn(_In):
    full_name: str = Field(min_length=1, max_length=120)
    university: str | None = Field(default=None, max_length=150)
    major: str | None = Field(default=None, max_length=150)
    graduation_year: int | None = Field(default=None, ge=2020, le=2040)
    career_goals: str | None = Field(default=None, max_length=2000)
    interests: str | None = Field(default=None, max_length=1000)


class UploadedCvOut(BaseModel):
    filename: str
    size: int
    uploaded_at: datetime


class StudentProfileOut(BaseModel):
    full_name: str
    email: str
    university: str | None
    major: str | None
    graduation_year: int | None
    career_goals: str | None
    interests: str | None
    skills: list[StudentSkillOut]
    completeness: int
    completeness_missing: list[str]
    cv: UploadedCvOut | None = None


class EmployerProfileIn(_In):
    company_name: str = Field(min_length=1, max_length=150)
    industry: str | None = Field(default=None, max_length=100)
    size: str | None = Field(default=None, max_length=50)
    website: str | None = Field(default=None, max_length=255)
    location: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=2000)

    @field_validator("website")
    @classmethod
    def _website(cls, v):
        if v and not (v.startswith("http://") or v.startswith("https://")):
            raise ValueError("Website must start with http:// or https://")
        return v or None


class EmployerProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    company_name: str
    industry: str | None
    size: str | None
    website: str | None
    location: str | None
    description: str | None


# ---------- opportunities ----------
# "3 months", "6 weeks", "1 year", "10 days" (case-insensitive, singular or plural).
DURATION_RE = re.compile(r"^\s*(\d{1,3})\s*(days?|weeks?|months?|years?)\s*$", re.IGNORECASE)

class SkillWeightIn(BaseModel):
    skill_id: int
    weight: int = Field(ge=1, le=5)
    min_level: int = Field(default=1, ge=1, le=4)  # 1 Beginner .. 4 Expert


class OpportunityIn(_In):
    title: str = Field(min_length=1, max_length=150)
    type: OpportunityType
    description: str = Field(min_length=1, max_length=5000)
    location: str = Field(min_length=1, max_length=120)
    duration: str = Field(min_length=1, max_length=60)
    deadline: date
    positions: int = Field(ge=1, le=1000)
    skills: list[SkillWeightIn] = Field(min_length=1)

    @field_validator("deadline")
    @classmethod
    def _future(cls, v: date):
        if v <= date.today():
            raise ValueError("Deadline must be a future date")
        return v

    @field_validator("duration")
    @classmethod
    def _duration(cls, v: str):
        m = DURATION_RE.match(v)
        if not m:
            raise ValueError('Enter a number and a unit, for example "3 months"')
        if int(m.group(1)) < 1:
            raise ValueError("Duration must be at least 1")
        return f"{int(m.group(1))} {m.group(2).lower()}"

    @field_validator("skills")
    @classmethod
    def _unique(cls, v):
        ids = [s.skill_id for s in v]
        if len(ids) != len(set(ids)):
            raise ValueError("A skill can only be added once")
        return v


class MatchedSkillOut(BaseModel):
    skill_id: int
    name: str
    weight: int
    min_level: int = 1
    your_level: int | None = None


class MatchOut(BaseModel):
    score: int
    matched: list[MatchedSkillOut]
    partial: list[MatchedSkillOut] = []  # present but below the minimum level
    missing: list[MatchedSkillOut]
    matched_weight: float  # can be fractional with partial credit
    total_weight: int
    explanation: str


class RequiredSkillOut(BaseModel):
    skill_id: int
    name: str
    weight: int
    min_level: int = 1
    matched: bool | None = None  # only filled for student views: at or above the minimum level
    partial: bool = False  # student has it, below the minimum level
    your_level: int | None = None


class OpportunityCardOut(BaseModel):
    id: int
    title: str
    company_name: str
    type: OpportunityType
    location: str
    deadline: date
    positions: int
    deadline_passed: bool
    skills: list[RequiredSkillOut]
    match: MatchOut


class OpportunityPage(BaseModel):
    items: list[OpportunityCardOut]
    page: int
    page_size: int
    total: int
    total_pages: int


class OpportunityDetailOut(OpportunityCardOut):
    description: str
    duration: str
    status: ListingStatus
    has_applied: bool
    can_apply: bool
    cannot_apply_reason: str | None
    employer_id: int
    company_rating: float | None = None
    company_review_count: int = 0


class MyListingOut(BaseModel):
    id: int
    title: str
    type: OpportunityType
    deadline: date
    status: ListingStatus
    removal_reason: str | None
    applicant_count: int


class AdminListingOut(BaseModel):
    id: int
    title: str
    company_name: str
    type: OpportunityType
    location: str
    duration: str
    deadline: date
    positions: int
    description: str
    status: ListingStatus
    removal_reason: str | None
    created_at: datetime
    reviewed_at: datetime | None = None
    skills: list[RequiredSkillOut]


class AdminActionIn(_In):
    action: Literal["approve", "remove"]
    reason: str | None = None


# ---------- applications ----------
class ApplicationIn(BaseModel):
    opportunity_id: int


class ApplicationStatusIn(BaseModel):
    status: ApplicationStatus


class ApplicationOut(BaseModel):
    id: int
    opportunity_id: int
    title: str
    company_name: str
    type: OpportunityType
    status: ApplicationStatus
    created_at: datetime
    # Workplace review (FR-30): not_applicable | waiting | open | done
    review_state: str = "not_applicable"
    review_opens_on: date | None = None
    my_rating: int | None = None


class FeedbackSummaryOut(BaseModel):
    """Performance feedback the student chose to show (FR-45)."""
    average: float
    count: int
    would_rehire: int  # how many said they would hire again


class InterviewBriefOut(BaseModel):
    id: int
    status: InterviewStatus
    scheduled_at: datetime | None


class ApplicantOut(BaseModel):
    application_id: int
    student_id: int
    full_name: str
    university: str | None
    major: str | None
    graduation_year: int | None = None
    interests: str | None
    skills: list[str]
    skill_levels: list[StudentSkillOut] = []
    project_count: int = 0
    experience_count: int = 0
    certificate_count: int = 0
    portfolio_slug: str | None = None  # only when the student's public link is on
    has_cv: bool = False
    feedback: FeedbackSummaryOut | None = None
    interview: InterviewBriefOut | None = None
    match: MatchOut
    status: ApplicationStatus
    created_at: datetime


# ---------- workplace reviews (FR-30) ----------
class ReviewIn(BaseModel):
    application_id: int
    rating: int = Field(ge=1, le=5)
    would_recommend: bool
    comment: str = Field(min_length=20, max_length=1000)

    @field_validator("comment")
    @classmethod
    def _comment(cls, v: str):
        v = v.strip()
        if len(v) < 20:
            raise ValueError("Write at least 20 characters")
        return v


class ReviewOut(BaseModel):
    id: int
    rating: int
    would_recommend: bool
    comment: str
    reviewer: str  # anonymous label, e.g. "Verified intern"
    opportunity_title: str
    created_at: datetime


class CompanyReviewsOut(BaseModel):
    employer_id: int
    company_name: str
    average: float | None
    count: int
    recommend_percent: int | None
    reviews: list[ReviewOut]


# ---------- Part B: candidate comparison (FR-40) ----------
class CompareSkillOut(BaseModel):
    skill_id: int
    name: str
    weight: int
    min_level: int


class CompareItemOut(BaseModel):
    title: str
    detail: str | None = None


class CompareFeedbackOut(BaseModel):
    company_name: str
    rating: int
    would_rehire: bool
    strengths: str


class CandidateOut(BaseModel):
    application_id: int
    full_name: str
    university: str | None
    major: str | None
    graduation_year: int | None
    status: ApplicationStatus
    match: MatchOut
    levels: dict[int, int | None]  # required skill id -> the candidate's level
    other_skills: list[str]
    projects: list[CompareItemOut]
    experience: list[CompareItemOut]
    certificates: list[CompareItemOut]
    feedback: list[CompareFeedbackOut]
    interview: InterviewBriefOut | None


class CompareOut(BaseModel):
    required: list[CompareSkillOut]
    candidates: list[CandidateOut]


# ---------- Part B: interviews (FR-41 to FR-43) ----------
def _aware(v: datetime) -> datetime:
    from datetime import timezone as _tz
    return v if v.tzinfo else v.replace(tzinfo=_tz.utc)


class SlotsMixin(_In):
    slots: list[datetime] = Field(min_length=1, max_length=5)

    @field_validator("slots")
    @classmethod
    def _slots(cls, v: list[datetime]):
        from datetime import timezone as _tz
        v = sorted({_aware(x) for x in v})
        now = datetime.now(_tz.utc)
        if any(x <= now for x in v):
            raise ValueError("Every time slot must be in the future")
        return v


class InterviewIn(SlotsMixin):
    application_id: int
    mode: InterviewMode
    location: str = Field(min_length=3, max_length=255)
    duration_minutes: int = Field(ge=15, le=240)
    note: str | None = Field(default=None, max_length=500)


class NewSlotsIn(SlotsMixin):
    note: str | None = Field(default=None, max_length=500)


class ConfirmIn(BaseModel):
    slot_id: int


class MessageIn(_In):
    message: str = Field(min_length=5, max_length=500)


class CancelIn(_In):
    reason: str | None = Field(default=None, max_length=500)


class SlotOut(BaseModel):
    id: int
    starts_at: datetime


class InterviewEventOut(BaseModel):
    actor: str
    action: str
    detail: str | None
    created_at: datetime


class InterviewOut(BaseModel):
    id: int
    application_id: int
    opportunity_id: int
    opportunity_title: str
    company_name: str
    student_name: str
    mode: InterviewMode
    location: str
    duration_minutes: int
    note: str | None
    status: InterviewStatus
    scheduled_at: datetime | None
    slots: list[SlotOut]
    events: list[InterviewEventOut]
    created_at: datetime


# ---------- Part B: performance feedback (FR-44, FR-45) ----------
class FeedbackIn(_In):
    application_id: int
    rating: int = Field(ge=1, le=5)
    technical: int = Field(ge=1, le=5)
    communication: int = Field(ge=1, le=5)
    teamwork: int = Field(ge=1, le=5)
    reliability: int = Field(ge=1, le=5)
    strengths: str = Field(min_length=20, max_length=1000)
    improvements: str | None = Field(default=None, max_length=1000)
    would_rehire: bool


class FeedbackOut(BaseModel):
    id: int
    application_id: int
    opportunity_title: str
    company_name: str
    student_name: str
    rating: int
    technical: int
    communication: int
    teamwork: int
    reliability: int
    strengths: str
    improvements: str | None
    would_rehire: bool
    visible: bool
    created_at: datetime


class PlacementOut(BaseModel):
    """An accepted student, for the employer's feedback list."""
    application_id: int
    student_name: str
    opportunity_title: str
    type: OpportunityType
    accepted_at: datetime | None
    ends_on: date | None
    state: Literal["waiting", "open", "done"]
    feedback: FeedbackOut | None


class FeedbackVisibilityIn(BaseModel):
    visible: bool


# ---------- notifications (FR-46) ----------
class NotificationOut(BaseModel):
    id: int
    text: str
    link: str | None
    created_at: datetime
    read: bool


class NotificationsOut(BaseModel):
    unread: int
    items: list[NotificationOut]
