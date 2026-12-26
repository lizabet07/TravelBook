from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import CatalogPhoto, City, Country
from app.schemas.catalog import (
    CatalogCityPage, CatalogCityResponse, CatalogCountryPage, CatalogCountryResponse, CatalogPhotoResponse,
)
from app.schemas.common import CatalogFilters, CityCatalogFilters
from app.schemas.maps import Coordinates
from app.services.cursor import cursor_page
from app.services.search import contains_text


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


def countries(db: Session, filters: CatalogFilters) -> CatalogCountryPage:
    query = select(Country)
    if filters.q:
        query = query.where(or_(contains_text(Country.name, filters.q),
                                contains_text(Country.description, filters.q)))
    countries, next_cursor = cursor_page(db, query, Country, filters)
    photos = subject_photos(db, CatalogPhoto.country_id, [country.id for country in countries])
    return CatalogCountryPage(
        items=[CatalogCountryResponse(
            id=str(country.id), code=country.code, name=country.name, description=country.description,
            coordinates=stored_coordinates(country), photo=photo_response(photos.get(country.id)),
        ) for country in countries],
        limit=filters.limit, next_cursor=next_cursor,
    )


def cities(db: Session, filters: CityCatalogFilters) -> CatalogCityPage:
    query = select(City)
    if filters.country_id is not None:
        query = query.where(City.country_id == int(filters.country_id))
    if filters.q:
        query = query.join(Country).where(or_(contains_text(City.name, filters.q),
                                              contains_text(City.description, filters.q),
                                              contains_text(Country.name, filters.q)))
    cities, next_cursor = cursor_page(db, query, City, filters)
    photos = subject_photos(db, CatalogPhoto.city_id, [city.id for city in cities])
    return CatalogCityPage(
        items=[CatalogCityResponse(
            id=str(city.id), country_id=str(city.country_id), name=city.name, region=city.region,
            description=city.description, coordinates=stored_coordinates(city),
            photo=photo_response(photos.get(city.id)),
        ) for city in cities],
        limit=filters.limit, next_cursor=next_cursor,
    )


def photo_content(db: Session, photo_id: int) -> tuple[bytes, str, bool]:
    item = db.execute(select(CatalogPhoto.image, CatalogPhoto.media_type, CatalogPhoto.attraction_id).where(
        CatalogPhoto.id == photo_id,
    )).one_or_none()
    if item is None:
        raise ApiError(404, "catalog_photo_not_found", "Catalog photo not found")
    return item.image, item.media_type, item.attraction_id is not None
