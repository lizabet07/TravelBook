import os
from collections import Counter
from datetime import UTC, datetime
from functools import lru_cache
from hashlib import sha256
from threading import Lock
from time import monotonic
from typing import Annotated, Literal
from urllib.parse import urlsplit
from uuid import UUID, uuid4

import jwt
from argon2 import PasswordHasher, exceptions
from fastapi import Header, Request, Response

from app.errors import ApiError, invalid_session

ACCESS_SECONDS = 15 * 60
REFRESH_SECONDS = 7 * 24 * 60 * 60
COOKIE_PATH = "/api/v1/auth"
ISSUER = "TravelBook"
TokenKind = Literal["access", "refresh"]
passwords = PasswordHasher()


def is_local() -> bool:
    return os.getenv("AUTH_ENV") == "local"


def allowed_origins() -> list[str]:
    configured = os.getenv("AUTH_ALLOWED_ORIGINS", "")
    if configured:
        origins = [origin.strip() for origin in configured.split(",") if origin.strip()]
        for origin in origins:
            parts = urlsplit(origin)
            schemes = {"http", "https"} if is_local() else {"https"}
            if (
                parts.scheme not in schemes
                or not parts.hostname
                or parts.username is not None
                or "*" in origin
                or parts.path
                or parts.query
                or parts.fragment
            ):
                raise ValueError("AUTH_ALLOWED_ORIGINS must contain exact origins without paths")
        return origins
    return []


@lru_cache(maxsize=1)
def signing_key() -> bytes:
    try:
        key = bytes.fromhex(os.getenv("AUTH_JWT_SECRET", ""))
    except ValueError:
        key = b""
    if len(key) < 32:
        raise ApiError(503, "auth_unavailable", "Authentication is unavailable")
    return key


@lru_cache(maxsize=1)
def dummy_hash() -> str:
    return passwords.hash(uuid4().hex)


def verify_password(password: str, stored_hash: str | None) -> bool:
    try:
        verified = passwords.verify(stored_hash or dummy_hash(), password)
    except (exceptions.VerificationError, exceptions.InvalidHashError):
        return False
    return verified and stored_hash is not None


def utc_now() -> datetime:
    return datetime.now(UTC)


def issue_token(kind: TokenKind, user_id: int, session_id: UUID, expires_at: datetime) -> str:
    return jwt.encode(
        {
            "iss": ISSUER,
            "aud": f"{ISSUER}:{kind}",
            "sub": str(user_id),
            "sid": str(session_id),
            "jti": uuid4().hex,
            "iat": utc_now(),
            "exp": expires_at,
        },
        signing_key(),
        algorithm="HS256",
    )


def read_token(token: str, kind: TokenKind) -> tuple[int, UUID]:
    if len(token) > 2048:
        raise invalid_session()
    try:
        claims = jwt.decode(
            token,
            signing_key(),
            algorithms=["HS256"],
            issuer=ISSUER,
            audience=f"{ISSUER}:{kind}",
            options={"require": ["iss", "aud", "sub", "sid", "jti", "iat", "exp"]},
        )
        user_id = int(claims["sub"])
        if not 0 < user_id < 2**63:
            raise ValueError("Invalid user ID")
        return user_id, UUID(claims["sid"])
    except (jwt.InvalidTokenError, ValueError, TypeError, AttributeError) as error:
        raise invalid_session() from error


def token_hash(token: str) -> bytes:
    return sha256(token.encode("ascii")).digest()


def cookie_name() -> str:
    return "travelbook_refresh" if is_local() else "__Secure-travelbook_refresh"


def set_refresh_cookie(response: Response, token: str, expires_at: datetime) -> None:
    response.set_cookie(
        cookie_name(),
        token,
        max_age=max(0, int((expires_at - utc_now()).total_seconds())),
        path=COOKIE_PATH,
        secure=not is_local(),
        httponly=True,
        samesite="strict",
    )


def clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        cookie_name(), path=COOKIE_PATH, secure=not is_local(), httponly=True, samesite="strict"
    )


def require_csrf(request: Request, x_csrf_protection: Annotated[str | None, Header()] = None) -> None:
    # A browser cannot send this custom header cross-origin without a successful CORS preflight.
    origin = request.headers.get("origin")
    if x_csrf_protection != "1" or (
        origin is not None and origin not in request.app.state.auth_allowed_origins
    ):
        raise ApiError(403, "csrf_rejected", "Request failed CSRF validation")


class LoginLimiter:
    window_seconds = 60
    attempts_per_source = 10
    max_sources = 10_000
    rejection = "Too many login attempts"

    def __init__(self) -> None:
        self.lock = Lock()
        self.window = -1
        self.counts: Counter[str] = Counter()

    def check(self, source: str) -> None:
        with self.lock:
            now = int(monotonic())
            window, elapsed = divmod(now, self.window_seconds)
            if window != self.window:
                self.window = window
                self.counts.clear()
            if self.counts[source] >= self.attempts_per_source or (
                source not in self.counts and len(self.counts) >= self.max_sources
            ):
                raise ApiError(
                    429, "rate_limited", self.rejection,
                    {"Retry-After": str(self.window_seconds - elapsed)},
                )
            self.counts[source] += 1


class InvitationLimiter(LoginLimiter):
    attempts_per_source = 20
    rejection = "Too many invitation attempts"
