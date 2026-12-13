from fastapi import APIRouter, Response

from app.dependencies import CurrentUser, DbSession
from app.schemas.auth import ErrorResponse
from app.schemas.common import DatabaseId
from app.schemas.trip_insights import (
    VisitStats,
    CountdownResponse,
)
from app.services import trip_insights


router = APIRouter(
    prefix="/api/v1",
    tags=["Statistics"],
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)


@router.get(
    "/users/me/visit-stats",
    response_model=VisitStats,
)
def get_visit_stats(
    current_user: CurrentUser,
    db: DbSession,
    response: Response,
):
    response.headers["Cache-Control"] = "private, no-store"

    return trip_insights.get_visit_stats(
        db,
        int(current_user.id),
    )


@router.get(
    "/trips/{trip_id}/countdown",
    response_model=CountdownResponse,
)
def get_countdown(
    trip_id: DatabaseId,
    current_user: CurrentUser,
    db: DbSession,
    response: Response,
    timezone: str = "UTC",
):
    response.headers["Cache-Control"] = "private, no-store"

    return trip_insights.get_countdown(
        db,
        int(current_user.id),
        int(trip_id),
        timezone,
    )