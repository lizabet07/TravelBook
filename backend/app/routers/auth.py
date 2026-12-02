from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response

from app import security
from app.dependencies import DbSession, current_user
from app.errors import invalid_session
from app.models import User
from app.schemas.auth import ErrorResponse, LoginRequest, RegisterRequest, TokenResponse, UserResponse
from app.services import auth


router = APIRouter(
    prefix="/api/v1",
    tags=["Authentication"],
    responses={
        422: {"model": ErrorResponse, "description": "Invalid request data"},
        503: {"model": ErrorResponse, "description": "Authentication or database unavailable"},
    },
)
UNAUTHORIZED = {"model": ErrorResponse, "description": "Invalid credentials or session"}
CSRF_REJECTED = {"model": ErrorResponse, "description": "Missing CSRF header or origin not allowed"}


@router.post(
    "/auth/register",
    status_code=201,
    responses={409: {"model": ErrorResponse, "description": "Email already registered"}},
)
def register(data: RegisterRequest, db: DbSession) -> UserResponse:
    return auth.register(db, data)


@router.post(
    "/auth/login",
    dependencies=[Depends(security.require_csrf)],
    responses={
        401: UNAUTHORIZED,
        403: CSRF_REJECTED,
        429: {
            "model": ErrorResponse,
            "description": "Too many login attempts",
            "headers": {"Retry-After": {"schema": {"type": "integer"}}},
        },
    },
)
def login(data: LoginRequest, request: Request, response: Response, db: DbSession) -> TokenResponse:
    source = request.client.host if request.client else "unknown"
    request.app.state.login_limiter.check(source)
    result, refresh, expiry = auth.login(db, data)
    security.set_refresh_cookie(response, refresh, expiry)
    response.headers["Cache-Control"] = "no-store"
    return result


@router.post(
    "/auth/refresh",
    dependencies=[Depends(security.require_csrf)],
    responses={401: UNAUTHORIZED, 403: CSRF_REJECTED},
)
def refresh(request: Request, response: Response, db: DbSession) -> TokenResponse:
    token = request.cookies.get(security.cookie_name())
    if not token:
        raise invalid_session()
    result, replacement, expiry = auth.refresh(db, token)
    security.set_refresh_cookie(response, replacement, expiry)
    response.headers["Cache-Control"] = "no-store"
    return result


@router.post(
    "/auth/logout",
    status_code=204,
    dependencies=[Depends(security.require_csrf)],
    responses={403: CSRF_REJECTED},
)
def logout(request: Request, db: DbSession) -> Response:
    auth.logout(db, request.cookies.get(security.cookie_name()))
    response = Response(status_code=204, headers={"Cache-Control": "no-store"})
    security.clear_refresh_cookie(response)
    return response


@router.get("/users/me", responses={401: UNAUTHORIZED})
def me(user: Annotated[User, Depends(current_user)], response: Response) -> UserResponse:
    response.headers["Cache-Control"] = "no-store"
    return auth.public_user(user)
