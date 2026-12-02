from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import ApiError, invalid_session
from app.models import User
from app.services.auth import authenticated_user


DbSession = Annotated[Session, Depends(get_db)]
bearer = HTTPBearer(auto_error=False, bearerFormat="JWT")


def current_user(
    db: DbSession, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
) -> User:
    if credentials is None:
        raise invalid_session()
    return authenticated_user(db, credentials.credentials)


def require_admin(user: Annotated[User, Depends(current_user)]) -> User:
    if user.role != "admin":
        raise ApiError(403, "forbidden", "Administrator role required")
    return user
