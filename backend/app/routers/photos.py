from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Query, Request, Response
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from app.dependencies import CurrentUser, DbSession, PhotoStore
from app.errors import ApiError
from app.photo_storage import MAX_PHOTO_BYTES, MEDIA_TYPES
from app.schemas.auth import ErrorResponse
from app.schemas.common import DatabaseId, Pagination
from app.schemas.photos import PhotoPage, PhotoResponse
from app.services import photos


MAX_MULTIPART_BYTES = MAX_PHOTO_BYTES + 64 * 1024
PRIVATE_RESPONSE_HEADERS = {"Cache-Control": "private, no-store"}
router = APIRouter(
    prefix="/api/v1/trips/{trip_id}/photos",
    tags=["Trip photos"],
    responses={
        401: {"model": ErrorResponse, "description": "Authentication required"},
        403: {"model": ErrorResponse, "description": "Trip owner required"},
        404: {"model": ErrorResponse, "description": "Trip or photo not found"},
        422: {"model": ErrorResponse, "description": "Invalid request data"},
        503: {"model": ErrorResponse, "description": "Database or storage unavailable"},
    },
)


async def limited_body(request: Request) -> AsyncIterator[bytes]:
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > MAX_MULTIPART_BYTES:
            raise ApiError(413, "photo_too_large", "A photo may contain at most 10 MiB")
        yield chunk


async def read_upload(request: Request) -> tuple[bytes, str | None]:
    media_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
    if media_type != "multipart/form-data":
        raise ApiError(422, "invalid_photo_upload", "Expected multipart/form-data with a file")
    parser = MultiPartParser(
        request.headers, limited_body(request), max_files=1, max_fields=1, max_part_size=4096
    )
    try:
        form = await parser.parse()
    except MultiPartException as error:
        raise ApiError(422, "invalid_photo_upload", "Invalid multipart upload") from error
    try:
        upload = form.get("file")
        caption = form.get("caption")
        if (
            not isinstance(upload, UploadFile)
            or set(form) - {"file", "caption"}
            or len(form.multi_items()) != len(form)
        ):
            raise ApiError(422, "invalid_photo_upload", "Provide a file and an optional caption")
        if caption is not None and (
            not isinstance(caption, str) or len(caption.encode("utf-16-le")) > 480
        ):
            raise ApiError(422, "invalid_photo_caption", "Caption exceeds the 240 character limit")
        if upload.size is not None and upload.size > MAX_PHOTO_BYTES:
            raise ApiError(413, "photo_too_large", "A photo may contain at most 10 MiB")
        return await upload.read(MAX_PHOTO_BYTES + 1), caption
    finally:
        await form.close()


@router.get("")
def list_photos(
    trip_id: DatabaseId, pagination: Annotated[Pagination, Query()],
    db: DbSession, user: CurrentUser, response: Response,
) -> PhotoPage:
    response.headers.update(PRIVATE_RESPONSE_HEADERS)
    return photos.list_photos(db, user.id, int(trip_id), pagination)


@router.post(
    "",
    status_code=201,
    responses={
        413: {"model": ErrorResponse, "description": "Photo exceeds byte or decoded pixel limit"},
        415: {"model": ErrorResponse, "description": "Invalid or unsupported image format"},
    },
    openapi_extra={"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
        "type": "object",
        "required": ["file"],
        "properties": {
            "file": {"type": "string", "format": "binary"},
            "caption": {"type": "string", "maxLength": 240},
        },
    }}}}},
)
async def upload_photo(
    trip_id: DatabaseId, request: Request, response: Response, db: DbSession,
    user: CurrentUser, storage: PhotoStore,
) -> PhotoResponse:
    data, caption = await read_upload(request)
    result = await run_in_threadpool(photos.upload_photo, db, storage, user.id, int(trip_id), data, caption)
    response.headers.update(PRIVATE_RESPONSE_HEADERS)
    return result


@router.get(
    "/{photo_id}/content",
    response_class=Response,
    responses={200: {"content": {
        media_type: {"schema": {"type": "string", "format": "binary"}}
        for media_type in MEDIA_TYPES.values()
    }}},
)
def photo_content(
    trip_id: DatabaseId, photo_id: DatabaseId, db: DbSession, user: CurrentUser, storage: PhotoStore
) -> Response:
    data, media_type = photos.photo_content(db, storage, user.id, int(trip_id), int(photo_id))
    return Response(
        content=data, media_type=media_type,
        headers={**PRIVATE_RESPONSE_HEADERS, "X-Content-Type-Options": "nosniff"},
    )


@router.delete("/{photo_id}", status_code=204)
def delete_photo(
    trip_id: DatabaseId, photo_id: DatabaseId, db: DbSession, user: CurrentUser, storage: PhotoStore
) -> Response:
    photos.delete_photo(db, storage, user.id, int(trip_id), int(photo_id))
    return Response(status_code=204)
