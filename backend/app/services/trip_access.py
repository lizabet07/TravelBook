from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import Trip, TripMember
from app.schemas.trips import TripRole


TripPermission = Literal["read", "edit", "owner"]
PERMISSIONS: dict[TripPermission, frozenset[TripRole]] = {
    "read": frozenset({"owner", "editor", "viewer"}),
    "edit": frozenset({"owner", "editor"}),
    "owner": frozenset({"owner"}),
}


def load_trip(
    db: Session,
    trip_id: int,
    *,
    for_update: bool = False,
) -> Trip | None:
    query = select(Trip).where(Trip.id == trip_id)
    if for_update:
        query = query.with_hint(Trip, "WITH (UPDLOCK, ROWLOCK)", dialect_name="mssql")
    return db.scalar(query)


def require_trip_access(
    db: Session,
    user_id: int,
    trip_id: int,
    permission: TripPermission,
    *,
    for_update: bool = False,
) -> tuple[Trip, TripRole]:
    # All mutations lock the trip before examining or changing its membership.
    trip = load_trip(db, trip_id, for_update=for_update)
    if trip is None:
        raise ApiError(404, "trip_not_found", "Trip not found")
    if trip.user_id == user_id:
        role = "owner"
    else:
        role = db.scalar(select(TripMember.role).where(
            TripMember.trip_id == trip_id, TripMember.user_id == user_id,
        ))
        if role is None:
            raise ApiError(404, "trip_not_found", "Trip not found")
    if role not in PERMISSIONS[permission]:
        raise ApiError(403, "trip_forbidden", "Insufficient permission for this trip")
    return trip, role


def owned_trip(db: Session, user_id: int, trip_id: int, *, for_update: bool = False) -> Trip:
    return require_trip_access(db, user_id, trip_id, "owner", for_update=for_update)[0]
