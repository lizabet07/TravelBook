from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.schemas.common import DatabaseId, Pagination
from app.schemas.trips import TripDate


ExpenseAmount = Annotated[
    str,
    StringConstraints(
        strict=True,
        pattern=r"^[0-9]{1,10}\.[0-9]{2}$",
    ),
]


class ExpenseCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category_id: DatabaseId
    amount: ExpenseAmount
    spent_on: TripDate
    description: str | None = None

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, value):
        if Decimal(value) <= 0:
            raise ValueError("Amount must be positive")
        return value


class ExpensePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category_id: DatabaseId | None = None
    amount: ExpenseAmount | None = None
    spent_on: TripDate | None = None
    description: str | None = None

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, value):
        if value is not None and Decimal(value) <= 0:
            raise ValueError("Amount must be positive")
        return value

    @model_validator(mode="after")
    def validate_update(self):
        if not self.model_fields_set:
            raise ValueError("No fields to update")

        for field in self.model_fields_set:
            if field != "description" and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")

        return self


class ExpenseFilters(Pagination):
    category_id: DatabaseId | None = None


class ExpenseResponse(BaseModel):
    id: DatabaseId
    category_id: DatabaseId
    amount: str
    spent_on: date
    description: str | None


class ExpensePage(BaseModel):
    items: list[ExpenseResponse]
    total: int
    limit: int
    offset: int


class CategoryTotal(BaseModel):
    category_id: DatabaseId
    name: str
    total: str


class ExpenseSummary(BaseModel):
    currency: str
    budget: str | None
    total: str
    remaining: str | None
    by_category: list[CategoryTotal]
class ExpenseCategoryResponse(BaseModel):
    id: DatabaseId
    name: str