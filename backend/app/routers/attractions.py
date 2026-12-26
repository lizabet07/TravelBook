from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile
from pydantic import HttpUrl

from app.dependencies import DbSession, require_admin
from app.schemas.attractions import AttractionCreate, AttractionPage, AttractionPatch, AttractionResponse
from app.schemas.auth import ErrorResponse
from app.schemas.catalog import CatalogPhotoResponse, MAX_THUMBNAIL_BYTES, ManualPhotoLicense
from app.schemas.common import AttractionCatalogFilters, DatabaseId
from app.services import attractions, catalog_photo_admin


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
def list_attractions(filters: Annotated[AttractionCatalogFilters, Query()], db: DbSession) -> AttractionPage:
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


@router.put(
    "/{attraction_id}/photo", dependencies=[Depends(require_admin)],
    responses=ADMIN_ERRORS | NOT_FOUND | {
        413: {"model": ErrorResponse, "description": "Image size or dimensions exceed the limit"},
        415: {"model": ErrorResponse, "description": "Invalid or unsupported image format"},
    },
)
def put_attraction_photo(
    attraction_id: DatabaseId,
    db: DbSession,
    file: Annotated[UploadFile, File()],
    author: Annotated[str, Form(min_length=1, max_length=1024)],
    source_url: Annotated[HttpUrl, Form()],
    license_code: Annotated[ManualPhotoLicense, Form()],
    credit: Annotated[str | None, Form(max_length=2048)] = None,
) -> CatalogPhotoResponse:
    return catalog_photo_admin.put_photo(
        db, int(attraction_id), file.file.read(MAX_THUMBNAIL_BYTES + 1), file.content_type,
        author=author, source_url=source_url, license_code=license_code, credit=credit,
    )


@router.delete(
    "/{attraction_id}/photo", status_code=204,
    dependencies=[Depends(require_admin)], responses=ADMIN_ERRORS | NOT_FOUND,
)
def delete_attraction_photo(attraction_id: DatabaseId, db: DbSession) -> Response:
    catalog_photo_admin.delete_photo(db, int(attraction_id))
    return Response(status_code=204)
