"""Sending email (FR-05, FR-06).

Every email is recorded in sent_emails. When SMTP_HOST is set, it is also sent through that server in a
background thread, so a slow mail server does not slow down the request. Without SMTP_HOST the record is
all there is: the development mailbox (/dev/mailbox) shows it, so verification and reset can be tried
locally without an email account.
"""
import logging
import smtplib
import threading
from email.message import EmailMessage

from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import SessionLocal
from ..models import SentEmail

log = logging.getLogger("skillbridge.email")


def mailbox_enabled() -> bool:
    s = get_settings()
    return s.dev_mailbox and not s.smtp_host.strip()


def _deliver(email_id: int, to: str, subject: str, body: str) -> None:
    s = get_settings()
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = s.smtp_from, to, subject
    msg.set_content(body)
    try:
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=15) as smtp:
            if s.smtp_starttls:
                smtp.starttls()
            if s.smtp_user:
                smtp.login(s.smtp_user, s.smtp_password)
            smtp.send_message(msg)
    except (OSError, smtplib.SMTPException) as exc:
        log.warning("Email %s to %s was not delivered: %s", email_id, to, exc)
        return
    with SessionLocal() as db:
        row = db.get(SentEmail, email_id)
        if row:
            row.delivered = True
            db.commit()


def send_email(db: Session, to: str, subject: str, body: str) -> None:
    """Records the email and commits; then sends it if an SMTP server is configured."""
    row = SentEmail(to_address=to, subject=subject[:200], body=body)
    db.add(row)
    db.commit()
    if get_settings().smtp_host.strip():
        threading.Thread(target=_deliver, args=(row.id, to, subject, body), daemon=True).start()
    else:
        log.info("Email to %s (development mailbox): %s", to, subject)
