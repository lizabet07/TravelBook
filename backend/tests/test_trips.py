from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import insert, select

from app.models import Attraction, Expense, ExpenseCategory, TripCity, TripPlanItem


TRIPS = "/api/v1/trips"


def test_swagger_lists_trip_methods(configured_app):
    with TestClient(configured_app) as client:
        paths = client.get("/openapi.json").raise_for_status().json()["paths"]
    assert set(paths[TRIPS]) == {"get", "post"}
    assert set(paths[f"{TRIPS}/{{trip_id}}"]) == {"get", "patch", "delete"}
    assert {parameter["name"] for parameter in paths[TRIPS]["get"]["parameters"]} == {
        "q", "status", "country_id", "city_id", "limit", "offset", "scope"
    }


def test_trip_crud_and_city_replacement(sql_client, geography, sign_in):
    client, conn = sql_client
    owner = sign_in()
    created = client.post(TRIPS, headers=owner, json={
        "title": "  Две столицы  ",
        "status": "planned",
        "description": "На неделю",
        "start_date": "2027-01-03",
        "end_date": "2027-01-09",
        "budget": "1234.50",
        "currency": "EUR",
        "city_ids": [geography["paris"], geography["moscow"]],
    })
    assert created.status_code == 201
    trip = created.json()
    path = f"{TRIPS}/{trip['id']}"
    assert trip["title"] == "Две столицы" and trip["budget"] == "1234.50"
    assert trip["city_ids"] == [geography["moscow"], geography["paris"]]
    assert trip["created_at"].endswith("Z") and trip["updated_at"].endswith("Z")
    assert client.get(path, headers=owner).json() == trip
    updated = client.patch(path, headers={**owner, "If-Match": created.headers["etag"]}, json={
        "status": "visited",
        "budget": None,
        "description": None,
        "city_ids": [geography["moscow"], geography["kazan"]],
    }).raise_for_status().json()
    assert updated["status"] == "visited" and updated["budget"] is None and updated["description"] is None
    assert updated["city_ids"] == [geography["moscow"], geography["kazan"]]
    assert updated["start_date"] == "2027-01-03"
    assert client.get(path, headers=owner).json() == updated
    deleted = client.delete(path, headers=owner)
    assert deleted.status_code == 204 and deleted.content == b""
    assert client.get(path, headers=owner).status_code == 404
    assert conn.scalars(select(TripCity.city_id).where(TripCity.trip_id == int(trip["id"]))).all() == []


def test_trip_owner_is_required_even_for_admin(sql_client, geography, sign_in):
    client, _ = sql_client
    owner = sign_in()
    other = sign_in(admin=True)
    trip = client.post(TRIPS, headers=owner, json={
        "title": "Личная поездка", "status": "wishlist", "currency": "RUB", "city_ids": [geography["kazan"]],
    }).raise_for_status().json()
    path = f"{TRIPS}/{trip['id']}"
    assert client.get(TRIPS).status_code == 401
    assert client.get(TRIPS, headers=other).json()["items"] == []
    assert client.get(path, headers=other).status_code == 404
    assert client.patch(path, headers=other, json={"title": "Недоступно"}).status_code == 404
    assert client.delete(path, headers=other).status_code == 404
    assert client.get(path, headers=owner).json() == trip


def test_search_geographic_filters_and_pagination(sql_client, geography, sign_in):
    client, _ = sql_client
    owner = sign_in()

    def create(title, *cities, status="wishlist"):
        data = {"title": title, "status": status, "currency": "RUB", "city_ids": cities}
        if status != "wishlist":
            data.update(start_date="2027-03-01", end_date="2027-03-01")
        return client.post(TRIPS, headers=owner, json=data).raise_for_status().json()["id"]

    both = create("Путешествие 50%_[~]", geography["moscow"], geography["paris"])
    north = create("Только север", geography["moscow"], geography["kazan"], status="planned")
    south = create("Поездка 50YXQ", geography["paris"])

    def result(**params):
        response = client.get(TRIPS, headers=owner, params=params).raise_for_status().json()
        return [trip["id"] for trip in response["items"]], response["total"]

    assert result(limit=1, offset=1) == ([north], 3)
    assert result(offset=3) == ([], 3)
    assert result(offset=10**30) == ([], 3)
    assert result(q="  ПУТЕШЕСТВИЕ  ") == ([both], 1)
    assert result(q="50%_[~]") == ([both], 1)
    assert result(q="пАРИЖ") == ([both, south], 2)
    assert result(q="северная", country_id=geography["north"]) == ([both, north], 2)
    assert result(q="Париж", country_id=geography["north"]) == ([], 0)
    assert result(country_id=geography["north"], city_id=geography["paris"]) == ([], 0)
    assert result(country_id=geography["north"], city_id=geography["moscow"], status="planned") == ([north], 1)
    assert result(city_id=str(2**63 - 1)) == ([], 0)
    assert client.get(TRIPS, headers=owner, params={"limit": 101}).status_code == 422
    assert client.get(TRIPS, headers=owner, params={"q": "x" * 121}).status_code == 422


def test_trip_validation_uses_persisted_fields_in_patch(sql_client, geography, sign_in):
    client, _ = sql_client
    owner = sign_in()
    body = {"title": "План", "status": "wishlist", "currency": "RUB", "city_ids": [geography["moscow"]]}
    invalid = (
        {"city_ids": []},
        {"city_ids": [geography["moscow"], "0" + geography["moscow"]]},
        {"city_ids": [str(2**63 - 1)]},
        {"city_ids": [int(geography["moscow"])]},
        {"currency": "ZZZ"},
        {"status": "planned"},
        {"start_date": "2027-03-01"},
        {"start_date": "2027-02-28", "end_date": "2027-02-25"},
        {"start_date": "2027-02-30", "end_date": "2027-03-01"},
        {"start_date": 1800000000, "end_date": "2027-03-01"},
        {"budget": "-1.00"},
        {"budget": "10000000000.00"},
        {"budget": 1.99},
        {"budget": "1.999"},
    )
    for fields in invalid:
        assert client.post(TRIPS, headers=owner, json={**body, **fields}).status_code == 422, fields
    assert client.get(TRIPS, headers=owner).json()["total"] == 0
    trip = client.post(TRIPS, headers=owner, json=body).raise_for_status().json()
    path = f"{TRIPS}/{trip['id']}"
    headers = {**owner, "If-Match": client.get(path, headers=owner).headers["etag"]}
    for fields in ({}, {"title": None}, {"city_ids": []}, {"status": "planned"}, {"end_date": "2027-03-01"}):
        assert client.patch(path, headers=headers, json=fields).status_code == 422, fields
    result = client.patch(path, headers=headers, json={
        "status": "planned", "start_date": "2027-03-01", "end_date": "2027-03-04", "budget": "0.00"
    }).raise_for_status()
    planned = result.json()
    assert planned["budget"] == "0.00"
    assert client.patch(path, headers={**owner, "If-Match": result.headers["etag"]},
                        json={"start_date": "2027-03-05"}).status_code == 422
    assert client.get(path, headers=owner).json() == planned


def test_patch_respects_existing_plan_and_expense_relationships(sql_client, geography, sign_in):
    client, conn = sql_client
    owner = sign_in()
    trip = client.post(TRIPS, headers=owner, json={
        "title": "С планом", "status": "planned", "currency": "EUR",
        "start_date": "2027-03-01", "end_date": "2027-03-04", "city_ids": [geography["moscow"], geography["paris"]],
    }).raise_for_status().json()
    trip_id = int(trip["id"])
    attraction = conn.scalar(insert(Attraction).values(city_id=int(geography["paris"]), name="Museum").returning(Attraction.id))
    category = conn.scalar(insert(ExpenseCategory).values(name=f"test-{uuid4().hex}").returning(ExpenseCategory.id))
    conn.execute(insert(TripPlanItem).values(trip_id=trip_id, day_date="2027-03-04", title="Visit", attraction_id=attraction))
    conn.execute(insert(Expense).values(trip_id=trip_id, category_id=category, amount=5, spent_on="2027-03-01"))

    path = f"{TRIPS}/{trip_id}"
    headers = {**owner, "If-Match": client.get(path, headers=owner).headers["etag"]}
    for fields, code in (
        ({"end_date": "2027-03-03"}, "trip_dates_conflict"),
        ({"city_ids": [geography["moscow"]]}, "trip_cities_conflict"),
        ({"currency": "RUB"}, "trip_currency_conflict"),
    ):
        response = client.patch(path, headers=headers, json=fields)
        assert response.status_code == 409
        assert response.json()["error"]["code"] == code
    assert client.get(path, headers=owner).json() == trip
