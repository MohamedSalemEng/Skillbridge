"""In-app notifications for students and employers (FR-46, UC-43)."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..enums import Role
from ..models import Notification, User
from ..schemas import NotificationOut, NotificationsOut
from ..services.goals import send_reminders

router = APIRouter(prefix="/notifications", tags=["Notifications"])
LIMIT = 30


@router.get("", response_model=NotificationsOut)
def my_notifications(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """The latest 30, newest first, and how many are unread. For a student, goal reminders that have
    become due are added first, so they arrive without a background job."""
    if user.role == Role.student and send_reminders(db, user.id):
        db.commit()
    rows = db.scalars(
        select(Notification).where(Notification.user_id == user.id)
        .order_by(Notification.created_at.desc(), Notification.id.desc()).limit(LIMIT)
    ).all()
    unread = db.scalar(
        select(func.count()).select_from(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
    )
    return NotificationsOut(
        unread=unread or 0,
        items=[NotificationOut(id=n.id, text=n.text, link=n.link, created_at=n.created_at, read=n.read_at is not None) for n in rows],
    )


@router.post("/read", status_code=204)
def mark_all_read(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
        .values(read_at=datetime.now(timezone.utc))
    )
    db.commit()


@router.post("/{notification_id}/read", status_code=204)
def mark_read(notification_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    n = db.get(Notification, notification_id)
    if n is None or n.user_id != user.id:
        raise HTTPException(404, "Notification not found")
    if n.read_at is None:
        n.read_at = datetime.now(timezone.utc)
        db.commit()
