from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import CatalogPhoto, City, Country
from app.schemas.catalog import (
    CatalogCityPage, CatalogCityResponse, CatalogCountryPage, CatalogCountryResponse, CatalogPhotoResponse,
)
from app.schemas.common import Pagination
from app.schemas.maps import Coordinates


def stored_coordinates(entity) -> Coordinates | None:
    if entity.latitude is None or entity.longitude is None:
        return None
    return Coordinates(latitude=entity.latitude, longitude=entity.longitude)


def photo_response(photo: CatalogPhoto | None) -> CatalogPhotoResponse | None:
    if photo is None:
        return None
    return CatalogPhotoResponse(
        id=str(photo.id), title=photo.title, author=photo.author, credit=photo.credit,
        license_code=photo.license_code, license_url=photo.license_url, source_url=photo.source_url,
        verified_at=photo.verified_at, depiction=photo.depiction,
        content_url=f"/api/v1/catalog/photos/{photo.id}/content?v={photo.image_sha256[:16]}",
    )


def subject_photos(db: Session, subject, ids: list[int]) -> dict[int, CatalogPhoto]:
    if not ids:
        return {}
    return {
        subject_id: photo
        for photo, subject_id in db.execute(select(CatalogPhoto, subject).where(subject.in_(ids)))
    }


def countries(db: Session, pagination: Pagination) -> CatalogCountryPage:
    total = db.scalar(select(func.count_big(Country.id)))
    countries = []
    if pagination.offset < total:
        countries = db.scalars(
            select(Country).order_by(Country.id).offset(pagination.offset).limit(pagination.limit)
        ).all()
    photos = subject_photos(db, CatalogPhoto.country_id, [country.id for country in countries])
    return CatalogCountryPage(
        items=[CatalogCountryResponse(
            id=str(country.id), code=country.code, name=country.name, description=country.description,
            coordinates=stored_coordinates(country), photo=photo_response(photos.get(country.id)),
        ) for country in countries],
        total=total, limit=pagination.limit, offset=pagination.offset,
    )


def cities(db: Session, pagination: Pagination, country_id: str | None) -> CatalogCityPage:
    query = select(City)
    if country_id is not None:
        query = query.where(City.country_id == int(country_id))
    total = db.scalar(query.with_only_columns(func.count_big(City.id)))
    cities = []
    if pagination.offset < total:
        cities = db.scalars(
            query.order_by(City.id).offset(pagination.offset).limit(pagination.limit)
        ).all()
    photos = subject_photos(db, CatalogPhoto.city_id, [city.id for city in cities])
    return CatalogCityPage(
        items=[CatalogCityResponse(
            id=str(city.id), country_id=str(city.country_id), name=city.name, region=city.region,
            description=city.description, coordinates=stored_coordinates(city),
            photo=photo_response(photos.get(city.id)),
        ) for city in cities],
        total=total, limit=pagination.limit, offset=pagination.offset,
    )


def photo_content(db: Session, photo_id: int) -> tuple[bytes, str, bool]:
    item = db.execute(select(CatalogPhoto.image, CatalogPhoto.media_type, CatalogPhoto.attraction_id).where(
        CatalogPhoto.id == photo_id,
    )).one_or_none()
    if item is None:
        raise ApiError(404, "catalog_photo_not_found", "Catalog photo not found")
    return item.image, item.media_type, item.attraction_id is not None
