from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.dependencies import DbSession, require_admin
from app.schemas.attractions import AttractionCreate, AttractionPage, AttractionPatch, AttractionResponse
from app.schemas.auth import ErrorResponse
from app.schemas.common import DatabaseId, GeographicFilters
from app.services import attractions


router = APIRouter(
    prefix="/api/v1/attractions",
    tags=["Attractions"],
    responses={
        422: {"model": ErrorResponse, "description": "Invalid request data"},
        503: {"model": ErrorResponse, "description": "Database unavailable"},
    },
)
ADMIN_ERRORS = {
    401: {"model": ErrorResponse, "description": "Authentication required"},
    403: {"model": ErrorResponse, "description": "Administrator role required"},
}
NOT_FOUND = {404: {"model": ErrorResponse, "description": "Attraction not found"}}


@router.get("")
def list_attractions(filters: Annotated[GeographicFilters, Query()], db: DbSession) -> AttractionPage:
    return attractions.list_attractions(db, filters)


@router.get("/{attraction_id}", responses=NOT_FOUND)
def get_attraction(attraction_id: DatabaseId, db: DbSession) -> AttractionResponse:
    return attractions.get_attraction(db, int(attraction_id))


@router.post("", status_code=201, dependencies=[Depends(require_admin)], responses=ADMIN_ERRORS)
def create_attraction(data: AttractionCreate, db: DbSession) -> AttractionResponse:
    return attractions.create_attraction(db, data)


@router.patch(
    "/{attraction_id}", dependencies=[Depends(require_admin)], responses=ADMIN_ERRORS | NOT_FOUND
)
def update_attraction(attraction_id: DatabaseId, data: AttractionPatch, db: DbSession) -> AttractionResponse:
    return attractions.update_attraction(db, int(attraction_id), data)


@router.delete(
    "/{attraction_id}", status_code=204, dependencies=[Depends(require_admin)], responses=ADMIN_ERRORS | NOT_FOUND
)
def delete_attraction(attraction_id: DatabaseId, db: DbSession) -> Response:
    attractions.delete_attraction(db, int(attraction_id))
    return Response(status_code=204)
