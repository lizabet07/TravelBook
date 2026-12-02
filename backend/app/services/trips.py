from datetime import UTC, date
from decimal import Decimal
from itertools import batched

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.errors import ApiError
from app.models import Attraction, City, Country, Expense, Trip, TripCity, TripPlanItem
from app.schemas.trips import TripCreate, TripFilters, TripPage, TripPatch, TripResponse
from app.services.search import contains_text


def trip_response(trip: Trip, city_ids: set[int] | None = None) -> TripResponse:
    if city_ids is None:
        city_ids = {link.city_id for link in trip.city_links}
    return TripResponse(
        id=str(trip.id),
        title=trip.title,
        description=trip.description,
        status=trip.status,
        start_date=trip.start_date,
        end_date=trip.end_date,
        budget=None if trip.budget is None else format(trip.budget, ".2f"),
        currency=trip.currency,
        city_ids=[str(city_id) for city_id in sorted(city_ids)],
        created_at=trip.created_at.replace(tzinfo=UTC),
        updated_at=trip.updated_at.replace(tzinfo=UTC),
    )


def list_trips(db: Session, user_id: int, filters: TripFilters) -> TripPage:
    query = select(Trip).where(Trip.user_id == user_id)
    if filters.status is not None:
        query = query.where(Trip.status == filters.status)

    location = (
        select(TripCity.city_id)
        .join(City, City.id == TripCity.city_id)
        .join(Country, Country.id == City.country_id)
        .where(TripCity.trip_id == Trip.id)
    )
    if filters.country_id is not None:
        location = location.where(City.country_id == int(filters.country_id))
    if filters.city_id is not None:
        location = location.where(City.id == int(filters.city_id))
    if filters.country_id is not None or filters.city_id is not None:
        query = query.where(location.exists())
    if filters.q:
        geographic_match = location.where(or_(
            contains_text(City.name, filters.q),
            contains_text(Country.name, filters.q),
        ))
        query = query.where(or_(
            contains_text(Trip.title, filters.q),
            geographic_match.exists(),
        ))

    total = db.scalar(query.with_only_columns(func.count_big(Trip.id)))
    trips = []
    if filters.offset < total:
        trips = db.scalars(
            query.options(selectinload(Trip.city_links))
            .order_by(Trip.id)
            .offset(filters.offset)
            .limit(filters.limit)
        ).all()
    return TripPage(
        items=[trip_response(trip) for trip in trips],
        total=total,
        limit=filters.limit,
        offset=filters.offset,
    )


def owned_trip(db: Session, user_id: int, trip_id: int, *, for_update: bool = False) -> Trip:
    query = (
        select(Trip)
        .options(selectinload(Trip.city_links))
        .where(Trip.id == trip_id, Trip.user_id == user_id)
    )
    if for_update:
        query = query.with_hint(Trip, "WITH (UPDLOCK, ROWLOCK)", dialect_name="mssql")
    trip = db.scalar(query)
    if trip is None:
        raise ApiError(404, "trip_not_found", "Trip not found")
    return trip


def check_dates(status: str, start: date | None, end: date | None) -> None:
    if status == "wishlist" and start is None and end is None:
        return
    if start is None or end is None or end < start:
        raise ApiError(422, "invalid_trip_dates", "Provide both dates, with the end date on or after the start date")


def check_cities(db: Session, city_ids: set[int]) -> None:
    for batch in batched(sorted(city_ids), 1000):
        found = db.scalars(
            select(City.id)
            .where(City.id.in_(batch))
            .with_hint(City, "WITH (HOLDLOCK)", dialect_name="mssql")
        ).all()
        if len(found) != len(batch):
            raise ApiError(422, "invalid_trip_cities", "One or more cities do not exist")


def create_trip(db: Session, user_id: int, data: TripCreate) -> TripResponse:
    check_dates(data.status, data.start_date, data.end_date)
    city_ids = {int(city_id) for city_id in data.city_ids}
    check_cities(db, city_ids)
    fields = data.model_dump(exclude={"city_ids", "budget"})
    trip = Trip(
        user_id=user_id,
        budget=None if data.budget is None else Decimal(data.budget),
        city_links=[TripCity(city_id=city_id) for city_id in sorted(city_ids)],
        **fields,
    )
    db.add(trip)
    db.flush()
    result = trip_response(trip, city_ids)
    db.commit()
    return result


def check_existing_plans(
    db: Session,
    trip: Trip,
    start: date | None,
    end: date | None,
    removed_city_ids: set[int],
) -> None:
    plans = select(TripPlanItem.id).where(TripPlanItem.trip_id == trip.id)
    if (start, end) != (trip.start_date, trip.end_date):
        outside = plans
        if start is not None and end is not None:
            outside = outside.where(or_(TripPlanItem.day_date < start, TripPlanItem.day_date > end))
        if db.scalar(outside.limit(1)) is not None:
            raise ApiError(409, "trip_dates_conflict", "Existing plan items fall outside the new trip dates")
    for batch in batched(sorted(removed_city_ids), 1000):
        removed = plans.join(Attraction).where(Attraction.city_id.in_(batch))
        if db.scalar(removed.limit(1)) is not None:
            raise ApiError(409, "trip_cities_conflict", "Existing plan items reference a removed city")


def update_trip(db: Session, user_id: int, trip_id: int, data: TripPatch) -> TripResponse:
    trip = owned_trip(db, user_id, trip_id, for_update=True)
    fields = data.model_dump(exclude={"city_ids"}, exclude_unset=True)
    start = fields.get("start_date", trip.start_date)
    end = fields.get("end_date", trip.end_date)
    check_dates(fields.get("status", trip.status), start, end)

    previous_cities = {link.city_id: link for link in trip.city_links}
    city_ids = set(previous_cities)
    if data.city_ids is not None:
        city_ids = {int(city_id) for city_id in data.city_ids}
        check_cities(db, city_ids - previous_cities.keys())
    removed = previous_cities.keys() - city_ids
    check_existing_plans(db, trip, start, end, removed)
    if fields.get("currency", trip.currency) != trip.currency:
        if db.scalar(select(Expense.id).where(Expense.trip_id == trip.id).limit(1)) is not None:
            raise ApiError(409, "trip_currency_conflict", "Currency cannot change while the trip has expenses")

    if fields.get("budget") is not None:
        fields["budget"] = Decimal(fields["budget"])
    for field, value in fields.items():
        setattr(trip, field, value)
    trip.updated_at = func.sysutcdatetime()

    for city_id in removed:
        db.delete(previous_cities[city_id])
    db.add_all(TripCity(trip_id=trip.id, city_id=city_id) for city_id in sorted(city_ids - previous_cities.keys()))
    db.flush()
    result = trip_response(trip, city_ids)
    db.commit()
    return result


def delete_trip(db: Session, user_id: int, trip_id: int) -> None:
    db.delete(owned_trip(db, user_id, trip_id, for_update=True))
    db.commit()
