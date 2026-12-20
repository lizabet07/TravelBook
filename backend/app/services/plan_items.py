
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import Attraction, Trip, TripCity, TripPlanItem
from app.schemas.plan_items import (
    PlanItemCreate,
    PlanItemFilters,
    PlanItemPage,
    PlanItemPatch,
    PlanItemResponse,
)
from app.services.trip_access import require_trip_access


def plan_item_response(item: TripPlanItem) -> PlanItemResponse:
    return PlanItemResponse(
        id=str(item.id),
        day_date=item.day_date,
        starts_at=item.starts_at,
        title=item.title,
        notes=item.notes,
        attraction_id=(
            str(item.attraction_id)
            if item.attraction_id is not None
            else None
        ),
    )


def check_plan_date(trip: Trip, day_date) -> None:
    if trip.start_date is None or trip.end_date is None:
        raise ApiError(
            409,
            "trip_dates_required",
            "Set trip dates before creating plan items",
        )

    if not trip.start_date <= day_date <= trip.end_date:
        raise ApiError(
            422,
            "invalid_plan_date",
            "Plan date must be within trip dates",
        )


def check_plan_attraction(
    db: Session,
    trip_id: int,
    attraction_id: int | None,
) -> None:
    if attraction_id is None:
        return

    found = db.scalar(
        select(Attraction.id)
        .join(TripCity, TripCity.city_id == Attraction.city_id)
        .where(
            TripCity.trip_id == trip_id,
            Attraction.id == attraction_id,
        )
    )

    if found is None:
        raise ApiError(
            422,
            "invalid_plan_attraction",
            "Attraction must belong to one of the trip cities",
        )


def find_plan_item(
    db: Session,
    trip_id: int,
    item_id: int,
) -> TripPlanItem:
    item = db.scalar(
        select(TripPlanItem)
        .where(
            TripPlanItem.id == item_id,
            TripPlanItem.trip_id == trip_id,
        )
        .with_hint(
            TripPlanItem,
            "WITH (UPDLOCK, ROWLOCK)",
            dialect_name="mssql",
        )
    )

    if item is None:
        raise ApiError(
            404,
            "plan_item_not_found",
            "Plan item not found",
        )

    return item


def list_plan_items(
    db: Session,
    user_id: int,
    trip_id: int,
    filters: PlanItemFilters,
) -> PlanItemPage:
    require_trip_access(db, user_id, trip_id, "read")

    query = select(TripPlanItem).where(
        TripPlanItem.trip_id == trip_id
    )

    if filters.day_date is not None:
        query = query.where(
            TripPlanItem.day_date == filters.day_date
        )

    total = db.scalar(
        query.with_only_columns(
            func.count_big(TripPlanItem.id)
        )
    )

    items = []
    if filters.offset < total:
        items = db.scalars(
            query
            .order_by(
                TripPlanItem.day_date,
                TripPlanItem.starts_at,
                TripPlanItem.id,
            )
            .offset(filters.offset)
            .limit(filters.limit)
        ).all()

    return PlanItemPage(
        items=[plan_item_response(item) for item in items],
        total=total,
        limit=filters.limit,
        offset=filters.offset,
    )


def create_plan_item(
    db: Session,
    user_id: int,
    trip_id: int,
    data: PlanItemCreate,
) -> PlanItemResponse:
    trip, _ = require_trip_access(
        db, user_id, trip_id, "edit", for_update=True
    )

    attraction_id = (
        int(data.attraction_id)
        if data.attraction_id is not None
        else None
    )

    check_plan_date(trip, data.day_date)
    check_plan_attraction(db, trip_id, attraction_id)

    item = TripPlanItem(
        trip_id=trip_id,
        day_date=data.day_date,
        starts_at=data.starts_at,
        title=data.title,
        notes=data.notes,
        attraction_id=attraction_id,
    )

    db.add(item)
    db.flush()

    result = plan_item_response(item)
    db.commit()

    return result


def update_plan_item(
    db: Session,
    user_id: int,
    trip_id: int,
    item_id: int,
    data: PlanItemPatch,
) -> PlanItemResponse:
    trip, _ = require_trip_access(
        db, user_id, trip_id, "edit", for_update=True
    )

    item = find_plan_item(db, trip_id, item_id)

    fields = data.model_dump(exclude_unset=True)

    if "attraction_id" in fields and fields["attraction_id"] is not None:
        fields["attraction_id"] = int(fields["attraction_id"])

    new_date = fields.get("day_date", item.day_date)
    new_attraction_id = fields.get(
        "attraction_id", item.attraction_id
    )

    check_plan_date(trip, new_date)
    check_plan_attraction(db, trip_id, new_attraction_id)

    for field, value in fields.items():
        setattr(item, field, value)

    result = plan_item_response(item)
    db.commit()

    return result


def delete_plan_item(
    db: Session,
    user_id: int,
    trip_id: int,
    item_id: int,
) -> None:
    require_trip_access(
        db, user_id, trip_id, "edit", for_update=True
    )

    item = find_plan_item(db, trip_id, item_id)

    db.delete(item)
    db.commit()
