"""Registration, login, email verification and password reset
(UC-01 to UC-05; FR-01 to FR-06)."""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..deps import get_current_user, host_allows, is_admin_host
from ..enums import Role
from ..models import EmailToken, EmployerProfile, StudentProfile, User
from ..schemas import EmailIn, LinkTokenIn, LoginIn, MessageOut, RegisterIn, ResetPasswordIn, TokenOut, UserOut
from ..security import DUMMY_HASH, create_access_token, hash_password, verify_password
from ..services import tokens
from ..services.email import mailbox_enabled, send_email

router = APIRouter(prefix="/auth", tags=["Authentication"])

NOT_VERIFIED = "Verify your email address before logging in. Check your inbox for the link."
SENT_IF_REGISTERED = "If the address is registered, a link has been sent."


def _app_url() -> str:
    return get_settings().app_url.rstrip("/")


def send_verification(db: Session, user: User) -> None:
    """UC-04 step 1."""
    hours = get_settings().verify_link_hours
    raw = tokens.issue(db, user, "verify", timedelta(hours=hours))
    send_email(
        db, user.email, "Confirm your SkillBridge email address",
        f"Hello {user.full_name},\n\n"
        f"Please confirm that this is your email address by opening this link:\n\n"
        f"{_app_url()}/verify-email?token={raw}\n\n"
        f"The link works for {hours} hours. If you did not create a SkillBridge account, ignore this email.\n",
    )


@router.post("/register", response_model=UserOut, status_code=201)
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db)):
    """FR-01. Administrator accounts cannot be created here (the role is validated).
    FR-05: the account can log in once its email address is verified."""
    if is_admin_host(request):
        raise HTTPException(403, "Registration is not available on the administrator site")
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "Email already registered")

    user = User(
        email=email,
        password_hash=hash_password(body.password),
        full_name=body.full_name,
        role=Role(body.role),
    )
    if user.role == Role.student:
        user.student_profile = StudentProfile()
    else:
        user.employer_profile = EmployerProfile(company_name=body.company_name)
    db.add(user)
    try:
        db.flush()
    except IntegrityError:  # two requests with the same email at the same time
        db.rollback()
        raise HTTPException(409, "Email already registered")
    send_verification(db, user)  # commits the user and the email together
    return user


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    """FR-02. One generic message for an unknown email and a wrong password."""
    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    password_ok = verify_password(body.password, user.password_hash if user else DUMMY_HASH)
    if user is None or not password_ok:
        raise HTTPException(401, "Invalid email or password")
    if not host_allows(user.role, request):  # wrong entry point: same message, reveals nothing
        raise HTTPException(401, "Invalid email or password")
    if not user.is_active:
        raise HTTPException(403, "This account is suspended")
    if user.email_verified_at is None:  # only after a correct password, so it reveals nothing to others
        raise HTTPException(403, NOT_VERIFIED)
    return TokenOut(access_token=create_access_token(user), role=user.role, full_name=user.full_name)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


# ---------- UC-04 Verify Email Address ----------
@router.post("/verify-email", response_model=MessageOut)
def verify_email(body: LinkTokenIn, db: Session = Depends(get_db)):
    token = tokens.find(db, body.token, "verify")
    user = db.get(User, token.user_id) if token else None
    if user is not None and user.email_verified_at is not None:
        return MessageOut(message="Your email address is already verified. You can log in.")  # flow 3b
    if user is None or not tokens.usable(token):
        raise HTTPException(400, "This link is invalid or has expired. Ask for a new one.")  # flow 3a
    now = datetime.now(timezone.utc)
    token.used_at = now
    user.email_verified_at = now
    db.commit()
    return MessageOut(message="Your email address is verified. You can log in now.")


@router.post("/resend-verification", response_model=MessageOut, status_code=202)
def resend_verification(body: EmailIn, db: Session = Depends(get_db)):
    """Flow 2a. The same answer whatever the address, so registered addresses are not revealed."""
    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    if user and user.email_verified_at is None and user.is_active and not tokens.recently_sent(db, user, "verify"):
        send_verification(db, user)
    return MessageOut(message=SENT_IF_REGISTERED)


# ---------- UC-05 Reset Password ----------
@router.post("/forgot-password", response_model=MessageOut, status_code=202)
def forgot_password(body: EmailIn, db: Session = Depends(get_db)):
    """Steps 1 to 3 and flow 1a: the same neutral answer, registered or not."""
    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    if user and user.is_active and not tokens.recently_sent(db, user, "reset"):
        minutes = get_settings().reset_link_minutes
        raw = tokens.issue(db, user, "reset", timedelta(minutes=minutes))
        send_email(
            db, user.email, "Reset your SkillBridge password",
            f"Hello {user.full_name},\n\n"
            f"Someone asked to reset the password of your SkillBridge account. To choose a new password, open:\n\n"
            f"{_app_url()}/reset-password?token={raw}\n\n"
            f"The link works once, for {minutes} minutes. If it was not you, ignore this email: "
            f"your password stays the same.\n",
        )
    return MessageOut(message=SENT_IF_REGISTERED)


@router.post("/reset-password", response_model=MessageOut)
def reset_password(body: ResetPasswordIn, db: Session = Depends(get_db)):
    """Steps 4 to 6: a new password, the link used up, and every earlier login token refused."""
    token = tokens.find(db, body.token, "reset")
    user = db.get(User, token.user_id) if token else None
    if user is None or not tokens.usable(token) or not user.is_active:
        raise HTTPException(400, "This link is invalid, expired or already used. Ask for a new one.")  # flow 4a
    now = datetime.now(timezone.utc)
    user.password_hash = hash_password(body.password)
    user.token_version = (user.token_version or 0) + 1
    if user.email_verified_at is None:  # opening the emailed link proves the address too
        user.email_verified_at = now
    db.execute(
        update(EmailToken).where(EmailToken.user_id == user.id, EmailToken.purpose == "reset", EmailToken.used_at.is_(None))
        .values(used_at=now)
    )
    db.commit()
    return MessageOut(message="Your password has been changed. Log in with the new password.")


@router.get("/options")
def options():
    """Tells the web client where emails can be read on a local machine: the built-in development
    mailbox when there is no SMTP server, or a local mail catcher such as Mailpit."""
    return {"dev_mailbox": mailbox_enabled(), "mail_viewer_url": get_settings().mail_viewer_url.strip() or None}
