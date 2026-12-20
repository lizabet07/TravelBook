
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.errors import ApiError
from app.models import Review, User
from app.schemas.common import Pagination
from app.schemas.reviews import (
    ReviewAuthor,
    ReviewCreate,
    ReviewPage,
    ReviewPatch,
    ReviewResponse,
)
from app.services.attractions import find_attraction


# Формирование ответа
def review_response(review: Review) -> ReviewResponse:
    return ReviewResponse(
        id=str(review.id),
        attraction_id=str(review.attraction_id),
        author=ReviewAuthor(
            id=str(review.user.id),
            display_name=review.user.display_name,
        ),
        rating=review.rating,
        comment=review.comment,
        created_at=review.created_at,
        updated_at=review.updated_at,
    )


# Поиск отзыва
def find_review(db: Session, review_id: int) -> Review:
    query = (
        select(Review)
        .where(Review.id == review_id)
        .with_hint(
            Review,
            "WITH (UPDLOCK, ROWLOCK)",
            dialect_name="mssql",
        )
    )

    review = db.scalar(query)

    if review is None:
        raise ApiError(
            404, "review_not_found", "Review not found"
        )

    return review


# Получение списка отзывов
def list_reviews(
    db: Session,
    attraction_id: int,
    filters: Pagination,
) -> ReviewPage:

    find_attraction(db, attraction_id)

    total = db.scalar(
        select(func.count_big(Review.id))
        .where(Review.attraction_id == attraction_id)
    ) or 0

    reviews = []

    if filters.offset < total:
        reviews = db.scalars(
            select(Review)
            .options(joinedload(Review.user))
            .where(Review.attraction_id == attraction_id)
            .order_by(Review.id)
            .offset(filters.offset)
            .limit(filters.limit)
        ).all()

    return ReviewPage(
        items=[review_response(item) for item in reviews],
        total=total,
        limit=filters.limit,
        offset=filters.offset,
    )


# Создание отзыва
def create_review(
    db: Session,
    user: User,
    attraction_id: int,
    data: ReviewCreate,
) -> ReviewResponse:

    find_attraction(db, attraction_id, for_update=True)

    existing = db.scalar(
        select(Review).where(
            Review.user_id == user.id,
            Review.attraction_id == attraction_id,
        )
    )

    if existing is not None:
        raise ApiError(
            409,
            "review_already_exists",
            "Review already exists",
        )

    review = Review(
        user_id=user.id,
        attraction_id=attraction_id,
        rating=data.rating,
        comment=data.comment,
    )

    db.add(review)
    db.flush()
    db.refresh(review)

    result = review_response(review)
    db.commit()

    return result


# Редактирование отзыва
def update_review(
    db: Session,
    user: User,
    review_id: int,
    data: ReviewPatch,
) -> ReviewResponse:

    review = find_review(db, review_id)

    if review.user_id != user.id:
        raise ApiError(
            403, "forbidden", "Access denied"
        )

    for field, value in data.model_dump(
        exclude_unset=True
    ).items():
        setattr(review, field, value)

    review.updated_at = func.sysutcdatetime()

    db.flush()
    db.refresh(review)

    result = review_response(review)
    db.commit()

    return result


# Удаление отзыва
def delete_review(
    db: Session,
    user: User,
    review_id: int,
) -> None:

    review = find_review(db, review_id)

    if review.user_id != user.id and user.role != "admin":
        raise ApiError(
            403, "forbidden", "Access denied"
        )

    db.delete(review)
    db.commit()
