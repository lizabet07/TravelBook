
from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.dependencies import CurrentUser, DbSession
from app.schemas.common import DatabaseId, Pagination
from app.schemas.reviews import (
    ReviewCreate,
    ReviewPage,
    ReviewPatch,
    ReviewResponse,
)
from app.services import reviews


router = APIRouter(
    prefix="/api/v1",
    tags=["Reviews"],
)


# Просмотр отзывов
@router.get("/attractions/{attraction_id}/reviews")
def list_reviews(
    attraction_id: DatabaseId,
    filters: Annotated[Pagination, Query()],
    db: DbSession,
) -> ReviewPage:

    return reviews.list_reviews(
        db, int(attraction_id), filters
    )


# Создание отзыва
@router.post(
    "/attractions/{attraction_id}/reviews",
    status_code=201,
)
def create_review(
    attraction_id: DatabaseId,
    data: ReviewCreate,
    db: DbSession,
    user: CurrentUser,
) -> ReviewResponse:

    return reviews.create_review(
        db, user, int(attraction_id), data
    )


# Редактирование отзыва
@router.patch("/reviews/{review_id}")
def update_review(
    review_id: DatabaseId,
    data: ReviewPatch,
    db: DbSession,
    user: CurrentUser,
) -> ReviewResponse:

    return reviews.update_review(
        db, user, int(review_id), data
    )


# Удаление отзыва
@router.delete("/reviews/{review_id}", status_code=204)
def delete_review(
    review_id: DatabaseId,
    db: DbSession,
    user: CurrentUser,
) -> Response:

    reviews.delete_review(
        db, user, int(review_id)
    )

    return Response(status_code=204)
