from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import City, Trip, TripCity
from app.schemas.trip_insights import (
    VisitStats,
    CountdownResponse,
)
from app.services.trip_access import require_trip_access


def get_visit_stats(
    db: Session,
    user_id: int,
) -> VisitStats:
    country_count, city_count = db.execute(
        select(
            func.count_big(distinct(City.country_id)),
            func.count_big(distinct(TripCity.city_id)),
        )
        .select_from(Trip)
        .join(TripCity, TripCity.trip_id == Trip.id)
        .join(City, City.id == TripCity.city_id)
        .where(
            Trip.user_id == user_id,
            Trip.status == "visited",
        )
    ).one()

    return VisitStats(
        country_count=country_count,
        city_count=city_count,
    )


def get_countdown(
    db: Session,
    user_id: int,
    trip_id: int,
    timezone_name: str,
) -> CountdownResponse:
    trip, _ = require_trip_access(
        db, user_id, trip_id, "read"
    )

    if trip.start_date is None:
        raise ApiError(
            409,
            "trip_dates_required",
            "Set trip dates before getting countdown",
        )

    try:
        tz = (
            timezone.utc
            if timezone_name == "UTC"
            else ZoneInfo(timezone_name)
        )
    except (ZoneInfoNotFoundError, ValueError):
        raise ApiError(
            422,
            "invalid_timezone",
            "Invalid timezone",
        )

    today = datetime.now(tz).date()

    days_left = max(
        0,
        (trip.start_date - today).days,
    )

    return CountdownResponse(
        start_date=trip.start_date,
        days_left=days_left,
        timezone=timezone_name,
    )