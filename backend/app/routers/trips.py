from typing import Annotated

from fastapi import APIRouter, Header, Query, Response

from app.dependencies import CurrentUser, DbSession, PhotoStore
from app.schemas.auth import ErrorResponse
from app.schemas.common import DatabaseId
from app.schemas.trips import TripCreate, TripFilters, TripPage, TripPatch, TripResponse
from app.services import trips
from app.services.trip_pdf import export_trip_pdf


router = APIRouter(
    prefix="/api/v1/trips",
    tags=["Trips"],
    responses={
        401: {"model": ErrorResponse, "description": "Authentication required"},
        422: {"model": ErrorResponse, "description": "Invalid request data"},
        503: {"model": ErrorResponse, "description": "Database unavailable"},
    },
)
NOT_FOUND = {"model": ErrorResponse, "description": "Trip not found"}
FORBIDDEN = {"model": ErrorResponse, "description": "Insufficient trip permissions"}
VERSION_HEADER = {"ETag": {"schema": {"type": "string"}, "description": "Opaque trip version"}}


def versioned_response(response: Response, result: tuple[TripResponse, str]) -> TripResponse:
    trip, etag = result
    response.headers["ETag"] = etag
    response.headers["Cache-Control"] = "private, no-store"
    return trip


@router.get("")
def list_trips(filters: Annotated[TripFilters, Query()], db: DbSession, user: CurrentUser, response: Response) -> TripPage:
    response.headers["Cache-Control"] = "private, no-store"
    return trips.list_trips(db, user.id, filters)


@router.post("", status_code=201, responses={201: {"headers": VERSION_HEADER}})
def create_trip(data: TripCreate, db: DbSession, user: CurrentUser, response: Response) -> TripResponse:
    return versioned_response(response, trips.create_trip(db, user.id, data))


@router.get("/{trip_id}", responses={200: {"headers": VERSION_HEADER}, 404: NOT_FOUND})
def get_trip(trip_id: DatabaseId, db: DbSession, user: CurrentUser, response: Response) -> TripResponse:
    return versioned_response(response, trips.get_trip(db, user.id, int(trip_id)))


@router.patch(
    "/{trip_id}",
    responses={
        200: {"headers": VERSION_HEADER}, 403: FORBIDDEN, 404: NOT_FOUND,
        409: {"model": ErrorResponse, "description": "Conflict with trip data"},
        412: {"model": ErrorResponse, "description": "Trip version has changed"},
        428: {"model": ErrorResponse, "description": "If-Match header is required"},
    },
)
def update_trip(
    trip_id: DatabaseId, data: TripPatch, db: DbSession, user: CurrentUser, response: Response,
    if_match: Annotated[str | None, Header()] = None,
) -> TripResponse:
    return versioned_response(response, trips.update_trip(db, user.id, int(trip_id), data, if_match))


@router.delete("/{trip_id}", status_code=204, responses={403: FORBIDDEN, 404: NOT_FOUND})
def delete_trip(trip_id: DatabaseId, db: DbSession, user: CurrentUser, storage: PhotoStore) -> Response:
    trips.delete_trip(db, storage, user.id, int(trip_id))
    return Response(status_code=204)


@router.get(
    "/{trip_id}/export/pdf",
    response_class=Response,
    responses={
        200: {"content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}}},
        404: NOT_FOUND,
    },
)
def download_trip_pdf(trip_id: DatabaseId, db: DbSession, user: CurrentUser) -> Response:
    trip_number = int(trip_id)
    return Response(
        export_trip_pdf(db, user.id, trip_number),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="travelbook-trip-{trip_number}.pdf"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
