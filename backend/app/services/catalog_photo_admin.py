from datetime import UTC, datetime
from hashlib import sha256

from pydantic import HttpUrl
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import acquire_schema_lock
from app.errors import ApiError
from app.models import CatalogPhoto
from app.photo_storage import MEDIA_TYPES
from app.schemas.catalog import CatalogPhotoResponse, MANUAL_LICENSE_URLS, MAX_THUMBNAIL_BYTES, ManualPhotoLicense
from app.services.attractions import find_attraction
from app.services.catalog import photo_response
from app.services.photos import image_extension


def attribution_text(value: str, limit: int) -> str:
    value = value.strip()
    try:
        if len(value.encode("utf-16-le")) <= limit * 2:
            return value
    except UnicodeEncodeError:
        pass
    raise ApiError(422, "invalid_photo_attribution", "Invalid photo attribution text")


def catalog_lock(db: Session) -> None:
    try:
        acquire_schema_lock(db.connection())
    except RuntimeError as error:
        raise ApiError(503, "catalog_busy", "Catalog update in progress") from error


def put_photo(
    db: Session,
    attraction_id: int,
    data: bytes,
    declared_type: str | None,
    *,
    author: str,
    source_url: HttpUrl,
    license_code: ManualPhotoLicense,
    credit: str | None,
) -> CatalogPhotoResponse:
    if len(data) > MAX_THUMBNAIL_BYTES:
        raise ApiError(413, "catalog_photo_too_large", "A catalog photo may contain at most 2 MiB")
    try:
        media_type = MEDIA_TYPES[image_extension(data)]
    except KeyError as error:
        raise ApiError(415, "invalid_photo_format", "Supply a valid JPEG, PNG or WebP image") from error
    if media_type != declared_type:
        raise ApiError(415, "invalid_photo_format", "The declared file type must match the image")

    author = attribution_text(author, 1024)
    if not author or source_url.scheme != "https" or source_url.username is not None or source_url.password is not None:
        raise ApiError(422, "invalid_photo_attribution", "Provide an author and an HTTPS source URL without credentials")
    credit = attribution_text(credit, 2048) if credit else None
    source = str(source_url)
    if len(source) > 2048:
        raise ApiError(422, "invalid_photo_attribution", "The source URL is too long")

    catalog_lock(db)
    attraction = find_attraction(db, attraction_id, for_update=True)
    photo = db.scalar(select(CatalogPhoto).where(CatalogPhoto.attraction_id == attraction_id))
    if photo is None:
        photo = CatalogPhoto(attraction_id=attraction_id)
        db.add(photo)
    photo.title = attraction.name
    photo.author = author
    photo.credit = credit or None
    photo.source_url = source
    photo.license_code = license_code
    photo.license_url = MANUAL_LICENSE_URLS[license_code]
    photo.verified_at = datetime.now(UTC).date()
    photo.commons_page_id = None
    photo.original_sha1 = None
    photo.file_timestamp = None
    photo.depiction = None
    photo.media_type = media_type
    photo.image_sha256 = sha256(data).hexdigest()
    photo.image = data
    attraction.catalog_photo_override = True
    db.flush()
    result = photo_response(photo)
    db.commit()
    return result


def delete_photo(db: Session, attraction_id: int) -> None:
    catalog_lock(db)
    attraction = find_attraction(db, attraction_id, for_update=True)
    photo = db.scalar(select(CatalogPhoto).where(CatalogPhoto.attraction_id == attraction_id))
    if photo is not None:
        db.delete(photo)
    attraction.catalog_photo_override = True
    db.commit()
