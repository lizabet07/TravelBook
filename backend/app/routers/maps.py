from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.dependencies import CurrentUser, DbSession
from app.schemas.auth import ErrorResponse
from app.schemas.common import DatabaseId, Pagination
from app.schemas.maps import TripMap, UserMap
from app.services import maps


router = APIRouter(
    prefix="/api/v1",
    tags=["Maps"],
    responses={
        401: {"model": ErrorResponse, "description": "Authentication required"},
        422: {"model": ErrorResponse, "description": "Invalid request data"},
        503: {"model": ErrorResponse, "description": "Database unavailable"},
    },
)


@router.get("/users/me/map")
def user_map(db: DbSession, user: CurrentUser, response: Response) -> UserMap:
    response.headers["Cache-Control"] = "private, no-store"
    return maps.user_map(db, user.id)


@router.get(
    "/trips/{trip_id}/map",
    responses={404: {"model": ErrorResponse, "description": "Trip not found"}},
)
def trip_map(
    trip_id: DatabaseId,
    pagination: Annotated[Pagination, Query()],
    db: DbSession,
    user: CurrentUser,
    response: Response,
) -> TripMap:
    response.headers["Cache-Control"] = "private, no-store"
    return maps.trip_map(db, user.id, int(trip_id), pagination)
