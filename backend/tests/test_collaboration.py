import os
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from hashlib import sha256
from threading import Barrier
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select, text, update

from app.db import get_engine
from app.models import City, Trip, TripInvitation, TripMember, User
from app.errors import ApiError
from app.services.collaboration import invitation_origin, utc_now
from conftest import AUTH, CSRF, ORIGIN


TRIPS = "/api/v1/trips"
ACCEPT = "/api/v1/trip-invitations/accept"


def create_trip(client, owner, city_id):
    return client.post(TRIPS, headers=owner, json={
        "title": "Shared trip", "status": "wishlist", "currency": "EUR", "city_ids": [str(city_id)],
    }).raise_for_status()


def account_id(client, headers):
    return client.get("/api/v1/users/me", headers=headers).raise_for_status().json()["id"]


def extract_token(invite):
    return parse_qs(urlsplit(invite["invite_url"]).fragment)["token"][0]


def invite(client, path, owner, **data):
    return client.post(f"{path}/invitations", headers=owner, json=data).raise_for_status().json()


def accept(client, headers, token):
    return client.post(ACCEPT, headers=headers, json={"token": token})


def test_production_invitation_origin_requires_https(monkeypatch):
    monkeypatch.setenv("AUTH_ENV", "production")
    for candidate in ("", "http://travelbook.example", "https://travelbook.example/?secret=1",
                      "https://travelbook.example@unexpected.example"):
        monkeypatch.setenv("TRIP_INVITE_FRONTEND_URL", candidate)
        with pytest.raises(ApiError) as error:
            invitation_origin()
        assert error.value.status_code == 503
    monkeypatch.setenv("TRIP_INVITE_FRONTEND_URL", "https://travelbook.example/")
    assert invitation_origin() == "https://travelbook.example"


def test_collaboration_roles_scope_and_private_photos(sql_client, geography, sign_in):
    client, conn = sql_client
    owner, viewer, editor, stranger = sign_in(), sign_in(), sign_in(), sign_in(admin=True)
    trip = create_trip(client, owner, geography["paris"]).json()
    path = f"{TRIPS}/{trip['id']}"
    legacy = client.patch(path, headers=owner, json={"description": "Legacy private edit"})
    assert legacy.status_code == 200 and legacy.headers["etag"]
    viewer_id, editor_id, owner_id = (account_id(client, headers) for headers in (viewer, editor, owner))
    available = invite(client, path, owner)
    token = extract_token(available)
    assert len(token) == 43 and available["invite_url"].startswith("http://127.0.0.1:5173/invite#token=")
    stored = conn.scalar(select(TripInvitation.token_hash).where(TripInvitation.id == int(available["id"])))
    assert stored == sha256(token.encode()).digest() and stored != token.encode()
    assert accept(client, {}, token).status_code == 401
    first = accept(client, viewer, token).raise_for_status().json()
    assert first == {"trip_id": trip["id"], "access_role": "viewer"}
    assert accept(client, viewer, token).json() == first
    assert client.patch(path, headers=owner, json={"description": "Missing shared version"}).status_code == 428
    assert accept(client, stranger, token).status_code == 404
    targeted_viewer = invite(client, path, owner, role="editor", recipient_user_id=viewer_id)
    assert accept(client, viewer, extract_token(targeted_viewer)).json() == first

    editor_link = invite(client, path, owner, role="editor", recipient_user_id=editor_id)
    assert accept(client, viewer, extract_token(editor_link)).status_code == 404
    assert accept(client, editor, extract_token(editor_link)).json()["access_role"] == "editor"
    assert client.get(path, headers=stranger).status_code == 404
    assert client.get(f"{path}/map", headers=viewer).status_code == 200
    assert client.get(f"{path}/photos", headers=editor).status_code == 403
    assert client.get(f"{path}/photos/42/content", headers=viewer).status_code == 403
    assert client.get(f"{path}/invitations", headers=editor).status_code == 403
    assert client.post(f"{path}/invitations", headers=editor, json={}).status_code == 403
    assert client.delete(path, headers=editor).status_code == 403
    assert client.delete(f"{path}/members/me", headers=owner).status_code == 409
    assert client.delete(f"{path}/members/{owner_id}", headers=owner).status_code == 409

    members = client.get(f"{path}/members", headers=viewer).raise_for_status().json()
    assert [(m["user_id"], m["role"]) for m in members["items"]] == [
        (owner_id, "owner"), (viewer_id, "viewer"), (editor_id, "editor"),
    ]
    assert all(set(m) == {"user_id", "name", "role", "joined_at"} for m in members["items"])
    assert client.get(f"{path}/members", headers=viewer, params={"limit": 1, "offset": 1}).json()["items"] == [
        members["items"][1],
    ]
    assert client.get(TRIPS, headers=viewer).json()["items"] == []
    assert client.get(TRIPS, headers=viewer, params={"scope": "shared"}).json()["items"][0]["access_role"] == "viewer"
    assert client.get(TRIPS, headers=owner, params={"scope": "all"}).json()["total"] == 1
    assert client.get(TRIPS, headers=stranger, params={"scope": "all"}).json()["total"] == 0
    assert client.get("/api/v1/users/me/map", headers=viewer).json() == {"countries": [], "visited_cities": []}

    view_tag = client.get(path, headers=viewer).headers["etag"]
    assert client.patch(path, headers={**viewer, "If-Match": view_tag}, json={"title": "Blocked"}).status_code == 403
    etag = client.get(path, headers=editor).headers["etag"]
    assert client.patch(path, headers=editor, json={"title": "Missing version"}).status_code == 428
    edited = client.patch(path, headers={**editor, "If-Match": etag},
                          json={"city_ids": [geography["kazan"]]}).raise_for_status()
    assert edited.json()["city_ids"] == [geography["kazan"]] and edited.headers["etag"] != etag
    assert client.patch(path, headers={**editor, "If-Match": etag}, json={"title": "Old version"}).status_code == 412
    assert client.patch(f"{path}/members/{editor_id}", headers=owner, json={"role": "owner"}).status_code == 422
    assert client.patch(f"{path}/members/{editor_id}", headers=viewer, json={"role": "editor"}).status_code == 403
    assert client.patch(f"{path}/members/{editor_id}", headers=owner, json={"role": "viewer"}).status_code == 200
    assert client.patch(path, headers={**editor, "If-Match": edited.headers["etag"]},
                        json={"title": "Old permissions"}).status_code == 403


def test_invitation_expiry_revocation_and_removal(sql_client, geography, sign_in):
    client, conn = sql_client
    owner, member, other = sign_in(), sign_in(), sign_in()
    owner_id, member_id = account_id(client, owner), account_id(client, member)
    path = f"{TRIPS}/{create_trip(client, owner, geography['moscow']).json()['id']}"
    assert client.post(f"{path}/invitations", headers=owner, json={"role": "editor"}).status_code == 422
    assert client.post(f"{path}/invitations", headers=owner, json={
        "recipient_user_id": owner_id,
    }).status_code == 422
    expires = invite(client, path, owner)
    now = utc_now()
    conn.execute(update(TripInvitation).where(TripInvitation.id == int(expires["id"])).values(
        created_at=now - timedelta(days=2), expires_at=now - timedelta(days=1),
    ))
    assert accept(client, member, extract_token(expires)).status_code == 404
    revoked = invite(client, path, owner)
    assert client.delete(f"{path}/invitations/{revoked['id']}", headers=owner).status_code == 204
    assert accept(client, member, extract_token(revoked)).status_code == 404
    live = invite(client, path, owner)
    assert accept(client, member, extract_token(live)).status_code == 200
    open_link = invite(client, path, owner)
    assigned = invite(client, path, owner, recipient_user_id=member_id)
    separate = invite(client, path, owner, recipient_user_id=account_id(client, other))

    assert client.delete(f"{path}/members/{member_id}", headers=owner).status_code == 204
    assert client.get(path, headers=member).status_code == 404
    assert client.get(f"{path}/map", headers=member).status_code == 404
    for spent in (live, open_link, assigned):
        assert accept(client, member, extract_token(spent)).status_code == 404
    assert accept(client, other, extract_token(separate)).status_code == 200
    assert client.delete(f"{path}/members/me", headers=other).status_code == 204
    assert client.get(f"{path}/members", headers=other).status_code == 404
    assert accept(client, other, extract_token(separate)).status_code == 404

    invitations = client.get(f"{path}/invitations", headers=owner).raise_for_status()
    assert invitations.headers["cache-control"] == "private, no-store"
    assert extract_token(live) not in invitations.text
    states = {item["id"]: item["status"] for item in invitations.json()["items"]}
    assert states == {
        expires["id"]: "expired", revoked["id"]: "revoked", live["id"]: "accepted",
        open_link["id"]: "revoked", assigned["id"]: "revoked", separate["id"]: "accepted",
    }


def test_invite_link_uses_configured_origin_and_limits_attempts(sql_client, geography, sign_in, monkeypatch):
    from main import app

    client, _ = sql_client
    owner = sign_in()
    path = f"{TRIPS}/{create_trip(client, owner, geography['moscow']).json()['id']}"
    url = client.post(f"{path}/invitations", headers={**owner, "Host": "attacker.invalid"}, json={})
    assert url.raise_for_status().json()["invite_url"].startswith("http://127.0.0.1:5173/")
    monkeypatch.setattr(app.state.invitation_limiter, "attempts_per_source", 1)
    assert accept(client, owner, "z" * 43).status_code == 404
    denied = accept(client, owner, "x" * 43)
    assert denied.status_code == 429 and "retry-after" in denied.headers


def test_parallel_invite_acceptance_and_edits_use_separate_sql_transactions(configured_app):
    if os.getenv("TRAVELBOOK_SQL_TESTS") != "1":
        pytest.skip("Set TRAVELBOOK_SQL_TESTS=1 to test SQL Server concurrency")
    engine = get_engine()
    with engine.connect() as conn:
        assert conn.scalar(text("SELECT DB_NAME()")) == "TravelBook"
        city_id = conn.scalar(select(City.id).order_by(City.id).limit(1))
    assert city_id is not None, "Run backend/seed_data.py for the concurrency test"
    created_users = []
    trip_id = None

    with TestClient(configured_app, base_url=ORIGIN) as client:
        def sign_up():
            credentials = {"email": f"concurrency-{uuid4().hex}@example.com", "password": "concurrency-test-password"}
            registered = client.post(f"{AUTH}/register", json={
                **credentials, "display_name": "Concurrency test user",
            }).raise_for_status().json()
            created_users.append(int(registered["id"]))
            token = client.post(f"{AUTH}/login", headers=CSRF, json=credentials).raise_for_status().json()["access_token"]
            return {"Authorization": f"Bearer {token}"}

        def race(operation):
            barrier = Barrier(2, timeout=10)

            def execute(position):
                barrier.wait()
                return operation(position)

            with ThreadPoolExecutor(max_workers=2) as pool:
                return list(pool.map(execute, (0, 1)))

        try:
            owner, first, second = sign_up(), sign_up(), sign_up()
            trip_id = int(create_trip(client, owner, city_id).json()["id"])
            path = f"{TRIPS}/{trip_id}"
            participants = [first, second]
            token = extract_token(invite(client, path, owner))
            results = race(lambda i: accept(client, participants[i], token).status_code)
            assert sorted(results) == [200, 404]

            winner, loser = results.index(200), results.index(404)
            winner_id, loser_id = created_users[winner + 1], created_users[loser + 1]
            client.patch(f"{path}/members/{winner_id}", headers=owner, json={"role": "editor"}).raise_for_status()
            targeted = invite(client, path, owner, role="editor", recipient_user_id=str(loser_id))
            accept(client, participants[loser], extract_token(targeted)).raise_for_status()
            with engine.connect() as conn:
                assert set(conn.scalars(select(TripMember.user_id).where(TripMember.trip_id == trip_id))) == {
                    winner_id, loser_id,
                }

            tags = [client.get(path, headers=actor).raise_for_status().headers["etag"] for actor in participants]
            assert tags[0] == tags[1]
            edits = race(lambda i: client.patch(path, headers={**participants[i], "If-Match": tags[i]},
                                               json={"title": f"Concurrent edit {i}"}).status_code)
            assert sorted(edits) == [200, 412]
            assert client.get(path, headers=owner).json()["title"] == f"Concurrent edit {edits.index(200)}"
        finally:
            with engine.begin() as conn:
                if trip_id is not None:
                    conn.execute(delete(Trip).where(Trip.id == trip_id, Trip.user_id == created_users[0]))
                if created_users:
                    conn.execute(delete(User).where(User.id.in_(created_users)))
