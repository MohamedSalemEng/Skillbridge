"""Development mailbox: the emails the system would have sent, when no SMTP server is configured.
It exists so verification (UC-04) and password reset (UC-05) can be demonstrated locally. It holds
working links, so it answers 404 as soon as SMTP_HOST is set or DEV_MAILBOX is false (deployment)."""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import SentEmail
from ..services.email import mailbox_enabled

router = APIRouter(prefix="/dev", tags=["Development"])


class MailOut(BaseModel):
    id: int
    to_address: str
    subject: str
    body: str
    created_at: datetime


@router.get("/mailbox", response_model=list[MailOut])
def mailbox(to: str | None = None, db: Session = Depends(get_db)):
    if not mailbox_enabled():
        raise HTTPException(404, "Not found")
    stmt = select(SentEmail).order_by(SentEmail.id.desc()).limit(30)
    if to:
        stmt = stmt.where(SentEmail.to_address == to.strip().lower())
    return [MailOut.model_validate(m, from_attributes=True) for m in db.scalars(stmt)]
