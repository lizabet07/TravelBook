from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.dependencies import CurrentUser, DbSession
from app.schemas.auth import ErrorResponse
from app.schemas.common import DatabaseId
from app.schemas.expenses import (
    ExpenseCreate,
    ExpensePatch,
    ExpenseFilters,
    ExpenseResponse,
    ExpensePage,
    ExpenseSummary,
)
from app.services import expenses


router = APIRouter(
    prefix="/api/v1/trips/{trip_id}",
    tags=["Expenses"],
    responses={
        401: {"model": ErrorResponse},
        403: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)


@router.get("/expenses", response_model=ExpensePage)
def get_expenses(
    trip_id: DatabaseId,
    filters: Annotated[ExpenseFilters, Query()],
    current_user: CurrentUser,
    db: DbSession,
    response: Response,
):
    response.headers["Cache-Control"] = "private, no-store"

    return expenses.list_expenses(
        db,
        int(current_user.id),
        int(trip_id),
        filters,
    )


@router.post(
    "/expenses",
    response_model=ExpenseResponse,
    status_code=201,
)
def create_expense(
    trip_id: DatabaseId,
    data: ExpenseCreate,
    current_user: CurrentUser,
    db: DbSession,
):
    return expenses.create_expense(
        db,
        int(current_user.id),
        int(trip_id),
        data,
    )


@router.patch(
    "/expenses/{expense_id}",
    response_model=ExpenseResponse,
)
def update_expense(
    trip_id: DatabaseId,
    expense_id: DatabaseId,
    data: ExpensePatch,
    current_user: CurrentUser,
    db: DbSession,
):
    return expenses.update_expense(
        db,
        int(current_user.id),
        int(trip_id),
        int(expense_id),
        data,
    )


@router.delete(
    "/expenses/{expense_id}",
    status_code=204,
)
def delete_expense(
    trip_id: DatabaseId,
    expense_id: DatabaseId,
    current_user: CurrentUser,
    db: DbSession,
):
    expenses.delete_expense(
        db,
        int(current_user.id),
        int(trip_id),
        int(expense_id),
    )

    return Response(status_code=204)


@router.get(
    "/expense-summary",
    response_model=ExpenseSummary,
)
def get_expense_summary(
    trip_id: DatabaseId,
    current_user: CurrentUser,
    db: DbSession,
    response: Response,
):
    response.headers["Cache-Control"] = "private, no-store"

    return expenses.get_expense_summary(
        db,
        int(current_user.id),
        int(trip_id),
    )
from app.schemas.expenses import ExpenseCategoryResponse


categories_router = APIRouter(
    prefix="/api/v1",
    tags=["Expenses"],
)


@categories_router.get(
    "/expense-categories",
    response_model=list[ExpenseCategoryResponse],
)
def get_expense_categories(
    current_user: CurrentUser,
    db: DbSession,
):
    return expenses.list_expense_categories(db)