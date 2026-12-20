from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.dependencies import CurrentUser, DbSession
from app.schemas.auth import ErrorResponse
from app.schemas.common import DatabaseId
from app.schemas.packing_items import (
    PackingItemCreate,
    PackingItemUpdate,
    PackingItemFilters,
    PackingItemResponse,
    PackingItemPage,
)
from app.services import packing_items


router = APIRouter(
    prefix="/api/v1/trips/{trip_id}/packing-items",
    tags=["Packing List"],
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)


@router.get("", response_model=PackingItemPage)
def get_packing_items(
    trip_id: DatabaseId,
    filters: Annotated[PackingItemFilters, Query()],
    current_user: CurrentUser,
    db: DbSession,
    response: Response,
):
    response.headers["Cache-Control"] = "private, no-store"

    return packing_items.list_packing_items(
        db,
        int(current_user.id),
        int(trip_id),
        filters,
    )


@router.post(
    "",
    response_model=PackingItemResponse,
    status_code=201,
)
def create_packing_item(
    trip_id: DatabaseId,
    data: PackingItemCreate,
    current_user: CurrentUser,
    db: DbSession,
):
    return packing_items.create_packing_item(
        db,
        int(current_user.id),
        int(trip_id),
        data,
    )


@router.patch(
    "/{item_id}",
    response_model=PackingItemResponse,
)
def update_packing_item(
    trip_id: DatabaseId,
    item_id: DatabaseId,
    data: PackingItemUpdate,
    current_user: CurrentUser,
    db: DbSession,
):
    return packing_items.update_packing_item(
        db,
        int(current_user.id),
        int(trip_id),
        int(item_id),
        data,
    )


@router.delete("/{item_id}", status_code=204)
def delete_packing_item(
    trip_id: DatabaseId,
    item_id: DatabaseId,
    current_user: CurrentUser,
    db: DbSession,
):
    packing_items.delete_packing_item(
        db,
        int(current_user.id),
        int(trip_id),
        int(item_id),
    )

    return Response(status_code=204)