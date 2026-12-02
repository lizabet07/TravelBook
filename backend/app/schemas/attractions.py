from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, StringConstraints, ValidationInfo, field_validator, model_validator

from app.schemas.common import DatabaseId
from app.schemas.catalog import CatalogPhotoResponse
from app.schemas.maps import Coordinates


Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Address = Annotated[str, StringConstraints(max_length=240)]


class AttractionFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name | None = None
    description: str | None = None
    address: Address | None = None

    @field_validator("name", "description", "address")
    @classmethod
    def validate_unicode(cls, value: str | None, info: ValidationInfo) -> str | None:
        if value is not None:
            try:
                encoded = value.encode("utf-16-le")
            except UnicodeEncodeError as error:
                raise ValueError("Invalid Unicode") from error
            limits = {"name": 160, "address": 240}
            limit = limits.get(info.field_name)
            if limit is not None and len(encoded) > limit * 2:
                raise ValueError("Value is too long for SQL Server")
        return value


class AttractionCreate(AttractionFields):
    name: Name
    city_id: DatabaseId


class AttractionPatch(AttractionFields):
    @model_validator(mode="after")
    def validate_partial_update(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update")
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("name cannot be null")
        return self


class AttractionResponse(BaseModel):
    id: str
    city_id: str
    name: str
    description: str | None
    address: str | None
    average_rating: float | None
    review_count: int
    coordinates: Coordinates | None
    photo: CatalogPhotoResponse | None


class AttractionPage(BaseModel):
    items: list[AttractionResponse]
    total: int
    limit: int
    offset: int
