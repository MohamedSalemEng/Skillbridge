"""Registration, login and the current user (UC-01, UC-02, UC-03; FR-01 to FR-04)."""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user, host_allows, is_admin_host
from ..enums import Role
from ..models import EmployerProfile, StudentProfile, User
from ..schemas import LoginIn, RegisterIn, TokenOut, UserOut
from ..security import DUMMY_HASH, create_access_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserOut, status_code=201)
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db)):
    """FR-01. Administrator accounts cannot be created here (the role is validated)."""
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
        db.commit()
    except IntegrityError:  # two requests with the same email at the same time
        db.rollback()
        raise HTTPException(409, "Email already registered")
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
    return TokenOut(access_token=create_access_token(user), role=user.role, full_name=user.full_name)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user
