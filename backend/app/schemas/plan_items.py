
from datetime import date, time
from typing import Annotated, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.schemas.common import DatabaseId, Pagination
from app.schemas.trips import TripDate


PlanTitle = Annotated[
    str,
    StringConstraints(
        strict=True,
        strip_whitespace=True,
        min_length=1,
        max_length=160,
    ),
]


class PlanItemFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    starts_at: time | None = None
    notes: str | None = None
    attraction_id: DatabaseId | None = None

    @field_validator("notes")
    @classmethod
    def validate_notes(cls, value: str | None) -> str | None:
        if value is not None:
            try:
                value.encode("utf-16-le")
            except UnicodeEncodeError as error:
                raise ValueError("Invalid Unicode") from error
        return value


class PlanItemCreate(PlanItemFields):
    day_date: TripDate
    title: PlanTitle

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        if len(value.encode("utf-16-le")) > 320:
            raise ValueError("Title is too long")
        return value


class PlanItemPatch(PlanItemFields):
    day_date: TripDate | None = None
    title: PlanTitle | None = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str | None) -> str | None:
        if value is not None and len(value.encode("utf-16-le")) > 320:
            raise ValueError("Title is too long")
        return value

    @model_validator(mode="after")
    def validate_update(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update")

        for field in ("day_date", "title"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")

        return self


class PlanItemFilters(Pagination):
    day_date: TripDate | None = None


class PlanItemResponse(BaseModel):
    id: str
    day_date: date
    starts_at: time | None
    title: str
    notes: str | None
    attraction_id: str | None


class PlanItemPage(BaseModel):
    items: list[PlanItemResponse]
    total: int
    limit: int
    offset: int
