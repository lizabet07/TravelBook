from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import Expense, ExpenseCategory
from app.schemas.expenses import (
    ExpenseCreate,
    ExpensePatch,
    ExpenseFilters,
    ExpenseResponse,
    ExpensePage,
    ExpenseSummary,
    CategoryTotal,
)
from app.services.trip_access import require_trip_access


def expense_response(item: Expense) -> ExpenseResponse:
    return ExpenseResponse(
        id=str(item.id),
        category_id=str(item.category_id),
        amount=f"{item.amount:.2f}",
        spent_on=item.spent_on,
        description=item.description,
    )


def check_category(db: Session, category_id: int) -> None:
    category = db.get(ExpenseCategory, category_id)

    if category is None:
        raise ApiError(
            422,
            "invalid_expense_category",
            "Expense category not found",
        )


def find_expense(
    db: Session,
    trip_id: int,
    expense_id: int,
) -> Expense:
    item = db.scalar(
        select(Expense)
        .where(
            Expense.trip_id == trip_id,
            Expense.id == expense_id,
        )
        .with_hint(
            Expense,
            "WITH (UPDLOCK, ROWLOCK)",
            dialect_name="mssql",
        )
    )

    if item is None:
        raise ApiError(
            404,
            "expense_not_found",
            "Expense not found",
        )

    return item


def list_expenses(
    db: Session,
    user_id: int,
    trip_id: int,
    filters: ExpenseFilters,
) -> ExpensePage:
    require_trip_access(db, user_id, trip_id, "read")

    conditions = [Expense.trip_id == trip_id]

    if filters.category_id is not None:
        conditions.append(
            Expense.category_id == int(filters.category_id)
        )

    total = db.scalar(
        select(func.count_big(Expense.id))
        .where(*conditions)
    ) or 0

    items = db.scalars(
        select(Expense)
        .where(*conditions)
        .order_by(
            Expense.spent_on.desc(),
            Expense.id.desc(),
        )
        .offset(filters.offset)
        .limit(filters.limit)
    ).all()

    return ExpensePage(
        items=[expense_response(item) for item in items],
        total=total,
        limit=filters.limit,
        offset=filters.offset,
    )


def create_expense(
    db: Session,
    user_id: int,
    trip_id: int,
    data: ExpenseCreate,
) -> ExpenseResponse:
    require_trip_access(
        db, user_id, trip_id, "edit", for_update=True
    )

    category_id = int(data.category_id)
    check_category(db, category_id)

    item = Expense(
        trip_id=trip_id,
        category_id=category_id,
        amount=Decimal(data.amount),
        spent_on=data.spent_on,
        description=data.description,
    )

    db.add(item)
    db.flush()

    result = expense_response(item)

    db.commit()

    return result


def update_expense(
    db: Session,
    user_id: int,
    trip_id: int,
    expense_id: int,
    data: ExpensePatch,
) -> ExpenseResponse:
    require_trip_access(
        db, user_id, trip_id, "edit", for_update=True
    )

    item = find_expense(db, trip_id, expense_id)

    changes = data.model_dump(exclude_unset=True)

    if "category_id" in changes:
        changes["category_id"] = int(changes["category_id"])
        check_category(db, changes["category_id"])

    if "amount" in changes:
        changes["amount"] = Decimal(changes["amount"])

    for field, value in changes.items():
        setattr(item, field, value)

    db.flush()

    result = expense_response(item)

    db.commit()

    return result


def delete_expense(
    db: Session,
    user_id: int,
    trip_id: int,
    expense_id: int,
) -> None:
    require_trip_access(
        db, user_id, trip_id, "edit", for_update=True
    )

    item = find_expense(db, trip_id, expense_id)

    db.delete(item)
    db.commit()


def get_expense_summary(
    db: Session,
    user_id: int,
    trip_id: int,
) -> ExpenseSummary:
    trip, _ = require_trip_access(
        db, user_id, trip_id, "read"
    )

    rows = db.execute(
        select(
            ExpenseCategory.id,
            ExpenseCategory.name,
            func.sum(Expense.amount),
        )
        .select_from(Expense)
        .join(
            ExpenseCategory,
            Expense.category_id == ExpenseCategory.id,
        )
        .where(Expense.trip_id == trip_id)
        .group_by(
            ExpenseCategory.id,
            ExpenseCategory.name,
        )
        .order_by(ExpenseCategory.id)
    ).all()

    total = sum(
        (row[2] for row in rows),
        Decimal("0.00"),
    )

    budget = trip.budget

    remaining = (
        budget - total
        if budget is not None
        else None
    )

    return ExpenseSummary(
        currency=trip.currency,
        budget=f"{budget:.2f}" if budget is not None else None,
        total=f"{total:.2f}",
        remaining=(
            f"{remaining:.2f}"
            if remaining is not None
            else None
        ),
        by_category=[
            CategoryTotal(
                category_id=str(category_id),
                name=name,
                total=f"{category_sum:.2f}",
            )
            for category_id, name, category_sum in rows
        ],
    )
def list_expense_categories(db: Session):
    categories = db.scalars(
        select(ExpenseCategory)
        .order_by(ExpenseCategory.id)
    ).all()

    return [
        {
            "id": str(category.id),
            "name": category.name,
        }
        for category in categories
    ]