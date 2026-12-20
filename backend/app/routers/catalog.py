from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.dependencies import DbSession
from app.photo_storage import MEDIA_TYPES
from app.schemas.auth import ErrorResponse
from app.schemas.catalog import CatalogCityPage, CatalogCountryPage
from app.schemas.common import DatabaseId, Pagination
from app.services import catalog


router = APIRouter(
    prefix="/api/v1",
    tags=["Catalog"],
    responses={
        422: {"model": ErrorResponse, "description": "Invalid request data"},
        503: {"model": ErrorResponse, "description": "Database unavailable"},
    },
)


class CityFilters(Pagination):
    country_id: DatabaseId | None = None


@router.get("/countries")
def list_countries(pagination: Annotated[Pagination, Query()], db: DbSession) -> CatalogCountryPage:
    return catalog.countries(db, pagination)


@router.get("/cities")
def list_cities(filters: Annotated[CityFilters, Query()], db: DbSession) -> CatalogCityPage:
    return catalog.cities(db, filters, filters.country_id)


@router.get(
    "/catalog/photos/{photo_id}/content",
    response_class=Response,
    responses={
        200: {"content": {
            media_type: {"schema": {"type": "string", "format": "binary"}}
            for media_type in MEDIA_TYPES.values()
        }},
        404: {"model": ErrorResponse, "description": "Catalog photo not found"},
    },
)
def photo_content(photo_id: DatabaseId, db: DbSession) -> Response:
    image, media_type, attraction_photo = catalog.photo_content(db, int(photo_id))
    return Response(
        content=image, media_type=media_type,
        headers={
            "Cache-Control": "public, no-cache" if attraction_photo else "public, max-age=3600",
            "X-Content-Type-Options": "nosniff",
        },
    )
