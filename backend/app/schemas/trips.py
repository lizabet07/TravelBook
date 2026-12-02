import re
from datetime import date
from typing import Annotated, Literal, Self

from iso4217 import Currency
from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from app.schemas.common import DatabaseId, GeographicFilters


TripStatus = Literal["wishlist", "planned", "visited"]
CollaboratorRole = Literal["editor", "viewer"]
TripRole = Literal["owner", "editor", "viewer"]
Title = Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=160)]
Budget = Annotated[str, StringConstraints(strict=True, pattern=r"^[0-9]{1,10}\.[0-9]{2}$")]


def valid_currency(value: str) -> str:
    try:
        Currency(value)
    except ValueError as error:
        raise ValueError("Currency must be an ISO 4217 code") from error
    return value


CurrencyCode = Annotated[
    str, StringConstraints(strict=True, pattern=r"^[A-Z]{3}$"), AfterValidator(valid_currency)
]


def read_date(value: object) -> date:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Date must use YYYY-MM-DD")
    return date.fromisoformat(value)


TripDate = Annotated[date, BeforeValidator(read_date)]
CityIds = Annotated[list[DatabaseId], Field(min_length=1)]


class TripFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title | None = None
    status: TripStatus | None = None
    currency: CurrencyCode | None = None
    city_ids: CityIds | None = None
    description: str | None = None
    start_date: TripDate | None = None
    end_date: TripDate | None = None
    budget: Budget | None = None

    @model_validator(mode="after")
    def validate_text_and_cities(self) -> Self:
        for field in ("title", "description"):
            value = getattr(self, field)
            if value is not None:
                try:
                    encoded = value.encode("utf-16-le")
                except UnicodeEncodeError as error:
                    raise ValueError(f"{field} contains invalid Unicode") from error
                if field == "title" and len(encoded) > 320:
                    raise ValueError("title is too long")
        if self.city_ids is not None and len({int(value) for value in self.city_ids}) != len(self.city_ids):
            raise ValueError("city_ids must be unique")
        return self


class TripCreate(TripFields):
    title: Title
    status: TripStatus
    currency: CurrencyCode
    city_ids: CityIds


class TripPatch(TripFields):
    @model_validator(mode="after")
    def validate_partial_update(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update")
        for field in self.model_fields_set & {"title", "status", "currency", "city_ids"}:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class TripFilters(GeographicFilters):
    status: TripStatus | None = None
    scope: Literal["owned", "shared", "all"] = "owned"


class TripResponse(BaseModel):
    id: str
    access_role: TripRole
    title: str
    description: str | None
    status: TripStatus
    start_date: date | None
    end_date: date | None
    budget: str | None
    currency: str
    city_ids: list[str]
    created_at: AwareDatetime
    updated_at: AwareDatetime


class TripPage(BaseModel):
    items: list[TripResponse]
    total: int
    limit: int
    offset: int
