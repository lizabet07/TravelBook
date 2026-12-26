from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import insert, select

from app.models import Attraction, Review, User


ATTRACTIONS = "/api/v1/attractions"


def test_catalog_is_documented_in_openapi(configured_app):
    with TestClient(configured_app) as client:
        paths = client.get("/openapi.json").raise_for_status().json()["paths"]
    assert set(paths[ATTRACTIONS]) == {"get", "post"}
    assert set(paths[f"{ATTRACTIONS}/{{attraction_id}}"]) == {"get", "patch", "delete"}
    assert "security" not in paths[ATTRACTIONS]["get"]
    assert paths[ATTRACTIONS]["post"]["security"] == [{"HTTPBearer": []}]


def test_admin_crud_and_public_reads(sql_client, geography, sign_in):
    client, _ = sql_client
    admin = sign_in(admin=True)
    user = sign_in()
    body = {
        "city_id": geography["moscow"],
        "name": "  Новый музей  ",
        "description": "Выставка",
        "address": "Музейная, 1",
    }
    assert client.post(ATTRACTIONS, json=body).status_code == 401
    assert client.post(ATTRACTIONS, headers=user, json=body).status_code == 403
    response = client.post(ATTRACTIONS, headers=admin, json=body)
    assert response.status_code == 201
    item = response.json()
    path = f"{ATTRACTIONS}/{item['id']}"
    assert item == {
        "id": item["id"],
        "city_id": geography["moscow"],
        "name": "Новый музей",
        "description": "Выставка",
        "address": "Музейная, 1",
        "average_rating": None,
        "review_count": 0,
        "coordinates": None,
        "photo": None,
    }
    assert client.get(path).json() == item
    assert client.patch(path, json={"name": "Другой"}).status_code == 401
    assert client.patch(path, headers=user, json={"name": "Другой"}).status_code == 403
    assert client.delete(path).status_code == 401
    assert client.delete(path, headers=user).status_code == 403
    changed = client.patch(path, headers=admin, json={"name": "Галерея", "address": None})
    assert changed.status_code == 200
    assert changed.json() == {**item, "name": "Галерея", "address": None}
    assert client.get(path).json() == changed.json()
    deleted = client.delete(path, headers=admin)
    assert deleted.status_code == 204 and deleted.content == b""
    assert client.get(path).status_code == 404
    assert client.patch(path, headers=admin, json={"name": "Музей"}).status_code == 404
    assert client.delete(path, headers=admin).status_code == 404


def test_list_search_filters_and_pagination(sql_client, geography, sign_in):
    client, _ = sql_client
    admin = sign_in(admin=True)

    def create(city, name, description=None):
        body = {"city_id": city, "name": name, "description": description}
        return client.post(ATTRACTIONS, headers=admin, json=body).raise_for_status().json()["id"]

    museum = create(geography["moscow"], "Музей TEST50 50%_[~]")
    gallery = create(geography["kazan"], "Галерея", description="Музей TEST50")
    other_museum = create(geography["paris"], "МУЗЕЙ TEST50 50XYZ")

    def page(**params):
        return client.get(ATTRACTIONS, params=params).raise_for_status().json()

    def ids(**params):
        return [item["id"] for item in page(**params)["items"]]

    assert ids(q="  мУзЕй test50  ") == [museum, other_museum]
    assert ids(q="50%_[~]") == [museum]
    assert ids(q="Париж", city_id=geography["paris"]) == []
    assert ids(q="Музей TEST50", search_details=True, country_id=geography["north"]) == [museum, gallery]
    assert ids(country_id=geography["north"], city_id=geography["paris"]) == []
    assert ids(country_id=geography["south"], city_id=geography["paris"], q="музей") == [other_museum]
    assert ids(city_id=str(2**63 - 1)) == []

    first = page(country_id=geography["north"], limit=1)
    assert [item["id"] for item in first["items"]] == [museum]
    assert first["next_cursor"] == museum
    assert set(first) == {"items", "limit", "next_cursor"}
    # Removing a previously seen record must not skip the following record.
    assert client.delete(f"{ATTRACTIONS}/{museum}", headers=admin).status_code == 204
    second = page(country_id=geography["north"], limit=1, cursor=first["next_cursor"])
    assert [item["id"] for item in second["items"]] == [gallery]
    assert second["next_cursor"] is None
    assert page(country_id=geography["north"], cursor=gallery)["items"] == []
    assert page(country_id=geography["north"], cursor=str(2**63 - 1))["next_cursor"] is None
    for invalid in ("0", "-1", "abc", str(2**63)):
        assert client.get(ATTRACTIONS, params={"cursor": invalid}).status_code == 422
    assert client.get(ATTRACTIONS, params={"offset": 1}).status_code == 422
    assert client.get(ATTRACTIONS, params={"limit": 101}).status_code == 422
    assert client.get(ATTRACTIONS, params={"q": "x" * 121}).status_code == 422


def test_validation_and_immutable_city(sql_client, geography, sign_in):
    client, _ = sql_client
    admin = sign_in(admin=True)
    body = {"city_id": geography["moscow"], "name": "Музей"}
    for fields in (
        {"city_id": str(2**63 - 1)},
        {"city_id": int(geography["moscow"])},
        {"name": "  "},
        {"name": "x" * 161},
        {"name": "\U0001f600" * 81},
        {"address": "x" * 241},
        {"address": "\U0001f600" * 121},
        {"latitude": 55.75},
    ):
        assert client.post(ATTRACTIONS, headers=admin, json={**body, **fields}).status_code == 422
    item = client.post(ATTRACTIONS, headers=admin, json=body).raise_for_status().json()
    path = f"{ATTRACTIONS}/{item['id']}"
    for fields in ({}, {"name": None}, {"city_id": geography["paris"]}, {"longitude": 37.61}):
        assert client.patch(path, headers=admin, json=fields).status_code == 422
    assert client.get(path).json() == item


def test_existing_ratings_are_aggregated_without_review_endpoints(sql_client, geography, sign_in):
    client, conn = sql_client
    admin = sign_in(admin=True)
    item = client.post(ATTRACTIONS, headers=admin, json={
        "city_id": geography["paris"], "name": "Галерея с оценками",
    }).raise_for_status().json()
    attraction_id = int(item["id"])
    for rating in (5, 4, 4):
        user_id = conn.scalar(
            insert(User).values(
                email=f"rating-{uuid4().hex}@example.com",
                password_hash="unusable-test-fixture",
                display_name="Test reviewer",
            ).returning(User.id)
        )
        conn.execute(insert(Review).values(user_id=user_id, attraction_id=attraction_id, rating=rating))

    path = f"{ATTRACTIONS}/{attraction_id}"
    expected = {**item, "average_rating": 4.33, "review_count": 3}
    assert client.get(path).json() == expected
    page = client.get(ATTRACTIONS, params={"city_id": geography["paris"]}).raise_for_status().json()
    assert page["items"] == [expected] and page["next_cursor"] is None
    assert client.patch(path, headers=admin, json={"address": "1 Rue"}).json() == {**expected, "address": "1 Rue"}
    assert client.delete(path, headers=admin).status_code == 204
    assert conn.scalar(select(Attraction.id).where(Attraction.id == attraction_id)) is None
    assert conn.scalar(select(Review.id).where(Review.attraction_id == attraction_id)) is None
