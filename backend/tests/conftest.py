import os
from secrets import token_hex
from string import ascii_uppercase
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import insert, select, text, update
from sqlalchemy.orm import Session
from starlette.datastructures import State

from app import security
from app.db import get_db, get_engine
from app.models import City, Country, User
from main import app


ORIGIN = "http://127.0.0.1:8000"
AUTH = "/api/v1/auth"
CSRF = {"Origin": ORIGIN, "X-CSRF-Protection": "1"}


@pytest.fixture
def configured_app(monkeypatch):
    monkeypatch.setenv("AUTH_ENV", "local")
    monkeypatch.setenv("TRIP_INVITE_FRONTEND_URL", "http://127.0.0.1:5173")
    monkeypatch.setenv("AUTH_JWT_SECRET", token_hex(32))
    monkeypatch.setattr(app, "state", State({
        "auth_allowed_origins": [ORIGIN],
        "login_limiter": security.LoginLimiter(),
        "invitation_limiter": security.InvitationLimiter(),
    }))
    security.signing_key.cache_clear()
    yield app
    security.signing_key.cache_clear()


@pytest.fixture
def sql_client(configured_app, monkeypatch):
    if os.getenv("TRAVELBOOK_SQL_TESTS") != "1":
        pytest.skip("Set TRAVELBOOK_SQL_TESTS=1 to run against your local TravelBook database")
    with get_engine().connect() as connection:
        transaction = connection.begin()
        try:
            assert connection.execute(text("SELECT DB_NAME()")).scalar_one() == "TravelBook"
            assert connection.execute(text("SELECT version_num FROM dbo.alembic_version")).scalar_one() == "0004"

            def testing_db():
                with Session(bind=connection, join_transaction_mode="rollback_only") as session:
                    yield session

            monkeypatch.setitem(configured_app.dependency_overrides, get_db, testing_db)
            with TestClient(configured_app, base_url=ORIGIN) as client:
                yield client, connection
        finally:
            transaction.rollback()


@pytest.fixture
def sign_in(sql_client):
    client, connection = sql_client

    def signed_in(*, admin=False):
        credentials = {"email": f"test-{uuid4().hex}@example.com", "password": "example-travel-password"}
        user = client.post(
            f"{AUTH}/register", json={**credentials, "display_name": "Integration test user"}
        ).raise_for_status().json()
        if admin:
            connection.execute(update(User).where(User.id == int(user["id"])).values(role="admin"))
        login = client.post(f"{AUTH}/login", json=credentials, headers=CSRF).raise_for_status().json()
        return {"Authorization": f"Bearer {login['access_token']}"}

    return signed_in


@pytest.fixture
def geography(sql_client):
    _, connection = sql_client
    used = set(connection.scalars(select(Country.code)))
    free = (a + b for a in ascii_uppercase for b in ascii_uppercase if a + b not in used)
    north = connection.scalar(insert(Country).values(code=next(free), name="Северная страна").returning(Country.id))
    south = connection.scalar(insert(Country).values(code=next(free), name="Южная страна").returning(Country.id))
    moscow = connection.scalar(insert(City).values(country_id=north, name="Москва").returning(City.id))
    kazan = connection.scalar(insert(City).values(country_id=north, name="Казань").returning(City.id))
    paris = connection.scalar(insert(City).values(country_id=south, name="Париж").returning(City.id))
    return {"north": str(north), "south": str(south), "moscow": str(moscow), "kazan": str(kazan), "paris": str(paris)}
