import asyncio
import logging
from collections.abc import AsyncIterator, Iterable
from contextlib import asynccontextmanager, suppress
from datetime import UTC
from io import BytesIO
from struct import error as StructError
from uuid import uuid4

from PIL import Image, ImageSequence
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.db import get_db
from app.errors import ApiError
from app.models import Trip, TripPhoto
from app.photo_storage import MAX_PHOTO_BYTES, MEDIA_TYPES, PhotoStorage, get_photo_storage
from app.schemas.common import Pagination
from app.schemas.photos import PhotoPage, PhotoResponse
from app.services.trip_access import owned_trip


logger = logging.getLogger(__name__)
FORMAT_EXTENSIONS = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}
MAX_DECODED_PIXELS = 40_000_000
CLEANUP_INTERVAL_SECONDS = 60


def image_extension(data: bytes) -> str:
    if len(data) > MAX_PHOTO_BYTES:
        raise ApiError(413, "photo_too_large", "A photo may contain at most 10 MiB")
    try:
        with Image.open(BytesIO(data), formats=list(FORMAT_EXTENSIONS)) as image:
            extension = FORMAT_EXTENSIONS[image.format]
            if image.width * image.height > MAX_DECODED_PIXELS:
                raise ApiError(413, "photo_dimensions_too_large", "The decoded image exceeds the pixel limit")
            image.verify()
        with Image.open(BytesIO(data), formats=list(FORMAT_EXTENSIONS)) as image:
            pixels = 0
            for frame in ImageSequence.Iterator(image):
                pixels += frame.width * frame.height
                if pixels > MAX_DECODED_PIXELS:
                    raise ApiError(413, "photo_dimensions_too_large", "The decoded image exceeds the pixel limit")
                frame.load()
    except Image.DecompressionBombError as error:
        raise ApiError(413, "photo_dimensions_too_large", "The decoded image exceeds the pixel limit") from error
    except (OSError, ValueError, SyntaxError, EOFError, StructError) as error:
        raise ApiError(415, "invalid_photo_format", "Supply a valid JPEG, PNG or WebP image") from error
    return extension


def photo_response(photo: TripPhoto) -> PhotoResponse:
    return PhotoResponse(
        id=str(photo.id),
        caption=photo.caption,
        created_at=photo.created_at.replace(tzinfo=UTC),
        content_url=f"/api/v1/trips/{photo.trip_id}/photos/{photo.id}/content",
    )


def list_photos(db: Session, user_id: int, trip_id: int, pagination: Pagination) -> PhotoPage:
    owned_trip(db, user_id, trip_id)
    query = select(TripPhoto).where(TripPhoto.trip_id == trip_id)
    total = db.scalar(query.with_only_columns(func.count_big(TripPhoto.id)))
    photos = []
    if pagination.offset < total:
        photos = db.scalars(
            query.order_by(TripPhoto.id).offset(pagination.offset).limit(pagination.limit)
        ).all()
    return PhotoPage(
        items=[photo_response(photo) for photo in photos],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


def find_photo(db: Session, trip_id: int, photo_id: int) -> TripPhoto:
    photo = db.scalar(select(TripPhoto).where(TripPhoto.id == photo_id, TripPhoto.trip_id == trip_id))
    if photo is None:
        raise ApiError(404, "photo_not_found", "Photo not found")
    return photo


def photo_content(
    db: Session, storage: PhotoStorage, user_id: int, trip_id: int, photo_id: int
) -> tuple[bytes, str]:
    owned_trip(db, user_id, trip_id)
    photo = find_photo(db, trip_id, photo_id)
    try:
        return storage.read(photo.storage_key), MEDIA_TYPES[photo.storage_key.rsplit(".", 1)[-1]]
    except FileNotFoundError as error:
        raise ApiError(404, "photo_not_found", "Photo not found") from error
    except (OSError, KeyError) as error:
        raise ApiError(503, "photo_storage_unavailable", "Photo storage is unavailable") from error


def upload_photo(
    db: Session, storage: PhotoStorage, user_id: int, trip_id: int, data: bytes, caption: str | None
) -> PhotoResponse:
    owned_trip(db, user_id, trip_id)
    extension = image_extension(data)
    owned_trip(db, user_id, trip_id, for_update=True)
    key = f"{uuid4().hex}.{extension}"
    photo = TripPhoto(trip_id=trip_id, storage_key=key, caption=caption)
    db.add(photo)
    db.flush()
    try:
        # A committed row keeps its file. The marker covers crashes or an ambiguous commit.
        storage.mark_pending(key, "upload")
        storage.save(key, data)
    except OSError as error:
        raise ApiError(503, "photo_storage_unavailable", "Photo storage is unavailable") from error
    result = photo_response(photo)
    db.commit()
    try:
        storage.clear_pending(key, "upload")
    except OSError:
        logger.warning("Photo upload marker could not be cleared")
    return result


def mark_deletions(storage: PhotoStorage, keys: Iterable[str]) -> None:
    try:
        for key in keys:
            storage.mark_pending(key, "delete")
    except OSError as error:
        raise ApiError(503, "photo_storage_unavailable", "Photo storage is unavailable") from error


def remove_objects(storage: PhotoStorage, keys: Iterable[str]) -> None:
    for key in keys:
        try:
            storage.delete(key)
            storage.clear_pending(key, "upload")
            storage.clear_pending(key, "delete")
        except OSError:
            logger.warning("Photo file cleanup will be retried")


def delete_photo(db: Session, storage: PhotoStorage, user_id: int, trip_id: int, photo_id: int) -> None:
    owned_trip(db, user_id, trip_id, for_update=True)
    photo = find_photo(db, trip_id, photo_id)
    keys = [photo.storage_key]
    mark_deletions(storage, keys)
    db.delete(photo)
    db.commit()
    remove_objects(storage, keys)


def delete_trip_with_photos(db: Session, storage: PhotoStorage, trip: Trip) -> None:
    keys = db.scalars(select(TripPhoto.storage_key).where(TripPhoto.trip_id == trip.id)).all()
    mark_deletions(storage, keys)
    db.delete(trip)
    db.commit()
    remove_objects(storage, keys)


def sweep_pending(db: Session, storage: PhotoStorage) -> None:
    for key, action in storage.pending():
        # A pending upload writes its uncommitted SQL row before creating its marker.
        # A locking read waits for that transaction even if READ_COMMITTED_SNAPSHOT is enabled.
        query = (
            select(TripPhoto.id)
            .where(TripPhoto.storage_key == key)
            .with_hint(TripPhoto, "WITH (READCOMMITTEDLOCK)", dialect_name="mssql")
        )
        if db.scalar(query) is None:
            remove_objects(storage, [key])
        elif action == "upload":
            storage.clear_pending(key, "upload")


def retry_pending() -> None:
    storage = get_photo_storage()
    try:
        if next(storage.pending(), None) is not None:
            for db in get_db():
                sweep_pending(db, storage)
    except (OSError, SQLAlchemyError):
        logger.warning("Pending photo cleanup will be retried")


@asynccontextmanager
async def photo_cleanup_lifespan(_app) -> AsyncIterator[None]:
    async def work() -> None:
        while True:
            await run_in_threadpool(retry_pending)
            await asyncio.sleep(CLEANUP_INTERVAL_SECONDS)

    task = asyncio.create_task(work())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
