from datetime import UTC, date
from decimal import Decimal
from itertools import batched

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.errors import ApiError
from app.models import Attraction, City, Country, Expense, Trip, TripCity, TripMember, TripPlanItem
from app.photo_storage import PhotoStorage
from app.schemas.trips import TripCreate, TripFilters, TripPage, TripPatch, TripResponse, TripRole
from app.services.photos import delete_trip_with_photos
from app.services.search import contains_text
from app.services.trip_access import owned_trip, require_trip_access


def trip_etag(trip: Trip, role: TripRole) -> str:
    return f'"{trip.row_version.hex()}-{role}"'


def trip_response(trip: Trip, role: TripRole, city_ids: set[int] | None = None) -> TripResponse:
    if city_ids is None:
        city_ids = {link.city_id for link in trip.city_links}
    return TripResponse(
        id=str(trip.id),
        access_role=role,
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
    query = select(Trip, TripMember.role).outerjoin(
        TripMember, and_(TripMember.trip_id == Trip.id, TripMember.user_id == user_id)
    )
    match filters.scope:
        case "owned":
            query = query.where(Trip.user_id == user_id)
        case "shared":
            query = query.where(TripMember.user_id.is_not(None), Trip.user_id != user_id)
        case "all":
            query = query.where(or_(Trip.user_id == user_id, TripMember.user_id.is_not(None)))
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
        trips = db.execute(
            query.options(selectinload(Trip.city_links))
            .order_by(Trip.id)
            .offset(filters.offset)
            .limit(filters.limit)
        ).all()
    return TripPage(
        items=[trip_response(trip, "owner" if trip.user_id == user_id else role) for trip, role in trips],
        total=total,
        limit=filters.limit,
        offset=filters.offset,
    )


def get_trip(db: Session, user_id: int, trip_id: int) -> tuple[TripResponse, str]:
    trip, role = require_trip_access(db, user_id, trip_id, "read")
    return trip_response(trip, role), trip_etag(trip, role)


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


def create_trip(db: Session, user_id: int, data: TripCreate) -> tuple[TripResponse, str]:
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
    result = trip_response(trip, "owner", city_ids), trip_etag(trip, "owner")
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


def update_trip(
    db: Session, user_id: int, trip_id: int, data: TripPatch, if_match: str | None,
) -> tuple[TripResponse, str]:
    trip, role = require_trip_access(db, user_id, trip_id, "edit", for_update=True)
    if if_match is None:
        # Older clients can still edit a private trip. The same lock serializes accepting invitations.
        has_members = role != "owner" or db.scalar(
            select(TripMember.user_id).where(TripMember.trip_id == trip_id).limit(1)
        ) is not None
        if has_members:
            raise ApiError(428, "trip_version_required", "Send the last trip ETag in If-Match")
    elif if_match != trip_etag(trip, role):
        raise ApiError(412, "trip_version_conflict", "The trip changed. Load it again before editing.")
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
    result = trip_response(trip, role, city_ids), trip_etag(trip, role)
    db.commit()
    return result


def delete_trip(db: Session, storage: PhotoStorage, user_id: int, trip_id: int) -> None:
    delete_trip_with_photos(db, storage, owned_trip(db, user_id, trip_id, for_update=True))
