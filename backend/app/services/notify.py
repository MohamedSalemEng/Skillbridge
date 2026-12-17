"""In-app notifications (FR-46). The caller commits."""
from sqlalchemy.orm import Session

from ..models import Notification


def notify(db: Session, user_id: int, text: str, link: str | None = None) -> None:
    db.add(Notification(user_id=user_id, text=text[:300], link=link))
