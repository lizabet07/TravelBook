from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    StringConstraints,
    model_validator,
)

from app.schemas.common import DatabaseId, Pagination


PackingName = Annotated[
    str,
    StringConstraints(
        strict=True,
        strip_whitespace=True,
        min_length=1,
        max_length=120,
    ),
]


class PackingItemCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: PackingName
    is_ready: bool = False


class PackingItemUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: PackingName | None = None
    is_ready: bool | None = None

    @model_validator(mode="after")
    def validate_update(self):
        if not self.model_fields_set:
            raise ValueError("No fields to update")

        for field in self.model_fields_set:
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")

        return self


class PackingItemFilters(Pagination):
    is_ready: bool | None = None


class PackingItemResponse(BaseModel):
    id: DatabaseId
    name: str
    is_ready: bool


class PackingItemPage(BaseModel):
    items: list[PackingItemResponse]
    total: int
    limit: int
    offset: int