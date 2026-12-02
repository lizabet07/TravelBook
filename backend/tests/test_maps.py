from fastapi.testclient import TestClient
from sqlalchemy import insert, select, update

from app.models import Attraction, City, Country


USER_MAP = "/api/v1/users/me/map"
TRIPS = "/api/v1/trips"


def create_trip(client, headers, status, *cities):
    data = {"title": "Map test", "status": status, "currency": "EUR", "city_ids": cities}
    if status != "wishlist":
        data.update(start_date="2027-01-03", end_date="2027-01-10")
    return client.post(TRIPS, headers=headers, json=data).raise_for_status().json()["id"]


def paris_catalog(connection):
    country_id = connection.scalar(select(Country.id).where(Country.code == "FR"))
    if country_id is None:
        country_id = connection.scalar(insert(Country).values(code="FR", name="Франция").returning(Country.id))
    city_id = connection.scalar(select(City.id).where(
        City.country_id == country_id, City.name == "Париж", City.region == "Иль-де-Франс",
    ))
    if city_id is None:
        city_id = connection.scalar(insert(City).values(
            country_id=country_id, name="Париж", region="Иль-де-Франс",
        ).returning(City.id))
    tower_id = connection.scalar(select(Attraction.id).where(
        Attraction.city_id == city_id, Attraction.name == "Эйфелева башня",
    ).order_by(Attraction.id).limit(1))
    if tower_id is None:
        tower_id = connection.scalar(insert(Attraction).values(
            city_id=city_id, name="Эйфелева башня",
        ).returning(Attraction.id))
    connection.execute(update(City).where(City.id == city_id).values(latitude=48.856667, longitude=2.352222))
    connection.execute(update(Attraction).where(Attraction.id == tower_id).values(latitude=48.858297, longitude=2.294478))
    return str(city_id), str(tower_id)


def test_maps_are_in_openapi_with_bearer_auth(configured_app):
    with TestClient(configured_app) as client:
        paths = client.get("/openapi.json").raise_for_status().json()["paths"]
    for path in (USER_MAP, f"{TRIPS}/{{trip_id}}/map"):
        assert set(paths[path]) == {"get"}
        assert paths[path]["get"]["security"] == [{"HTTPBearer": []}]


def test_user_map_deduplicates_and_isolates_trip_statuses(sql_client, geography, sign_in):
    client, _ = sql_client
    owner = sign_in()
    other = sign_in()
    assert client.get(USER_MAP).status_code == 401
    assert client.get(USER_MAP, headers=owner).json() == {"countries": [], "visited_cities": []}

    create_trip(client, owner, "visited", geography["moscow"], geography["kazan"])
    create_trip(client, owner, "visited", geography["moscow"])
    create_trip(client, owner, "planned", geography["moscow"], geography["paris"])
    create_trip(client, owner, "wishlist", geography["paris"], geography["kazan"])
    create_trip(client, other, "visited", geography["paris"])

    response = client.get(USER_MAP, headers=owner).raise_for_status()
    assert response.headers["cache-control"] == "private, no-store"
    result = response.json()
    assert [(country["id"], country["statuses"], country["display_status"]) for country in result["countries"]] == [
        (geography["north"], ["visited", "planned", "wishlist"], "visited"),
        (geography["south"], ["planned", "wishlist"], "planned"),
    ]
    assert all(len(country["code"]) == 2 for country in result["countries"])
    assert [city["id"] for city in result["visited_cities"]] == [geography["moscow"], geography["kazan"]]
    assert all(city["coordinates"] is None for city in result["visited_cities"])
    assert client.get(USER_MAP, headers=other).json()["visited_cities"][0]["id"] == geography["paris"]


def test_trip_map_returns_known_and_unknown_points_for_selected_cities(sql_client, geography, sign_in):
    client, conn = sql_client
    owner = sign_in()
    other = sign_in(admin=True)
    paris, tower = paris_catalog(conn)
    unnamed_coordinates = str(conn.scalar(insert(Attraction).values(
        city_id=int(geography["moscow"]), name="Локальный музей", address="Тестовая улица, 7",
    ).returning(Attraction.id)))
    outside = str(conn.scalar(insert(Attraction).values(
        city_id=int(geography["kazan"]), name="Музей вне путешествия",
    ).returning(Attraction.id)))
    trip_id = create_trip(client, owner, "planned", paris, geography["moscow"])
    path = f"{TRIPS}/{trip_id}/map"

    assert client.get(path).status_code == 401
    assert client.get(path, headers=other).status_code == 404
    assert client.get(f"{TRIPS}/{2**63 - 1}/map", headers=owner).status_code == 404
    assert client.get(path, headers=owner, params={"limit": 101}).status_code == 422
    response = client.get(path, headers=owner).raise_for_status()
    assert response.headers["cache-control"] == "private, no-store"
    result = response.json()
    assert result["trip_id"] == trip_id and result["status"] == "planned"
    assert all(country["display_status"] == "planned" for country in result["countries"])
    cities = {city["id"]: city for city in result["cities"]}
    assert set(cities) == {paris, geography["moscow"]}
    assert cities[paris]["coordinates"] == {"latitude": 48.856667, "longitude": 2.352222}
    assert cities[geography["moscow"]]["coordinates"] is None
    attractions = {attraction["id"]: attraction for attraction in result["attractions"]["items"]}
    assert outside not in attractions
    assert attractions[tower]["coordinates"] == {"latitude": 48.858297, "longitude": 2.294478}
    assert attractions[unnamed_coordinates]["coordinates"] is None
    assert attractions[unnamed_coordinates]["address"] == "Тестовая улица, 7"

    visited_id = create_trip(client, owner, "visited", paris)
    assert visited_id != trip_id
    assert client.get(USER_MAP, headers=owner).json()["visited_cities"] == [cities[paris]]
    page = client.get(path, headers=owner, params={"limit": 1, "offset": 1}).raise_for_status().json()
    assert page["attractions"] == {
        "items": result["attractions"]["items"][1:2],
        "total": result["attractions"]["total"], "limit": 1, "offset": 1,
    }
    assert page["cities"] == result["cities"]


def test_coordinate_lookup_uses_the_row_even_for_duplicate_names(sql_client, sign_in):
    client, conn = sql_client
    owner = sign_in()
    paris, tower = paris_catalog(conn)
    duplicate = str(conn.scalar(insert(Attraction).values(
        city_id=int(paris), name="Эйфелева башня",
    ).returning(Attraction.id)))
    trip_id = create_trip(client, owner, "wishlist", paris)
    path = f"{TRIPS}/{trip_id}/map"
    result = client.get(path, headers=owner).raise_for_status().json()
    positions = {
        row["id"]: index for index, row in enumerate(result["attractions"]["items"])
        if row["id"] in {tower, duplicate}
    }
    assert set(positions) == {tower, duplicate}
    for attraction, offset in positions.items():
        response = client.get(path, headers=owner, params={"limit": 1, "offset": offset}).raise_for_status()
        item = response.json()["attractions"]["items"][0]
        assert item["id"] == attraction
        assert item["coordinates"] == (
            {"latitude": 48.858297, "longitude": 2.294478} if attraction == tower else None
        )
