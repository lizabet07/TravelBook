from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints


def valid_id(value: str) -> str:
    if not 0 < int(value) <= 2**63 - 1:
        raise ValueError("ID is outside the SQL bigint range")
    return value


DatabaseId = Annotated[str, StringConstraints(strict=True, pattern=r"^[0-9]{1,19}$"), AfterValidator(valid_id)]


class Pagination(BaseModel):
    model_config = ConfigDict(extra="forbid")

    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class GeographicFilters(Pagination):
    q: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] | None = None
    country_id: DatabaseId | None = None
    city_id: DatabaseId | None = None



class CursorPagination(BaseModel):
    model_config = ConfigDict(extra="forbid")

    limit: int = Field(default=20, ge=1, le=100)
    cursor: DatabaseId | None = None


class CatalogFilters(CursorPagination):
    q: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] | None = None


class CityCatalogFilters(CatalogFilters):
    country_id: DatabaseId | None = None


class AttractionCatalogFilters(CityCatalogFilters):
    city_id: DatabaseId | None = None
    search_details: bool = False


class CursorPage(BaseModel):
    limit: int
    next_cursor: DatabaseId | None
