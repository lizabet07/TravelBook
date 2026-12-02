from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.errors import ApiError
from app.models import Trip


def owned_trip(
    db: Session,
    user_id: int,
    trip_id: int,
    *,
    for_update: bool = False,
    load_cities: bool = False,
) -> Trip:
    query = select(Trip).where(Trip.id == trip_id, Trip.user_id == user_id)
    if load_cities:
        query = query.options(selectinload(Trip.city_links))
    if for_update:
        query = query.with_hint(Trip, "WITH (UPDLOCK, ROWLOCK)", dialect_name="mssql")
    trip = db.scalar(query)
    if trip is None:
        raise ApiError(404, "trip_not_found", "Trip not found")
    return trip
