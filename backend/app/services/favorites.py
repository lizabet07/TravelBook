
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Attraction, Favorite
from app.schemas.common import Pagination
from app.schemas.favorites import FavoritePage, FavoriteResponse
from app.services.attractions import get_attraction


# Получение списка избранного
def list_favorites(
    db: Session,
    user_id: int,
    filters: Pagination,
) -> FavoritePage:

    total = db.scalar(
        select(func.count())
        .select_from(Favorite)
        .where(Favorite.user_id == user_id)
    ) or 0

    favorites = db.scalars(
        select(Favorite)
        .where(Favorite.user_id == user_id)
        .order_by(Favorite.attraction_id)
        .offset(filters.offset)
        .limit(filters.limit)
    ).all()

    items = [
        FavoriteResponse(
            attraction=get_attraction(
                db, favorite.attraction_id
            ),
            created_at=favorite.created_at,
        )
        for favorite in favorites
    ]

    return FavoritePage(
        items=items,
        total=total,
        limit=filters.limit,
        offset=filters.offset,
    )


# Добавление в избранное
def add_favorite(
    db: Session,
    user_id: int,
    attraction_id: int,
) -> bool:

    if db.get(Attraction, attraction_id) is None:
        return False

    favorite = db.get(
        Favorite, (user_id, attraction_id)
    )

    if favorite is not None:
        return True

    favorite = Favorite(
        user_id=user_id,
        attraction_id=attraction_id,
    )

    db.add(favorite)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()

        if db.get(
            Favorite, (user_id, attraction_id)
        ) is None:
            raise

    return True


# Удаление из избранного
def remove_favorite(
    db: Session,
    user_id: int,
    attraction_id: int,
) -> None:

    db.execute(
        delete(Favorite).where(
            Favorite.user_id == user_id,
            Favorite.attraction_id == attraction_id,
        )
    )

    db.commit()
