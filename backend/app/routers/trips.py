from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.dependencies import DbSession, current_user
from app.models import User
from app.schemas.auth import ErrorResponse
from app.schemas.common import DatabaseId
from app.schemas.trips import TripCreate, TripFilters, TripPage, TripPatch, TripResponse
from app.services import trips


router = APIRouter(
    prefix="/api/v1/trips",
    tags=["Trips"],
    responses={
        401: {"model": ErrorResponse, "description": "Authentication required"},
        422: {"model": ErrorResponse, "description": "Invalid request data"},
        503: {"model": ErrorResponse, "description": "Database unavailable"},
    },
)
CurrentUser = Annotated[User, Depends(current_user)]
NOT_FOUND = {"model": ErrorResponse, "description": "Trip not found"}


@router.get("")
def list_trips(filters: Annotated[TripFilters, Query()], db: DbSession, user: CurrentUser) -> TripPage:
    return trips.list_trips(db, user.id, filters)


@router.post("", status_code=201)
def create_trip(data: TripCreate, db: DbSession, user: CurrentUser) -> TripResponse:
    return trips.create_trip(db, user.id, data)


@router.get("/{trip_id}", responses={404: NOT_FOUND})
def get_trip(trip_id: DatabaseId, db: DbSession, user: CurrentUser) -> TripResponse:
    return trips.trip_response(trips.owned_trip(db, user.id, int(trip_id)))


@router.patch(
    "/{trip_id}",
    responses={404: NOT_FOUND, 409: {"model": ErrorResponse, "description": "Conflict with trip data"}},
)
def update_trip(trip_id: DatabaseId, data: TripPatch, db: DbSession, user: CurrentUser) -> TripResponse:
    return trips.update_trip(db, user.id, int(trip_id), data)


@router.delete("/{trip_id}", status_code=204, responses={404: NOT_FOUND})
def delete_trip(trip_id: DatabaseId, db: DbSession, user: CurrentUser) -> Response:
    trips.delete_trip(db, user.id, int(trip_id))
    return Response(status_code=204)
