from datetime import UTC, datetime, timedelta
from hmac import compare_digest
from uuid import UUID, uuid4

from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import security
from app.errors import ApiError, invalid_credentials, invalid_session
from app.models import AuthSession, User
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserResponse


def public_user(user: User) -> UserResponse:
    return UserResponse(
        id=str(user.id),
        email=user.email,
        display_name=user.display_name,
        role=user.role,
        created_at=user.created_at.replace(tzinfo=UTC),
    )


def register(db: Session, data: RegisterRequest) -> UserResponse:
    if db.scalar(select(User.id).where(User.email == data.email)) is not None:
        raise ApiError(409, "email_in_use", "Email is already registered")
    try:
        user_id = db.execute(
            text("EXEC dbo.register_travelbook_user :email, :display_name, :password_hash"),
            {
                "email": data.email,
                "display_name": data.display_name,
                "password_hash": security.passwords.hash(data.password.get_secret_value()),
            },
        ).scalar_one()
        result = public_user(db.get_one(User, user_id))
        db.commit()
    except IntegrityError as error:
        db.rollback()
        message = str(error.orig)
        if "uq_users_email" in message and ("2627" in message or "2601" in message):
            raise ApiError(409, "email_in_use", "Email is already registered") from error
        raise
    return result


def issue_pair(session: AuthSession, expiry: datetime) -> tuple[TokenResponse, str, datetime]:
    now = security.utc_now()
    access_expiry = min(expiry, now + timedelta(seconds=security.ACCESS_SECONDS))
    access = security.issue_token("access", session.user_id, session.id, access_expiry)
    refresh = security.issue_token("refresh", session.user_id, session.id, expiry)
    session.refresh_hash = security.token_hash(refresh)
    return TokenResponse(access_token=access, expires_in=int(access_expiry.timestamp()) - int(now.timestamp())), refresh, expiry


def login(db: Session, data: LoginRequest) -> tuple[TokenResponse, str, datetime]:
    user = db.scalar(select(User).where(User.email == data.email))
    password = data.password.get_secret_value()
    if not security.verify_password(password, user.password_hash if user else None) or user is None:
        raise invalid_credentials()
    session_expiry = (security.utc_now() + timedelta(seconds=security.REFRESH_SECONDS)).replace(microsecond=0)
    session = AuthSession(id=uuid4(), user_id=user.id, expires_at=session_expiry.replace(tzinfo=None))
    pair = issue_pair(session, session_expiry)
    db.add(session)
    db.commit()
    return pair


def locked_session(db: Session, user_id: int, session_id: UUID) -> AuthSession | None:
    return db.scalar(
        select(AuthSession)
        .where(AuthSession.id == session_id, AuthSession.user_id == user_id)
        .with_hint(AuthSession, "WITH (UPDLOCK, ROWLOCK)", dialect_name="mssql")
    )


def refresh(db: Session, token: str) -> tuple[TokenResponse, str, datetime]:
    user_id, session_id = security.read_token(token, "refresh")
    session = locked_session(db, user_id, session_id)
    now = security.utc_now().replace(tzinfo=None)
    if session is None or session.revoked_at is not None or session.expires_at <= now:
        raise invalid_session()
    if not compare_digest(session.refresh_hash, security.token_hash(token)):
        session.revoked_at = now
        db.commit()
        raise invalid_session()
    pair = issue_pair(session, session.expires_at.replace(tzinfo=UTC))
    db.commit()
    return pair


def logout(db: Session, token: str | None) -> None:
    if not token:
        return
    try:
        user_id, session_id = security.read_token(token, "refresh")
    except ApiError as error:
        if error.status_code != 401:
            raise
        return
    session = locked_session(db, user_id, session_id)
    if session is not None and session.revoked_at is None:
        session.revoked_at = security.utc_now().replace(tzinfo=None)
        db.commit()


def authenticated_user(db: Session, token: str) -> User:
    user_id, session_id = security.read_token(token, "access")
    user = db.scalar(
        select(User)
        .join(AuthSession)
        .where(
            User.id == user_id,
            AuthSession.id == session_id,
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > security.utc_now().replace(tzinfo=None),
        )
    )
    if user is None:
        raise invalid_session()
    return user
