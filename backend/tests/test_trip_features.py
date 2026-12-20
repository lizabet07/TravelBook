from datetime import UTC, date, datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import insert

from app.models import ExpenseCategory
from test_collaboration import accept, account_id, extract_token, invite


TRIPS = "/api/v1/trips"


def create_trip(client, owner, geography, **changes):
    data = {
        "title": "Test trip",
        "status": "planned",
        "currency": "EUR",
        "city_ids": [geography["paris"]],
        "start_date": "2027-06-15",
        "end_date": "2027-06-17",
        "budget": "1000.00",
    }

    data.update(changes)

    response = client.post(
        TRIPS,
        headers=owner,
        json=data,
    )

    assert response.status_code == 201

    return response.json()["id"]


# Планирование по дням
def test_plan_items(sql_client, geography, sign_in):
    client, _ = sql_client
    owner = sign_in()

    trip_id = create_trip(client, owner, geography)
    path = f"{TRIPS}/{trip_id}/plan-items"

    created = client.post(
        path,
        headers=owner,
        json={
            "day_date": "2027-06-15",
            "starts_at": "10:00:00",
            "title": "Visit museum",
        },
    )

    assert created.status_code == 201
    item_id = created.json()["id"]

    result = client.get(path, headers=owner).json()
    assert result["total"] == 1

    updated = client.patch(
        f"{path}/{item_id}",
        headers=owner,
        json={"starts_at": "12:00:00"},
    )

    assert updated.status_code == 200
    assert updated.json()["starts_at"] == "12:00:00"

    invalid = client.post(
        path,
        headers=owner,
        json={
            "day_date": "2027-06-30",
            "title": "Invalid date",
        },
    )

    assert invalid.status_code == 422

    deleted = client.delete(
        f"{path}/{item_id}",
        headers=owner,
    )

    assert deleted.status_code == 204
    assert client.get(path, headers=owner).json()["total"] == 0


# Список вещей
def test_packing_items(sql_client, geography, sign_in):
    client, _ = sql_client
    owner = sign_in()

    trip_id = create_trip(client, owner, geography)
    path = f"{TRIPS}/{trip_id}/packing-items"

    created = client.post(
        path,
        headers=owner,
        json={"name": "Passport"},
    )

    assert created.status_code == 201
    assert created.json()["is_ready"] is False

    item_id = created.json()["id"]

    updated = client.patch(
        f"{path}/{item_id}",
        headers=owner,
        json={"is_ready": True},
    )

    assert updated.status_code == 200
    assert updated.json()["is_ready"] is True

    ready = client.get(
        path,
        headers=owner,
        params={"is_ready": "true"},
    ).json()

    assert ready["total"] == 1

    not_ready = client.get(
        path,
        headers=owner,
        params={"is_ready": "false"},
    ).json()

    assert not_ready["total"] == 0

    invalid = client.post(
        path,
        headers=owner,
        json={"name": ""},
    )

    assert invalid.status_code == 422

    assert client.delete(
        f"{path}/{item_id}",
        headers=owner,
    ).status_code == 204

    assert client.get(path, headers=owner).json()["total"] == 0


# Расходы и бюджет
def test_expenses(sql_client, geography, sign_in):
    client, conn = sql_client
    owner = sign_in()

    trip_id = create_trip(client, owner, geography)
    path = f"{TRIPS}/{trip_id}/expenses"
    summary_path = f"{TRIPS}/{trip_id}/expense-summary"

    category_id = conn.scalar(
        insert(ExpenseCategory)
        .values(name=f"Test-{uuid4().hex}")
        .returning(ExpenseCategory.id)
    )

    categories = client.get(
        "/api/v1/expense-categories",
        headers=owner,
    )

    assert categories.status_code == 200

    assert any(
        item["id"] == str(category_id)
        for item in categories.json()
    )

    created = client.post(
        path,
        headers=owner,
        json={
            "category_id": str(category_id),
            "amount": "150.00",
            "spent_on": "2027-06-15",
            "description": "Tickets",
        },
    )

    assert created.status_code == 201
    expense_id = created.json()["id"]

    assert client.get(
        path, headers=owner
    ).json()["total"] == 1

    summary = client.get(
        summary_path,
        headers=owner,
    ).raise_for_status().json()

    assert summary["budget"] == "1000.00"
    assert summary["total"] == "150.00"
    assert summary["remaining"] == "850.00"
    assert summary["by_category"][0]["total"] == "150.00"

    updated = client.patch(
        f"{path}/{expense_id}",
        headers=owner,
        json={"amount": "200.00"},
    )

    assert updated.status_code == 200

    summary = client.get(
        summary_path,
        headers=owner,
    ).raise_for_status().json()

    assert summary["total"] == "200.00"
    assert summary["remaining"] == "800.00"

    invalid = client.patch(
        f"{path}/{expense_id}",
        headers=owner,
        json={"amount": "-100.00"},
    )

    assert invalid.status_code == 422

    assert client.delete(
        f"{path}/{expense_id}",
        headers=owner,
    ).status_code == 204

    summary = client.get(
        summary_path,
        headers=owner,
    ).raise_for_status().json()

    assert summary["total"] == "0.00"
    assert summary["remaining"] == "1000.00"
    assert summary["by_category"] == []


# Статистика посещений
def test_visit_stats(sql_client, geography, sign_in):
    client, _ = sql_client
    owner = sign_in()

    path = "/api/v1/users/me/visit-stats"

    initial = client.get(
        path, headers=owner
    ).raise_for_status().json()

    assert initial["country_count"] == 0
    assert initial["city_count"] == 0

    create_trip(
        client,
        owner,
        geography,
        status="visited",
        start_date="2025-06-15",
        end_date="2025-06-17",
        city_ids=[
            geography["moscow"],
            geography["kazan"],
        ],
    )

    create_trip(
        client,
        owner,
        geography,
        status="visited",
        start_date="2025-07-15",
        end_date="2025-07-17",
        city_ids=[
            geography["moscow"],
            geography["paris"],
        ],
    )

    result = client.get(
        path, headers=owner
    ).raise_for_status().json()

    assert result["country_count"] == 2
    assert result["city_count"] == 3


# Обратный отсчёт
def test_countdown(sql_client, geography, sign_in):
    client, _ = sql_client
    owner = sign_in()

    trip_id = create_trip(client, owner, geography)
    path = f"{TRIPS}/{trip_id}/countdown"

    for timezone_name in ["UTC", "Europe/Moscow"]:
        today_before = datetime.now(
            ZoneInfo(timezone_name)
        ).date()

        response = client.get(
            path,
            headers=owner,
            params={"timezone": timezone_name},
        )

        today_after = datetime.now(
            ZoneInfo(timezone_name)
        ).date()

        assert response.status_code == 200

        result = response.json()

        expected = {
            max(0, (date(2027, 6, 15) - today).days)
            for today in [today_before, today_after]
        }

        assert result["days_left"] in expected
        assert result["start_date"] == "2027-06-15"
        assert result["timezone"] == timezone_name

    invalid = client.get(
        path,
        headers=owner,
        params={"timezone": "Invalid/Timezone"},
    )

    assert invalid.status_code == 422


@pytest.mark.parametrize(
    ("status", "offset", "expected_days"),
    [("wishlist", None, None), ("planned", -2, None), ("visited", -2, None),
     ("wishlist", 5, None), ("planned", 0, 0)],
)
def test_countdown_by_status_and_date(sql_client, geography, sign_in, status, offset, expected_days):
    client, _ = sql_client
    owner = sign_in()
    start = None if offset is None else (datetime.now(UTC).date() + timedelta(days=offset)).isoformat()
    trip_id = create_trip(client, owner, geography, status=status, start_date=start, end_date=start)
    result = client.get(f"{TRIPS}/{trip_id}/countdown", headers=owner).raise_for_status().json()
    assert result == {"start_date": start, "days_left": expected_days, "timezone": "UTC"}


def test_expense_categories_are_an_unpaginated_array(sql_client, sign_in):
    client, conn = sql_client
    owner = sign_in()
    path = "/api/v1/expense-categories"
    category_id = conn.scalar(insert(ExpenseCategory).values(name=f"Test-{uuid4().hex}")
                              .returning(ExpenseCategory.id))
    assert client.get(path).status_code == 401
    categories = client.get(path, headers=owner).raise_for_status().json()
    assert isinstance(categories, list)
    assert all(set(item) == {"id", "name"} and item["id"].isdigit() for item in categories)
    assert any(item["id"] == str(category_id) for item in categories)
    assert client.get(path, headers=owner, params={"limit": 1, "offset": 1}).json() == categories


def test_expense_order(sql_client, geography, sign_in):
    client, conn = sql_client
    owner = sign_in()
    trip_id = create_trip(client, owner, geography)
    path = f"{TRIPS}/{trip_id}/expenses"
    category_id = conn.scalar(insert(ExpenseCategory).values(name=f"Test-{uuid4().hex}")
                              .returning(ExpenseCategory.id))
    ids = []
    for spent_on in ("2027-06-17", "2027-06-15", "2027-06-17"):
        response = client.post(path, headers=owner, json={
            "category_id": str(category_id), "amount": "5.00", "spent_on": spent_on,
        })
        ids.append(response.raise_for_status().json()["id"])
    result = client.get(path, headers=owner).raise_for_status().json()
    assert [item["id"] for item in result["items"]] == [ids[2], ids[0], ids[1]]


# Проверка прав доступа
def test_trip_features_permissions(
    sql_client, geography, sign_in
):
    client, _ = sql_client

    owner = sign_in()
    other = sign_in()

    trip_id = create_trip(client, owner, geography)

    paths = [
        f"{TRIPS}/{trip_id}/plan-items",
        f"{TRIPS}/{trip_id}/packing-items",
        f"{TRIPS}/{trip_id}/expenses",
        f"{TRIPS}/{trip_id}/expense-summary",
        f"{TRIPS}/{trip_id}/countdown",
    ]

    for path in paths:
        assert client.get(path).status_code == 401

        assert client.get(
            path, headers=other
        ).status_code == 404

        assert client.get(
            path, headers=owner
        ).status_code == 200

    forbidden = client.post(
        f"{TRIPS}/{trip_id}/packing-items",
        headers=other,
        json={"name": "Passport"},
    )

    assert forbidden.status_code == 404


def test_shared_trip_features_permissions(sql_client, geography, sign_in):
    client, conn = sql_client
    owner, editor, viewer, stranger = sign_in(), sign_in(), sign_in(), sign_in(admin=True)
    path = f"{TRIPS}/{create_trip(client, owner, geography)}"
    for role, account in (("editor", editor), ("viewer", viewer)):
        invitation = invite(client, path, owner, role=role, recipient_user_id=account_id(client, account))
        assert accept(client, account, extract_token(invitation)).raise_for_status().json()["access_role"] == role

    for subpath in ("expenses", "expense-summary", "plan-items", "packing-items", "countdown"):
        for account, status in ((owner, 200), (editor, 200), (viewer, 200), (stranger, 404)):
            assert client.get(f"{path}/{subpath}", headers=account).status_code == status

    category_id = conn.scalar(insert(ExpenseCategory).values(name=f"Test-{uuid4().hex}")
                              .returning(ExpenseCategory.id))
    resources = (
        ("expenses", {"category_id": str(category_id), "amount": "5.00", "spent_on": "2027-06-15"},
         {"amount": "10.00"}),
        ("plan-items", {"title": "Museum", "day_date": "2027-06-15"}, {"title": "Park"}),
        ("packing-items", {"name": "Passport"}, {"is_ready": True}),
    )
    for subpath, payload, changes in resources:
        collection = f"{path}/{subpath}"
        item = client.post(collection, headers=owner, json=payload).raise_for_status().json()
        item_url = f"{collection}/{item['id']}"
        for account, status in ((viewer, 403), (stranger, 404)):
            assert client.post(collection, headers=account, json=payload).status_code == status
            assert client.patch(item_url, headers=account, json=changes).status_code == status
            assert client.delete(item_url, headers=account).status_code == status
        assert client.patch(item_url, headers=editor, json=changes).status_code == 200
        assert client.delete(item_url, headers=editor).status_code == 204
        item = client.post(collection, headers=editor, json=payload).raise_for_status().json()
        assert client.patch(f"{collection}/{item['id']}", headers=owner, json=changes).status_code == 200
        assert client.delete(f"{collection}/{item['id']}", headers=owner).status_code == 204
