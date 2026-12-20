from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import PackingItem
from app.schemas.packing_items import (
    PackingItemCreate,
    PackingItemUpdate,
    PackingItemFilters,
    PackingItemResponse,
    PackingItemPage,
)
from app.services.trip_access import require_trip_access


def packing_item_response(item: PackingItem) -> PackingItemResponse:
    return PackingItemResponse(
        id=str(item.id),
        name=item.name,
        is_ready=item.is_ready,
    )


def find_packing_item(
    db: Session,
    trip_id: int,
    item_id: int,
) -> PackingItem:
    item = db.scalar(
        select(PackingItem)
        .where(
            PackingItem.trip_id == trip_id,
            PackingItem.id == item_id,
        )
        .with_hint(
            PackingItem,
            "WITH (UPDLOCK, ROWLOCK)",
            dialect_name="mssql",
        )
    )

    if item is None:
        raise ApiError(
            404,
            "packing_item_not_found",
            "Packing item not found",
        )

    return item


def list_packing_items(
    db: Session,
    user_id: int,
    trip_id: int,
    filters: PackingItemFilters,
) -> PackingItemPage:
    require_trip_access(db, user_id, trip_id, "read")

    conditions = [PackingItem.trip_id == trip_id]

    if filters.is_ready is not None:
        conditions.append(
            PackingItem.is_ready == filters.is_ready
        )

    total = db.scalar(
        select(func.count_big(PackingItem.id))
        .where(*conditions)
    ) or 0

    items = db.scalars(
        select(PackingItem)
        .where(*conditions)
        .order_by(PackingItem.id)
        .offset(filters.offset)
        .limit(filters.limit)
    ).all()

    return PackingItemPage(
        items=[packing_item_response(item) for item in items],
        total=total,
        limit=filters.limit,
        offset=filters.offset,
    )


def create_packing_item(
    db: Session,
    user_id: int,
    trip_id: int,
    data: PackingItemCreate,
) -> PackingItemResponse:
    require_trip_access(
        db, user_id, trip_id, "edit", for_update=True
    )

    item = PackingItem(
        trip_id=trip_id,
        name=data.name,
        is_ready=data.is_ready,
    )

    db.add(item)
    db.flush()

    result = packing_item_response(item)
    db.commit()

    return result


def update_packing_item(
    db: Session,
    user_id: int,
    trip_id: int,
    item_id: int,
    data: PackingItemUpdate,
) -> PackingItemResponse:
    require_trip_access(
        db, user_id, trip_id, "edit", for_update=True
    )

    item = find_packing_item(db, trip_id, item_id)

    changes = data.model_dump(exclude_unset=True)

    for field, value in changes.items():
        setattr(item, field, value)

    db.flush()

    result = packing_item_response(item)
    db.commit()

    return result


def delete_packing_item(
    db: Session,
    user_id: int,
    trip_id: int,
    item_id: int,
) -> None:
    require_trip_access(
        db, user_id, trip_id, "edit", for_update=True
    )

    item = find_packing_item(db, trip_id, item_id)

    db.delete(item)
    db.commit()