
from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.dependencies import CurrentUser, DbSession
from app.schemas.auth import ErrorResponse
from app.schemas.common import DatabaseId
from app.schemas.plan_items import (
    PlanItemCreate,
    PlanItemFilters,
    PlanItemPage,
    PlanItemPatch,
    PlanItemResponse,
)
from app.services import plan_items


router = APIRouter(
    prefix="/api/v1/trips/{trip_id}/plan-items",
    tags=["Trip Plan"],
    responses={
        401: {"model": ErrorResponse, "description": "Authentication required"},
        422: {"model": ErrorResponse, "description": "Invalid request data"},
        503: {"model": ErrorResponse, "description": "Database unavailable"},
    },
)

FORBIDDEN = {
    "model": ErrorResponse,
    "description": "Insufficient trip permissions",
}

NOT_FOUND = {
    "model": ErrorResponse,
    "description": "Trip or plan item not found",
}


@router.get("", responses={403: FORBIDDEN, 404: NOT_FOUND})
def list_plan_items(
    trip_id: DatabaseId,
    filters: Annotated[PlanItemFilters, Query()],
    db: DbSession,
    user: CurrentUser,
    response: Response,
) -> PlanItemPage:
    response.headers["Cache-Control"] = "private, no-store"
    return plan_items.list_plan_items(
        db, user.id, int(trip_id), filters
    )


@router.post(
    "",
    status_code=201,
    responses={403: FORBIDDEN, 404: NOT_FOUND},
)
def create_plan_item(
    trip_id: DatabaseId,
    data: PlanItemCreate,
    db: DbSession,
    user: CurrentUser,
) -> PlanItemResponse:
    return plan_items.create_plan_item(
        db, user.id, int(trip_id), data
    )


@router.patch(
    "/{item_id}",
    responses={403: FORBIDDEN, 404: NOT_FOUND},
)
def update_plan_item(
    trip_id: DatabaseId,
    item_id: DatabaseId,
    data: PlanItemPatch,
    db: DbSession,
    user: CurrentUser,
) -> PlanItemResponse:
    return plan_items.update_plan_item(
        db, user.id, int(trip_id), int(item_id), data
    )


@router.delete(
    "/{item_id}",
    status_code=204,
    responses={403: FORBIDDEN, 404: NOT_FOUND},
)
def delete_plan_item(
    trip_id: DatabaseId,
    item_id: DatabaseId,
    db: DbSession,
    user: CurrentUser,
) -> Response:
    plan_items.delete_plan_item(
        db, user.id, int(trip_id), int(item_id)
    )
    return Response(status_code=204)
