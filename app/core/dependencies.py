from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.exceptions import AppError
from app.core.security import decode_access_token
from app.database.session import get_db
from app.models.models import User

_bearer = HTTPBearer(auto_error=False)


def get_current_user(creds: HTTPAuthorizationCredentials | None = Depends(_bearer), db: Session = Depends(get_db)) -> User:
    if creds is None:
        raise AppError("NOT_AUTHENTICATED", "Sign in to continue.", 401)
    data = decode_access_token(creds.credentials)
    user = db.get(User, data["sub"])
    if user is None or not user.is_active:
        raise AppError("INVALID_TOKEN", "Your session has expired. Sign in again.", 401)
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise AppError("FORBIDDEN", "You don't have access to this.", 403)
    return user
