from io import BytesIO
from pathlib import Path
from struct import pack
from uuid import uuid4
from zlib import crc32

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import ApiError
from app.models import TripPhoto
from app.photo_storage import MAX_PHOTO_BYTES, LocalPhotoStorage, get_photo_storage
from app.services.photos import image_extension, sweep_pending


TRIPS = "/api/v1/trips"


def image_bytes(image_format: str) -> bytes:
    buffer = BytesIO()
    with Image.new("RGB", (4, 3), "teal") as image:
        image.save(buffer, format=image_format)
    return buffer.getvalue()


def create_trip(client, headers, geography) -> str:
    trip = client.post(TRIPS, headers=headers, json={
        "title": "Photos", "status": "wishlist", "currency": "EUR", "city_ids": [geography["paris"]],
    }).raise_for_status().json()
    return f"{TRIPS}/{trip['id']}"


@pytest.fixture
def photo_storage(configured_app, monkeypatch, tmp_path):
    storage = LocalPhotoStorage(tmp_path / "private")
    monkeypatch.setitem(configured_app.dependency_overrides, get_photo_storage, lambda: storage)
    return storage


def test_swagger_describes_multipart_and_binary_content(configured_app):
    with TestClient(configured_app) as client:
        schema = client.get("/openapi.json").raise_for_status().json()
    path = "/api/v1/trips/{trip_id}/photos"
    assert set(schema["paths"][path]) == {"get", "post"}
    upload = schema["paths"][path]["post"]["requestBody"]["content"]["multipart/form-data"]["schema"]
    assert upload["properties"]["file"]["format"] == "binary"
    assert set(schema["paths"][f"{path}/{{photo_id}}/content"]["get"]["responses"]["200"]["content"]) == {
        "image/jpeg", "image/png", "image/webp",
    }


def test_pixel_limit_is_checked_before_decode():
    png = image_bytes("PNG")
    header = pack(">II", 7000, 6000) + png[24:29]
    oversized = png[:16] + header + pack(">I", crc32(b"IHDR" + header)) + png[33:]
    with pytest.raises(ApiError) as error:
        image_extension(oversized)
    assert error.value.status_code == 413


def test_local_storage_rejects_path_traversal(tmp_path):
    storage = LocalPhotoStorage(tmp_path)
    for key in ("../external.png", "C:/outside.jpg", "ordinary.png"):
        with pytest.raises(OSError):
            storage.save(key, b"example")


def test_upload_list_download_and_delete(sql_client, geography, sign_in, photo_storage):
    client, conn = sql_client
    owner = sign_in()
    path = f"{create_trip(client, owner, geography)}/photos"
    photos = []
    for image_format, extension, mime in (
        ("JPEG", ".jpg", "image/jpeg"), ("PNG", ".png", "image/png"), ("WEBP", ".webp", "image/webp")
    ):
        data = image_bytes(image_format)
        uploaded = client.post(path, headers=owner, data={"caption": "Фото"}, files={
            "file": ("../../same-name.bin", data, "text/plain"),
        })
        assert uploaded.status_code == 201
        photo = uploaded.json()
        photos.append(photo)
        assert set(photo) == {"id", "caption", "created_at", "content_url"}
        assert photo["caption"] == "Фото" and photo["created_at"].endswith("Z")
        key = conn.scalar(select(TripPhoto.storage_key).where(TripPhoto.id == int(photo["id"])))
        assert Path(key).suffix == extension and len(Path(key).stem) == 32
        assert photo_storage.read(key) == data
        downloaded = client.get(photo["content_url"], headers=owner)
        assert downloaded.status_code == 200 and downloaded.content == data
        assert downloaded.headers["content-type"] == mime
        assert downloaded.headers["x-content-type-options"] == "nosniff"
        assert downloaded.headers["cache-control"] == "private, no-store"
    assert len(set(conn.scalars(select(TripPhoto.storage_key).where(
        TripPhoto.id.in_([int(photo["id"]) for photo in photos])
    )))) == 3
    page = client.get(path, headers=owner, params={"limit": 1, "offset": 1}).raise_for_status().json()
    assert page == {"items": [photos[1]], "total": 3, "limit": 1, "offset": 1}
    assert client.get(path, headers=owner, params={"limit": 101}).status_code == 422
    single = photos[0]
    key = conn.scalar(select(TripPhoto.storage_key).where(TripPhoto.id == int(single["id"])))
    deleted = client.delete(f"{path}/{single['id']}", headers=owner)
    assert deleted.status_code == 204 and deleted.content == b""
    assert client.get(single["content_url"], headers=owner).status_code == 404
    assert not photo_storage.object_path(key).exists()
    assert list(photo_storage.pending()) == []


def test_rejects_wrong_format_size_and_invalid_fields(sql_client, geography, sign_in, photo_storage):
    client, _ = sql_client
    owner = sign_in()
    path = f"{create_trip(client, owner, geography)}/photos"
    assert client.post(path, headers=owner, json={}).status_code == 422
    for data in (b"<svg>fake</svg>", image_bytes("GIF"), image_bytes("JPEG")[:-20], b""):
        response = client.post(path, headers=owner, files={"file": ("photo.jpg", data, "image/jpeg")})
        assert response.status_code == 415
    for size in (MAX_PHOTO_BYTES + 1, MAX_PHOTO_BYTES + 128 * 1024):
        response = client.post(path, headers=owner, files={
            "file": ("photo.jpg", b"x" * size, "image/jpeg"),
        })
        assert response.status_code == 413
    response = client.post(path, headers=owner, data={"caption": "a" * 241}, files={
        "file": ("photo.png", image_bytes("PNG"), "image/png"),
    })
    assert response.status_code == 422
    assert client.get(path, headers=owner).json()["items"] == []
    assert not photo_storage.root.exists()


def test_photo_access_is_bound_to_owner_and_trip(sql_client, geography, sign_in, photo_storage):
    client, _ = sql_client
    owner = sign_in()
    other = sign_in(admin=True)
    path = f"{create_trip(client, owner, geography)}/photos"
    different_trip = f"{create_trip(client, owner, geography)}/photos"
    upload = {"file": ("photo.png", image_bytes("PNG"), "image/png")}
    assert client.post(path, files=upload).status_code == 401
    assert client.post(path, headers=other, files=upload).status_code == 404
    photo = client.post(path, headers=owner, files=upload).raise_for_status().json()
    assert client.get(path, headers=other).status_code == 404
    assert client.get(photo["content_url"], headers=other).status_code == 404
    assert client.delete(f"{path}/{photo['id']}", headers=other).status_code == 404
    assert client.get(f"{different_trip}/{photo['id']}/content", headers=owner).status_code == 404
    assert client.delete(f"{different_trip}/{photo['id']}", headers=owner).status_code == 404


def test_trip_delete_and_delayed_file_cleanup(sql_client, geography, sign_in, photo_storage, monkeypatch):
    client, conn = sql_client
    owner = sign_in()
    trip = create_trip(client, owner, geography)
    uploaded_ids = [
        int(client.post(f"{trip}/photos", headers=owner, files={
            "file": ("photo.png", image_bytes("PNG"), "image/png"),
        }).raise_for_status().json()["id"])
        for _ in range(2)
    ]
    keys = list(conn.scalars(select(TripPhoto.storage_key).where(TripPhoto.id.in_(uploaded_ids))))
    assert len(keys) == 2
    original_delete = photo_storage.delete

    def unavailable(key):
        raise PermissionError("test storage outage")

    monkeypatch.setattr(photo_storage, "delete", unavailable)
    assert client.delete(trip, headers=owner).status_code == 204
    assert not conn.scalars(select(TripPhoto.id).where(TripPhoto.id.in_(uploaded_ids))).all()
    assert set(photo_storage.pending()) == {(key, "delete") for key in keys}
    assert all(photo_storage.object_path(key).is_file() for key in keys)

    monkeypatch.setattr(photo_storage, "delete", original_delete)
    with Session(bind=conn, join_transaction_mode="rollback_only") as db:
        sweep_pending(db, photo_storage)
    assert list(photo_storage.pending()) == []
    assert not any(photo_storage.object_path(key).exists() for key in keys)


def test_cleanup_preserves_referenced_files_and_removes_abandoned_uploads(
    sql_client, geography, sign_in, photo_storage
):
    client, conn = sql_client
    owner = sign_in()
    trip = create_trip(client, owner, geography)
    data = image_bytes("PNG")
    response = client.post(f"{trip}/photos", headers=owner, files={"file": ("keep.png", data, "image/png")})
    photo_id = int(response.raise_for_status().json()["id"])
    live_key = conn.scalar(select(TripPhoto.storage_key).where(TripPhoto.id == photo_id))
    abandoned_key = f"{uuid4().hex}.png"
    photo_storage.save(abandoned_key, data)
    photo_storage.mark_pending(abandoned_key, "upload")
    photo_storage.mark_pending(live_key, "upload")
    photo_storage.mark_pending(live_key, "delete")

    with Session(bind=conn, join_transaction_mode="rollback_only") as db:
        sweep_pending(db, photo_storage)
    assert set(photo_storage.pending()) == {(live_key, "delete")}
    assert photo_storage.read(live_key) == data
    assert not photo_storage.object_path(abandoned_key).exists()
