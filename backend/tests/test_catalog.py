from datetime import date
from io import BytesIO

import pytest
from PIL import Image
from pydantic import ValidationError
from sqlalchemy import insert, select, update
from sqlalchemy.orm import Session

import catalog_assets
from app.models import Attraction, CatalogPhoto, City, Country
from app.schemas.catalog import CatalogSnapshot, PhotoSource
from catalog_assets import ASSET_INDEX, CATALOG, all_photos, identify
from import_catalog import CatalogImporter
from upgrade_catalog_images import derivative


def test_snapshot_is_complete_and_assets_are_pinned():
    snapshot = CatalogSnapshot.model_validate_json((CATALOG / "catalog.json").read_bytes())
    assets = ASSET_INDEX.validate_json((CATALOG / "catalog_assets.json").read_bytes())
    assert (len(snapshot.countries), len(snapshot.cities), len(snapshot.attractions)) == (249, 50, 200)
    assert "XK" not in {country.code for country in snapshot.countries}
    for collection in (snapshot.countries, snapshot.cities, snapshot.attractions):
        assert all(row.coordinates and row.description and row.photo for row in collection)
    assert set(assets) == set(all_photos(snapshot))


def test_photo_source_rejects_unlicensed_and_untrusted_assets():
    data = photo_source().model_dump()
    for changes in (
        {"license_code": "CC BY-NC 4.0"},
        {"license_url": "https://creativecommons.org/licenses/by-sa/4.0/"},
        {"image_url": "https://external.example.com/private.png"},
        {"source_url": "https://example.com/wiki/File:Photo.png"},
        {"author": ""},
    ):
        with pytest.raises(ValidationError):
            PhotoSource.model_validate({**data, **changes})


def photo_source():
    return PhotoSource(
        commons_page_id=1_000_000_000, title="File:Integration fixture.png", author="Test photographer",
        credit="Test credit", license_code="CC BY 4.0", license_url="https://creativecommons.org/licenses/by/4.0/",
        source_url="https://commons.wikimedia.org/wiki/File:Integration_fixture.png",
        image_url="https://upload.wikimedia.org/wikipedia/commons/1/11/fixture.png",
        original_sha1="0" * 40, file_timestamp="2026-01-01T00:00:00Z", verified_at=date(2026, 12, 2),
    )


def fixture_snapshot(code, name):
    photo = photo_source().model_dump()
    details = {
        "description": "Импортированное описание", "description_language": "ru",
        "qid": "Q999999001", "wikidata_revision": 1, "coordinates": [20.1, 21.2], "photo": photo,
    }
    return CatalogSnapshot.model_validate({
        "version": 1, "generated_at": date(2026, 12, 2), "geonames_sha256": {},
        "countries": [{**details, "code": code, "name": name}],
        "cities": [{**details, "country_code": code, "geoname_id": 9_999_990_001, "name": "Москва", "region": ""}],
        "attractions": [{**details, "geoname_id": 9_999_990_001, "name": "Imported landmark"}],
    })


def fixture_image():
    file = BytesIO()
    with Image.new("RGB", (4, 3), "orange") as image:
        image.save(file, format="PNG")
    return file.getvalue()


def test_commons_derivative_preserves_attribution_and_has_its_own_cache(tmp_path, monkeypatch):
    source = photo_source()
    large = source.image_url.replace("/1/11/", "/thumb/1/11/") + "/1280px-fixture.png"
    candidate = derivative(source, [{"sha1": source.original_sha1, "thumburl": large}])
    assert candidate.model_dump(exclude={"image_url"}) == source.model_dump(exclude={"image_url"})
    with pytest.raises(ValueError, match="Original revision changed"):
        derivative(source, [{"sha1": "1" * 40, "thumburl": large}])

    def download(photo):
        output = BytesIO()
        width = 1280 if photo.image_url == large else 330
        with Image.new("RGB", (width, 73)) as image:
            image.save(output, format="PNG")
        return output.getvalue()

    monkeypatch.setattr(catalog_assets, "CACHE", tmp_path)
    monkeypatch.setattr(catalog_assets, "download_photo", download)
    old, _ = catalog_assets.cached_photo(source)
    new, data = catalog_assets.cached_photo(candidate)
    assert old != new
    with Image.open(BytesIO(data)) as decoded:
        assert decoded.width == 1280


def test_idempotent_catalog_import_preserves_manual_fields_and_exposes_images(sql_client, geography):
    client, conn = sql_client
    country = conn.execute(select(Country.code, Country.name).where(
        Country.id == int(geography["north"]),
    )).one()
    city_id = int(geography["moscow"])
    snapshot = fixture_snapshot(country.code, country.name)
    data = fixture_image()
    asset_key = photo_source().asset_key
    assets, index = {asset_key: data}, {asset_key: identify(data)}
    conn.execute(update(City).where(City.id == city_id).values(
        description="Редакторский текст", latitude=20, longitude=30,
    ))

    with Session(bind=conn, join_transaction_mode="rollback_only") as session:
        preview = CatalogImporter(session, index).run(snapshot)
        assert preview.counts["attractions"]["created"] == 1
        assert not preview.conflicts
        assert session.scalar(select(City.geoname_id).where(City.id == city_id)) is None
        first = CatalogImporter(session, index, assets).run(snapshot)
        session.flush()
        second = CatalogImporter(session, index, assets).run(snapshot)
        assert not first.conflicts and not second.conflicts
        assert first.counts["cities"] == {"enriched": 1}
        assert first.counts["attractions"] == {"created": 1}
        assert first.counts["photos"] == {"created": 3}
        assert all(set(counter) == {"unchanged"} for counter in second.counts.values())

    city_page = client.get("/api/v1/cities", params={"country_id": geography["north"]}).raise_for_status().json()
    saved = next(item for item in city_page["items"] if item["id"] == geography["moscow"])
    assert saved["description"] == "Редакторский текст"
    assert saved["coordinates"] == {"latitude": 20.0, "longitude": 30.0}
    assert saved["photo"]["author"] == "Test photographer"
    assert saved["photo"]["license_url"] == "https://creativecommons.org/licenses/by/4.0/"
    assert saved["photo"]["credit"] == "Test credit"
    assert saved["photo"]["content_url"].endswith(f"?v={index[asset_key].sha256[:16]}")
    image = client.get(saved["photo"]["content_url"])
    assert image.status_code == 200 and image.content == data
    assert image.headers["content-type"] == "image/png"
    assert image.headers["x-content-type-options"] == "nosniff"
    assert client.get(f"/api/v1/catalog/photos/{2**63 - 1}/content").status_code == 404

    attraction = client.get("/api/v1/attractions", params={"city_id": str(city_id)}).raise_for_status().json()["items"][0]
    assert attraction["photo"]["author"] == "Test photographer"
    assert attraction["coordinates"] == {"latitude": 20.1, "longitude": 21.2}
    countries = client.get("/api/v1/countries", params={"limit": 1}).raise_for_status().json()
    assert countries["limit"] == 1 and len(countries["items"]) == 1 and countries["total"] >= 2
    assert len(conn.scalars(select(CatalogPhoto.id).where(CatalogPhoto.city_id == city_id)).all()) == 1


def test_import_reports_unmanaged_attraction_name_conflicts(sql_client, geography):
    _, conn = sql_client
    country = conn.execute(select(Country.code, Country.name).where(
        Country.id == int(geography["north"]),
    )).one()
    attraction_id = conn.scalar(insert(Attraction).values(
        city_id=int(geography["moscow"]), name="Imported landmark",
    ).returning(Attraction.id))
    with Session(bind=conn, join_transaction_mode="rollback_only") as session:
        report = CatalogImporter(session, {}).run(fixture_snapshot(country.code, country.name))
        assert report.conflicts == ["Wikidata Q999999001: existing name needs manual reconciliation"]
        assert session.scalar(select(Attraction.wikidata_qid).where(Attraction.id == attraction_id)) is None
