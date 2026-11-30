"""The shared skill list (FR-08)."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models import Skill
from ..schemas import SkillOut

router = APIRouter(prefix="/skills", tags=["Skills"], dependencies=[Depends(get_current_user)])


def like_pattern(text: str) -> str:
    """Contains-match pattern with the LIKE wildcards in the user's text escaped."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


@router.get("", response_model=list[SkillOut])
def search_skills(q: str = Query(default="", max_length=80), db: Session = Depends(get_db)):
    stmt = select(Skill).order_by(Skill.name).limit(50)
    if q.strip():
        stmt = stmt.where(Skill.name.ilike(like_pattern(q.strip()), escape="\\"))
    return db.scalars(stmt).all()
