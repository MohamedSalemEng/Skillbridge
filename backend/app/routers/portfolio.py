"""CV and portfolio builder (Part A): projects, certificates and experience, the CV generated from the
profile, and the opt-in public portfolio link. FR-36 to FR-38; UC-34 to UC-36."""
import secrets
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import require_student
from ..schemas import UploadedCvOut
from ..models import Certificate, Experience, PortfolioProject, Skill, StudentProfile, StudentSkill, User
from ..services.listings import company_name
from ..services.matching import LEVELS
from .feedback import visible_feedback

router = APIRouter(prefix="/portfolio", tags=["CV and portfolio"])


def _url(v: str | None) -> str | None:
    v = (v or "").strip() or None
    if v and not v.startswith(("http://", "https://")):
        raise ValueError("Must start with http:// or https://")
    return v


class _Dates(BaseModel):
    @model_validator(mode="after")
    def _order(self):
        start, end = getattr(self, "start_date", None), getattr(self, "end_date", None)
        if start and end and end < start:
            raise ValueError("The end date must be after the start date")
        return self


class ProjectIn(_Dates):
    title: str = Field(min_length=1, max_length=150)
    description: str = Field(min_length=1, max_length=2000)
    link: str | None = None
    skills_used: str | None = Field(default=None, max_length=300)
    start_date: date | None = None
    end_date: date | None = None
    _link = field_validator("link")(_url)


class CertificateIn(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    issuer: str = Field(min_length=1, max_length=150)
    issued_on: date | None = None
    link: str | None = None
    _link = field_validator("link")(_url)

    @field_validator("issued_on")
    @classmethod
    def _not_future(cls, v):
        if v and v > date.today():
            raise ValueError("The date cannot be in the future")
        return v


class ExperienceIn(_Dates):
    role: str = Field(min_length=1, max_length=120)
    organization: str = Field(min_length=1, max_length=150)
    start_date: date
    end_date: date | None = None  # empty = ongoing
    description: str | None = Field(default=None, max_length=2000)


class ProjectOut(ProjectIn):
    id: int


class CertificateOut(CertificateIn):
    id: int


class ExperienceOut(ExperienceIn):
    id: int


class CvSkill(BaseModel):
    name: str
    level: int
    level_name: str


class CvFeedback(BaseModel):
    company_name: str
    opportunity_title: str
    rating: int
    would_rehire: bool
    strengths: str


class CvOut(BaseModel):
    full_name: str
    email: str | None  # left out of the public portfolio
    university: str | None
    major: str | None
    graduation_year: int | None
    summary: str | None  # career goals
    interests: str | None
    skills: list[CvSkill]
    projects: list[ProjectOut]
    certificates: list[CertificateOut]
    experience: list[ExperienceOut]
    feedback: list[CvFeedback] = []  # only what the student chose to show (FR-45)
    portfolio_public: bool
    portfolio_slug: str | None
    uploaded_cv: UploadedCvOut | None = None  # the student's own PDF; never part of the public portfolio


class VisibilityIn(BaseModel):
    public: bool


ITEMS = {
    "projects": (PortfolioProject, ProjectIn, ProjectOut),
    "certificates": (Certificate, CertificateIn, CertificateOut),
    "experience": (Experience, ExperienceIn, ExperienceOut),
}


def _cv(db: Session, user: User, public: bool) -> CvOut:
    p = db.get(StudentProfile, user.id)
    skills = db.execute(
        select(Skill.name, StudentSkill.level)
        .join(StudentSkill, StudentSkill.skill_id == Skill.id)
        .where(StudentSkill.student_id == user.id)
        .order_by(StudentSkill.level.desc(), Skill.name)
    ).all()
    projects = db.scalars(
        select(PortfolioProject).where(PortfolioProject.student_id == user.id)
        .order_by(PortfolioProject.end_date.desc().nulls_first(), PortfolioProject.id.desc())
    ).all()
    certs = db.scalars(
        select(Certificate).where(Certificate.student_id == user.id)
        .order_by(Certificate.issued_on.desc().nulls_last(), Certificate.id.desc())
    ).all()
    exp = db.scalars(
        select(Experience).where(Experience.student_id == user.id)
        .order_by(Experience.end_date.desc().nulls_first(), Experience.start_date.desc())
    ).all()
    return CvOut(
        full_name=user.full_name,
        email=None if public else user.email,
        university=p.university, major=p.major, graduation_year=p.graduation_year,
        summary=p.career_goals, interests=p.interests,
        skills=[CvSkill(name=n, level=lv, level_name=LEVELS[lv]) for n, lv in skills],
        projects=[ProjectOut.model_validate(x, from_attributes=True) for x in projects],
        certificates=[CertificateOut.model_validate(x, from_attributes=True) for x in certs],
        experience=[ExperienceOut.model_validate(x, from_attributes=True) for x in exp],
        feedback=[
            CvFeedback(company_name=company_name(f.application.opportunity), opportunity_title=f.application.opportunity.title,
                       rating=f.rating, would_rehire=f.would_rehire, strengths=f.strengths)
            for f in visible_feedback(db, [user.id])[user.id]
        ],
        portfolio_public=p.portfolio_public,
        portfolio_slug=None if public else p.portfolio_slug,
    )


@router.get("/me", response_model=CvOut)
def my_cv(user: User = Depends(require_student), db: Session = Depends(get_db)):
    """FR-37: everything the CV is generated from, in one response, and the uploaded CV if there is one."""
    from .cv import cv_info

    out = _cv(db, user, public=False)
    out.uploaded_cv = cv_info(db, user.id)
    return out


def _owned(db: Session, model, item_id: int, user: User):
    item = db.get(model, item_id)
    if item is None or item.student_id != user.id:
        raise HTTPException(404, "Item not found")
    return item


def _register(kind: str) -> None:
    model, In, Out = ITEMS[kind]

    @router.post(f"/{kind}", response_model=Out, status_code=201, name=f"add_{kind}")
    def add(body: In, user: User = Depends(require_student), db: Session = Depends(get_db)):  # type: ignore[valid-type]
        item = model(student_id=user.id, **body.model_dump())
        db.add(item)
        db.commit()
        return Out.model_validate(item, from_attributes=True)

    @router.put(f"/{kind}/{{item_id}}", response_model=Out, name=f"edit_{kind}")
    def edit(item_id: int, body: In, user: User = Depends(require_student), db: Session = Depends(get_db)):  # type: ignore[valid-type]
        item = _owned(db, model, item_id, user)
        for k, v in body.model_dump().items():
            setattr(item, k, v)
        db.commit()
        return Out.model_validate(item, from_attributes=True)

    @router.delete(f"/{kind}/{{item_id}}", status_code=204, name=f"delete_{kind}")
    def remove(item_id: int, user: User = Depends(require_student), db: Session = Depends(get_db)):
        db.delete(_owned(db, model, item_id, user))
        db.commit()


for _kind in ITEMS:
    _register(_kind)


@router.put("/visibility", response_model=CvOut)
def set_visibility(body: VisibilityIn, user: User = Depends(require_student), db: Session = Depends(get_db)):
    """FR-38: the public link is off by default. Turning it on creates a hard-to-guess address once;
    turning it off makes the address stop working (it comes back if turned on again)."""
    p = db.get(StudentProfile, user.id)
    p.portfolio_public = body.public
    if body.public and not p.portfolio_slug:
        p.portfolio_slug = secrets.token_urlsafe(9)
    db.commit()
    return _cv(db, user, public=False)


@router.get("/public/{slug}", response_model=CvOut)
def public_portfolio(slug: str, db: Session = Depends(get_db)):
    """No login needed. The email address is never included."""
    p = db.scalar(select(StudentProfile).where(StudentProfile.portfolio_slug == slug))
    if p is None or not p.portfolio_public:
        raise HTTPException(404, "Portfolio not found")
    return _cv(db, p.user, public=True)
