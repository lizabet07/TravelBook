from typing import Annotated

from fastapi import APIRouter, Query, Request, Response

from app.dependencies import CurrentUser, DbSession
from app.schemas.auth import ErrorResponse
from app.schemas.collaboration import (
    InvitationAccept, InvitationCreate, InvitationCreated, InvitationPage, MemberPage,
    MemberResponse, MemberRoleUpdate, MembershipAccepted,
)
from app.schemas.common import DatabaseId, Pagination
from app.services import collaboration


router = APIRouter(
    prefix="/api/v1",
    tags=["Trip collaboration"],
    responses={
        401: {"model": ErrorResponse, "description": "Authentication required"},
        403: {"model": ErrorResponse, "description": "Insufficient trip permissions"},
        404: {"model": ErrorResponse, "description": "Trip, invitation or member not available"},
        422: {"model": ErrorResponse, "description": "Invalid request data"},
        503: {"model": ErrorResponse, "description": "Service unavailable"},
    },
)
RATE_LIMITED = {"model": ErrorResponse, "description": "Too many invitation requests"}
CONFLICT = {"model": ErrorResponse, "description": "Conflict with current membership or invitation state"}


@router.post("/trips/{trip_id}/invitations", status_code=201, responses={429: RATE_LIMITED})
def create_invitation(
    trip_id: DatabaseId, data: InvitationCreate, db: DbSession, user: CurrentUser, response: Response,
) -> InvitationCreated:
    response.headers["Cache-Control"] = "private, no-store"
    return collaboration.create_invitation(db, user.id, int(trip_id), data)


@router.get("/trips/{trip_id}/invitations")
def list_invitations(
    trip_id: DatabaseId, pagination: Annotated[Pagination, Query()],
    db: DbSession, user: CurrentUser, response: Response,
) -> InvitationPage:
    response.headers["Cache-Control"] = "private, no-store"
    return collaboration.list_invitations(db, user.id, int(trip_id), pagination)


@router.delete("/trips/{trip_id}/invitations/{invitation_id}", status_code=204, responses={409: CONFLICT})
def revoke_invitation(trip_id: DatabaseId, invitation_id: DatabaseId, db: DbSession, user: CurrentUser) -> Response:
    collaboration.revoke_invitation(db, user.id, int(trip_id), int(invitation_id))
    return Response(status_code=204)


@router.post("/trip-invitations/accept", responses={409: CONFLICT, 429: RATE_LIMITED})
def accept_invitation(
    data: InvitationAccept, db: DbSession, user: CurrentUser, request: Request, response: Response,
) -> MembershipAccepted:
    request.app.state.invitation_limiter.check(str(user.id))
    response.headers["Cache-Control"] = "private, no-store"
    return collaboration.accept_invitation(db, user.id, data.token.get_secret_value())


@router.get("/trips/{trip_id}/members")
def list_members(
    trip_id: DatabaseId, pagination: Annotated[Pagination, Query()],
    db: DbSession, user: CurrentUser, response: Response,
) -> MemberPage:
    response.headers["Cache-Control"] = "private, no-store"
    return collaboration.list_members(db, user.id, int(trip_id), pagination)


@router.delete("/trips/{trip_id}/members/me", status_code=204, responses={409: CONFLICT})
def leave_trip(trip_id: DatabaseId, db: DbSession, user: CurrentUser) -> Response:
    collaboration.leave_trip(db, user.id, int(trip_id))
    return Response(status_code=204)


@router.patch("/trips/{trip_id}/members/{user_id}", responses={409: CONFLICT})
def update_member(
    trip_id: DatabaseId, user_id: DatabaseId, data: MemberRoleUpdate,
    db: DbSession, user: CurrentUser, response: Response,
) -> MemberResponse:
    response.headers["Cache-Control"] = "private, no-store"
    return collaboration.update_member(db, user.id, int(trip_id), int(user_id), data.role)


@router.delete("/trips/{trip_id}/members/{user_id}", status_code=204, responses={409: CONFLICT})
def remove_member(trip_id: DatabaseId, user_id: DatabaseId, db: DbSession, user: CurrentUser) -> Response:
    collaboration.remove_member(db, user.id, int(trip_id), int(user_id))
    return Response(status_code=204)
