import os
from datetime import timedelta
from secrets import token_hex
from typing import Annotated
from uuid import uuid4

import pytest
from fastapi import Depends, Response
from fastapi.testclient import TestClient
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session
from starlette.datastructures import State

from app import security
from app.db import get_db, get_engine
from app.dependencies import require_admin
from app.errors import ApiError
from app.models import AuthSession, User
from main import app


AUTH = "/api/v1/auth"
ME = "/api/v1/users/me"
ORIGIN = "http://127.0.0.1:8000"
CSRF = {"Origin": ORIGIN, "X-CSRF-Protection": "1"}
PASSWORD = "a-long-test-password"


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def new_user() -> dict[str, str]:
    return {"email": f"test-{uuid4().hex}@example.com", "password": PASSWORD, "display_name": "  Test User  "}


@pytest.fixture
def configured_app(monkeypatch):
    monkeypatch.setenv("AUTH_ENV", "local")
    monkeypatch.setenv("AUTH_JWT_SECRET", token_hex(32))
    monkeypatch.setattr(app, "state", State({
        "auth_allowed_origins": [ORIGIN],
        "login_limiter": security.LoginLimiter(),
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
            assert connection.execute(text("SELECT version_num FROM dbo.alembic_version")).scalar_one() == "0002"

            def testing_db():
                with Session(bind=connection, join_transaction_mode="rollback_only") as session:
                    yield session

            monkeypatch.setitem(configured_app.dependency_overrides, get_db, testing_db)
            with TestClient(configured_app, base_url=ORIGIN) as client:
                yield client, connection
        finally:
            transaction.rollback()


def test_swagger_lists_auth_routes(configured_app):
    with TestClient(configured_app) as client:
        docs = client.get("/docs")
        assert docs.status_code == 200 and "Swagger UI" in docs.text
        schema = client.get("/openapi.json").json()
        assert set(f"{AUTH}/{action}" for action in ("register", "login", "refresh", "logout")) <= schema["paths"].keys()
        assert schema["paths"][ME]["get"]["security"] == [{"HTTPBearer": []}]
        assert any(p["name"] == "x-csrf-protection" for p in schema["paths"][f"{AUTH}/refresh"]["post"]["parameters"])


def test_password_hash_and_jwt_purpose(configured_app):
    hashed = security.passwords.hash(PASSWORD)
    assert hashed.startswith("$argon2id$")
    assert security.verify_password(PASSWORD, hashed)
    assert not security.verify_password(PASSWORD, None)
    sid = uuid4()
    token = security.issue_token("refresh", 1, sid, security.utc_now() + timedelta(seconds=30))
    assert security.read_token(token, "refresh") == (1, sid)
    with pytest.raises(ApiError, match="Invalid or expired session"):
        security.read_token(token, "access")


def test_production_cookie(monkeypatch):
    monkeypatch.setenv("AUTH_ENV", "production")
    response = Response()
    security.set_refresh_cookie(response, "placeholder", security.utc_now() + timedelta(minutes=5))
    cookie = response.headers["set-cookie"]
    assert cookie.startswith("__Secure-travelbook_refresh=")
    assert all(attribute in cookie for attribute in ("Secure", "HttpOnly", "SameSite=strict", "Path=/api/v1/auth"))
    assert "Domain=" not in cookie


def test_registration_validation_and_duplicate(sql_client):
    client, conn = sql_client
    payload = new_user()
    denied = client.post(f"{AUTH}/register", json={**payload, "role": "admin"})
    assert denied.status_code == 422
    assert denied.json()["error"]["code"] == "validation_error"
    assert PASSWORD not in denied.text
    malformed = client.post(f"{AUTH}/register", json={**payload, "email": "invalid", "password": "p9!"})
    assert malformed.status_code == 422
    assert "p9!" not in malformed.text

    created = client.post(f"{AUTH}/register", json={**payload, "email": payload["email"].upper()})
    assert created.status_code == 201
    assert created.json()["email"] == payload["email"]
    assert created.json()["display_name"] == "Test User"
    assert created.json()["role"] == "user"
    assert set(created.json()) == {"id", "email", "display_name", "role", "created_at"}
    hashed = conn.scalar(select(User.password_hash).where(User.email == payload["email"]))
    assert hashed.startswith("$argon2id$") and hashed != PASSWORD
    duplicate = client.post(f"{AUTH}/register", json=payload)
    assert duplicate.status_code == 409


def test_login_refresh_and_logout(sql_client):
    client, conn = sql_client
    payload = new_user()
    client.post(f"{AUTH}/register", json=payload).raise_for_status()
    credentials = {field: payload[field] for field in ("email", "password")}
    denied = client.post(f"{AUTH}/login", json={**credentials, "password": "incorrect-password"}, headers=CSRF)
    assert denied.status_code == 401
    assert denied.json()["error"]["code"] == "invalid_credentials"
    assert client.post(f"{AUTH}/login", json=credentials).status_code == 403
    login = client.post(f"{AUTH}/login", json=credentials, headers=CSRF)
    assert login.status_code == 200
    assert set(login.json()) == {"access_token", "token_type", "expires_in"}
    assert "HttpOnly" in login.headers["set-cookie"]
    assert "SameSite=strict" in login.headers["set-cookie"]
    access = login.json()["access_token"]
    refresh = client.cookies.get(security.cookie_name())
    _, sid = security.read_token(refresh, "refresh")
    digest = conn.scalar(select(AuthSession.refresh_hash).where(AuthSession.id == sid))
    assert digest == security.token_hash(refresh)
    assert client.get(ME, headers=bearer(refresh)).status_code == 401
    assert client.get(ME, headers=bearer(access)).status_code == 200

    assert client.post(f"{AUTH}/refresh").status_code == 403
    assert client.post(f"{AUTH}/refresh", headers={**CSRF, "Origin": "https://other.invalid"}).status_code == 403
    rotated = client.post(f"{AUTH}/refresh", headers=CSRF)
    assert rotated.status_code == 200
    assert client.cookies.get(security.cookie_name()) != refresh
    new_access = rotated.json()["access_token"]
    assert client.get(ME, headers=bearer(new_access)).status_code == 200
    current_refresh = client.cookies.get(security.cookie_name())
    assert client.post(f"{AUTH}/logout").status_code == 403
    logged_out = client.post(f"{AUTH}/logout", headers=CSRF)
    assert logged_out.status_code == 204 and logged_out.content == b""
    assert "Max-Age=0" in logged_out.headers["set-cookie"]
    assert client.get(ME, headers=bearer(new_access)).status_code == 401
    assert client.post(f"{AUTH}/refresh", headers={**CSRF, "Cookie": f"{security.cookie_name()}={current_refresh}"}).status_code == 401


def test_replayed_refresh_revokes_entire_session(sql_client):
    client, _ = sql_client
    payload = new_user()
    client.post(f"{AUTH}/register", json=payload).raise_for_status()
    credentials = {field: payload[field] for field in ("email", "password")}
    client.post(f"{AUTH}/login", json=credentials, headers=CSRF).raise_for_status()
    original = client.cookies.get(security.cookie_name())
    rotated = client.post(f"{AUTH}/refresh", headers=CSRF)
    new_access = rotated.raise_for_status().json()["access_token"]
    assert client.get(ME, headers=bearer(new_access)).status_code == 200
    replay = client.post(f"{AUTH}/refresh", headers={**CSRF, "Cookie": f"{security.cookie_name()}={original}"})
    assert replay.status_code == 401
    assert client.get(ME, headers=bearer(new_access)).status_code == 401
    assert client.post(f"{AUTH}/refresh", headers=CSRF).status_code == 401


def test_roles_checked_against_database(sql_client, monkeypatch):
    client, conn = sql_client
    monkeypatch.setattr(app.router, "routes", list(app.router.routes))

    @app.get("/test-only/admin", include_in_schema=False)
    def admin_view(user: Annotated[User, Depends(require_admin)]):
        return {"role": user.role}

    payload = new_user()
    client.post(f"{AUTH}/register", json=payload).raise_for_status()
    credentials = {field: payload[field] for field in ("email", "password")}
    login = client.post(f"{AUTH}/login", json=credentials, headers=CSRF).raise_for_status()
    headers = bearer(login.json()["access_token"])
    assert client.get("/test-only/admin").status_code == 401
    assert client.get("/test-only/admin", headers=headers).status_code == 403
    conn.execute(update(User).where(User.email == payload["email"]).values(role="admin"))
    assert client.get("/test-only/admin", headers=headers).json() == {"role": "admin"}
    assert client.get(ME, headers=headers).json()["role"] == "admin"
    conn.execute(update(User).where(User.email == payload["email"]).values(role="user"))
    assert client.get("/test-only/admin", headers=headers).status_code == 403


def test_login_rate_limit(sql_client, monkeypatch):
    client, _ = sql_client
    monkeypatch.setattr(security, "monotonic", lambda: 10.0)
    monkeypatch.setattr(app.state.login_limiter, "attempts_per_source", 2)
    credentials = {"email": "missing@example.com", "password": PASSWORD}
    for _ in range(2):
        assert client.post(f"{AUTH}/login", json=credentials, headers=CSRF).status_code == 401
    response = client.post(f"{AUTH}/login", json=credentials, headers=CSRF)
    assert response.status_code == 429
    assert response.headers["retry-after"] == "50"
