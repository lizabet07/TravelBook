from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import BigInteger, cast, func, or_, select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import Attraction, CatalogPhoto, City, Country, Review
from app.schemas.attractions import AttractionCreate, AttractionPage, AttractionPatch, AttractionResponse
from app.schemas.common import AttractionCatalogFilters
from app.services.catalog import photo_response, stored_coordinates, subject_photos
from app.services.search import contains_text
from app.services.cursor import cursor_page


def review_metrics(db: Session, attraction_ids: list[int]) -> dict[int, tuple[float, int]]:
    if not attraction_ids:
        return {}
    rows = db.execute(
        select(Review.attraction_id, func.sum(cast(Review.rating, BigInteger)), func.count_big(Review.id))
        .where(Review.attraction_id.in_(attraction_ids))
        .group_by(Review.attraction_id)
    )
    return {
        attraction_id: (float((Decimal(total) / count).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)), count)
        for attraction_id, total, count in rows
    }


def attraction_response(
    attraction: Attraction,
    metrics: tuple[float | None, int] = (None, 0),
    photo: CatalogPhoto | None = None,
) -> AttractionResponse:
    average_rating, review_count = metrics
    return AttractionResponse(
        id=str(attraction.id),
        city_id=str(attraction.city_id),
        name=attraction.name,
        description=attraction.description,
        address=attraction.address,
        average_rating=average_rating,
        review_count=review_count,
        coordinates=stored_coordinates(attraction),
        photo=photo_response(photo),
    )


def list_attractions(db: Session, filters: AttractionCatalogFilters) -> AttractionPage:
    query = select(Attraction)
    if filters.country_id is not None or (filters.q and filters.search_details):
        query = query.join(City)
    if filters.country_id is not None:
        query = query.where(City.country_id == int(filters.country_id))
    if filters.city_id is not None:
        query = query.where(Attraction.city_id == int(filters.city_id))
    if filters.q:
        matches = [contains_text(Attraction.name, filters.q)]
        if filters.search_details:
            query = query.join(Country)
            matches.extend(contains_text(column, filters.q) for column in (
                Attraction.description, Attraction.address, City.name, Country.name,
            ))
        query = query.where(or_(*matches))

    attractions, next_cursor = cursor_page(db, query, Attraction, filters)
    ids = [attraction.id for attraction in attractions]
    metrics = review_metrics(db, ids)
    photos = subject_photos(db, CatalogPhoto.attraction_id, ids)
    return AttractionPage(
        items=[attraction_response(item, metrics.get(item.id, (None, 0)), photos.get(item.id))
               for item in attractions],
        limit=filters.limit,
        next_cursor=next_cursor,
    )


def find_attraction(db: Session, attraction_id: int, *, for_update: bool = False) -> Attraction:
    query = select(Attraction).where(Attraction.id == attraction_id)
    if for_update:
        query = query.with_hint(Attraction, "WITH (UPDLOCK, ROWLOCK)", dialect_name="mssql")
    attraction = db.scalar(query)
    if attraction is None:
        raise ApiError(404, "attraction_not_found", "Attraction not found")
    return attraction


def get_attraction(db: Session, attraction_id: int) -> AttractionResponse:
    attraction = find_attraction(db, attraction_id)
    metrics = review_metrics(db, [attraction_id])
    photo = subject_photos(db, CatalogPhoto.attraction_id, [attraction_id]).get(attraction_id)
    return attraction_response(attraction, metrics.get(attraction_id, (None, 0)), photo)


def create_attraction(db: Session, data: AttractionCreate) -> AttractionResponse:
    city_id = int(data.city_id)
    city = db.scalar(
        select(City.id).where(City.id == city_id).with_hint(City, "WITH (HOLDLOCK)", dialect_name="mssql")
    )
    if city is None:
        raise ApiError(422, "invalid_attraction_city", "The city does not exist")
    attraction = Attraction(
        city_id=city_id, name=data.name, description=data.description, address=data.address
    )
    db.add(attraction)
    db.flush()
    result = attraction_response(attraction)
    db.commit()
    return result


def update_attraction(db: Session, attraction_id: int, data: AttractionPatch) -> AttractionResponse:
    attraction = find_attraction(db, attraction_id, for_update=True)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(attraction, field, value)
    metrics = review_metrics(db, [attraction_id])
    photo = subject_photos(db, CatalogPhoto.attraction_id, [attraction_id]).get(attraction_id)
    result = attraction_response(attraction, metrics.get(attraction_id, (None, 0)), photo)
    db.commit()
    return result


def delete_attraction(db: Session, attraction_id: int) -> None:
    db.delete(find_attraction(db, attraction_id, for_update=True))
    db.commit()
