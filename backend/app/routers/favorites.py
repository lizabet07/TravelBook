
from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.dependencies import CurrentUser, DbSession
from app.errors import ApiError
from app.schemas.common import DatabaseId, Pagination
from app.schemas.favorites import FavoritePage
from app.services import favorites


router = APIRouter(
    prefix="/api/v1/favorites",
    tags=["Favorites"],
)


# Просмотр избранного
@router.get("")
def list_favorites(
    filters: Annotated[Pagination, Query()],
    db: DbSession,
    user: CurrentUser,
) -> FavoritePage:

    return favorites.list_favorites(
        db, user.id, filters
    )


# Добавление в избранное
@router.put("/{attraction_id}", status_code=204)
def add_favorite(
    attraction_id: DatabaseId,
    db: DbSession,
    user: CurrentUser,
) -> Response:

    success = favorites.add_favorite(
        db, user.id, int(attraction_id)
    )

    if not success:
        raise ApiError(
            404,
            "not_found",
            "Attraction not found",
        )

    return Response(status_code=204)


# Удаление из избранного
@router.delete("/{attraction_id}", status_code=204)
def remove_favorite(
    attraction_id: DatabaseId,
    db: DbSession,
    user: CurrentUser,
) -> Response:

    favorites.remove_favorite(
        db, user.id, int(attraction_id)
    )

    return Response(status_code=204)
