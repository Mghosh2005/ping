from typing import Optional
import uuid

from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import decode_token
from app.db.session import get_db
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=False)

ADMIN_ROLES = {"SUPER_ADMIN", "DATA_ADMIN", "SUPPORT_ADMIN"}


def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    token = None
    if credentials and credentials.credentials:
        token = credentials.credentials
    elif "ping_access_token" in request.cookies:
        token = request.cookies["ping_access_token"]

    if not token:
        raise UnauthorizedError("Missing authentication token")

    try:
        payload = decode_token(token)
    except ValueError as exc:
        raise UnauthorizedError("Invalid or expired authentication token") from exc

    sub = payload.get("sub")
    if not sub:
        raise UnauthorizedError("Token subject missing")

    user: Optional[User] = None
    try:
        uid = uuid.UUID(str(sub))
        user = db.query(User).filter(User.id == uid).first()
    except ValueError:
        user = db.query(User).filter(User.supabase_uid == str(sub)).first()

    if not user or not user.is_active:
        raise UnauthorizedError("User account not found or deactivated")

    return user


def require_verified_user(user: User = Depends(get_current_user)) -> User:
    if not user.is_verified:
        raise ForbiddenError("Please verify your email address before continuing")
    return user


def require_admin(allowed_roles: Optional[set[str]] = None):
    roles = allowed_roles or ADMIN_ROLES

    def _checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise ForbiddenError("Insufficient administrative privileges")
        return user

    return _checker
