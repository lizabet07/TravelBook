
from datetime import datetime
from typing import Annotated, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


Rating = Annotated[int, Field(strict=True, ge=1, le=5)]


class ReviewFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    comment: str | None = None

    @field_validator("comment")
    @classmethod
    def validate_comment(cls, value: str | None) -> str | None:
        if value is not None:
            try:
                value.encode("utf-16-le")
            except UnicodeEncodeError as error:
                raise ValueError("Invalid Unicode") from error
        return value


# Создание отзыва
class ReviewCreate(ReviewFields):
    rating: Rating


# Редактирование отзыва
class ReviewPatch(ReviewFields):
    rating: Rating | None = None

    @model_validator(mode="after")
    def validate_update(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Provide at least one field")

        if "rating" in self.model_fields_set and self.rating is None:
            raise ValueError("Rating cannot be null")

        return self


# Информация об авторе
class ReviewAuthor(BaseModel):
    id: str
    display_name: str


# Ответ сервера
class ReviewResponse(BaseModel):
    id: str
    attraction_id: str
    author: ReviewAuthor
    rating: int
    comment: str | None
    created_at: datetime
    updated_at: datetime


# Список отзывов
class ReviewPage(BaseModel):
    items: list[ReviewResponse]
    total: int
    limit: int
    offset: int
