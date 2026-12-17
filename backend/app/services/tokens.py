"""Single-use email links (FR-05, FR-06). The raw token only exists in the email; the database keeps its hash."""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..models import EmailToken, User

RESEND_GAP = timedelta(seconds=60)  # at most one new link a minute per purpose


def _hash(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def recently_sent(db: Session, user: User, purpose: str) -> bool:
    since = datetime.now(timezone.utc) - RESEND_GAP
    return db.scalar(
        select(EmailToken.id).where(EmailToken.user_id == user.id, EmailToken.purpose == purpose, EmailToken.created_at > since)
    ) is not None


def issue(db: Session, user: User, purpose: str, lifetime: timedelta) -> str:
    """A new link; older unused links for the same purpose stop working."""
    now = datetime.now(timezone.utc)
    db.execute(
        update(EmailToken)
        .where(EmailToken.user_id == user.id, EmailToken.purpose == purpose, EmailToken.used_at.is_(None))
        .values(used_at=now)
    )
    raw = secrets.token_urlsafe(32)
    db.add(EmailToken(user_id=user.id, purpose=purpose, token_hash=_hash(raw), expires_at=now + lifetime))
    db.flush()
    return raw


def find(db: Session, raw: str, purpose: str) -> EmailToken | None:
    """The token row whatever its state; the caller decides about used and expired."""
    if not raw or len(raw) > 200:
        return None
    return db.scalar(select(EmailToken).where(EmailToken.token_hash == _hash(raw), EmailToken.purpose == purpose))


def usable(token: EmailToken | None) -> bool:
    return token is not None and token.used_at is None and token.expires_at > datetime.now(timezone.utc)
