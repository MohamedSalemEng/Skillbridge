"""Authentication and role-based authorization dependencies (enforced on the server)."""
import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .enums import Role
from .models import User
from .security import decode_access_token

_bearer = HTTPBearer(auto_error=False)


def request_host(request: Request) -> str:
    """Host name the browser used, without the port (for example "admin.localhost")."""
    return request.headers.get("host", "").split(":")[0].strip().lower()


def is_admin_host(request: Request) -> bool:
    admin_host = get_settings().admin_host.strip().lower()
    return bool(admin_host) and request_host(request) == admin_host


def host_allows(role: Role, request: Request) -> bool:
    """With an admin host configured, administrators belong on it and nobody else does."""
    if not get_settings().admin_host.strip():
        return True
    return (role == Role.admin) == is_admin_host(request)


def get_current_user(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> User:
    """401 for a missing, invalid or expired token."""
    if creds is None:
        raise HTTPException(401, "Not authenticated")
    try:
        payload = decode_access_token(creds.credentials)
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(401, "Invalid or expired token")
    user = db.get(User, user_id)
    if user is None or not user.is_active or not host_allows(user.role, request):
        raise HTTPException(401, "Invalid or expired token")
    # A token issued before the password was reset no longer works (FR-06).
    if payload.get("ver", 0) != (user.token_version or 0):
        raise HTTPException(401, "Invalid or expired token")
    return user


def require_roles(*roles: Role):
    """403 when the logged-in user's role is not allowed."""

    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(403, "You do not have permission to do this")
        return user

    return checker


require_student = require_roles(Role.student)
require_employer = require_roles(Role.employer)
require_admin = require_roles(Role.admin)
