"""Keyset pagination over a stable, unique, indexed primary key."""

from sqlalchemy.orm import Session

from app.schemas.common import CursorPagination


def cursor_page(db: Session, query, model, pagination: CursorPagination):
    if pagination.cursor is not None:
        query = query.where(model.id > int(pagination.cursor))
    # Read one extra record to know if another page exists, without COUNT or OFFSET.
    rows = db.scalars(query.order_by(model.id).limit(pagination.limit + 1)).all()
    items = rows[:pagination.limit]
    next_cursor = str(items[-1].id) if len(rows) > pagination.limit else None
    return items, next_cursor
