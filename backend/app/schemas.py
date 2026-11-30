"""Request and response schemas (validation happens here, on the server)."""
import re
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from .enums import ApplicationStatus, ListingStatus, OpportunityType, Role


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


# ---------- skills ----------
class SkillOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str


class SkillAddIn(BaseModel):
    skill_id: int


# ---------- profiles ----------
class StudentProfileIn(_In):
    full_name: str = Field(min_length=1, max_length=120)
    university: str | None = Field(default=None, max_length=150)
    major: str | None = Field(default=None, max_length=150)
    graduation_year: int | None = Field(default=None, ge=2020, le=2040)
    career_goals: str | None = Field(default=None, max_length=2000)
    interests: str | None = Field(default=None, max_length=1000)


class StudentProfileOut(BaseModel):
    full_name: str
    email: str
    university: str | None
    major: str | None
    graduation_year: int | None
    career_goals: str | None
    interests: str | None
    skills: list[SkillOut]
    completeness: int
    completeness_missing: list[str]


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


class MatchOut(BaseModel):
    score: int
    matched: list[MatchedSkillOut]
    missing: list[MatchedSkillOut]
    matched_weight: int
    total_weight: int
    explanation: str


class RequiredSkillOut(BaseModel):
    skill_id: int
    name: str
    weight: int
    matched: bool | None = None  # only filled for student views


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
    status: ApplicationStatus
    created_at: datetime


class ApplicantOut(BaseModel):
    application_id: int
    student_id: int
    full_name: str
    university: str | None
    major: str | None
    interests: str | None
    skills: list[str]
    match: MatchOut
    status: ApplicationStatus
    created_at: datetime
