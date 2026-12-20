"""Import the reviewed catalog snapshot into TravelBook without replacing existing IDs."""

import argparse
import json
from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.db import acquire_schema_lock, get_engine
from app.models import Attraction, CatalogPhoto, City, Country
from app.schemas.catalog import AssetInfo, CatalogSnapshot, SourceEntity
from catalog_assets import ASSET_INDEX, CATALOG, all_photos, load_assets, prepare_index


LEGACY_ATTRACTIONS = {"Q133274": "Московский Кремль", "Q243": "Эйфелева башня"}


@dataclass
class ImportReport:
    counts: dict[str, Counter] = field(default_factory=lambda: {
        kind: Counter() for kind in ("countries", "cities", "attractions", "photos")
    })
    conflicts: list[str] = field(default_factory=list)

    def as_dict(self):
        return {**self.counts, "conflicts": self.conflicts}


class CatalogImporter:
    def __init__(
        self, session: Session, index: dict[str, AssetInfo], assets: dict[str, bytes] | None = None
    ) -> None:
        self.session = session
        self.index = index
        self.assets = assets
        self.report = ImportReport()
        self.photos = {
            (kind, identifier): photo
            for photo in session.scalars(select(CatalogPhoto))
            for kind, identifier in (("country", photo.country_id), ("city", photo.city_id),
                                     ("attraction", photo.attraction_id))
            if identifier is not None
        }

    @property
    def apply(self) -> bool:
        return self.assets is not None

    def sync_row(self, kind, model, current, source: SourceEntity, **identifiers):
        fields = {"description": source.description, **identifiers}
        if source.coordinates is not None and (current is None or current.latitude is None):
            fields["latitude"], fields["longitude"] = (Decimal(str(value)) for value in source.coordinates)
        if current is None:
            row = model(name=source.name, **fields)
            self.report.counts[kind]["created"] += 1
            if self.apply:
                self.session.add(row)
            return row
        updates = {name: value for name, value in fields.items()
                   if value is not None and getattr(current, name) is None}
        self.report.counts[kind]["enriched" if updates else "unchanged"] += 1
        if self.apply:
            for name, value in updates.items():
                setattr(current, name, value)
        return current

    def sync_photo(self, kind, subject, photo):
        if kind == "attraction" and subject.catalog_photo_override:
            self.report.counts["photos"]["preserved_manual"] += 1
            return
        if photo is None or photo.asset_key not in self.index:
            self.report.counts["photos"]["unavailable"] += 1
            return
        asset = self.index[photo.asset_key]
        current = self.photos.get((kind, subject.id))
        metadata = photo.model_dump(exclude={
            "image_url", "depicts_capital", "depicts_city_attraction", "depicts_country_place",
        })
        metadata["depiction"] = next((name for name, present in (
            ("capital", photo.depicts_capital), ("city_attraction", photo.depicts_city_attraction),
            ("country_place", photo.depicts_country_place),
        ) if present), None)
        metadata.update(media_type=asset.media_type, image_sha256=asset.sha256)
        if current is not None and all(getattr(current, key) == value for key, value in metadata.items()):
            self.report.counts["photos"]["unchanged"] += 1
            return
        self.report.counts["photos"]["created" if current is None else "updated"] += 1
        if self.apply:
            metadata["image"] = self.assets[photo.asset_key]
            if current is None:
                self.session.add(CatalogPhoto(**{f"{kind}_id": subject.id}, **metadata))
            else:
                for key, value in metadata.items():
                    setattr(current, key, value)

    def run(self, snapshot: CatalogSnapshot) -> ImportReport:
        countries = {country.code: country for country in self.session.scalars(select(Country))}
        country_photos = []
        for source in snapshot.countries:
            country = self.sync_row("countries", Country, countries.get(source.code), source, code=source.code)
            countries[source.code] = country
            country_photos.append((country, source.photo))
        if self.apply:
            self.session.flush()
        for country, photo in country_photos:
            self.sync_photo("country", country, photo)

        existing_cities = self.session.scalars(select(City)).all()
        cities = {city.geoname_id: city for city in existing_cities if city.geoname_id is not None}
        city_names = {
            (city.country_id, city.region.strip().casefold(), city.name.strip().casefold()): city
            for city in existing_cities
        }
        city_photos = []
        for source in snapshot.cities:
            country = countries[source.country_code]
            name_key = (country.id, source.region.strip().casefold(), source.name.strip().casefold())
            current = cities.get(source.geoname_id) or city_names.get(name_key)
            if current is not None and (
                current.country_id != country.id or current.geoname_id not in {None, source.geoname_id}
            ):
                self.report.conflicts.append(f"GeoNames {source.geoname_id}: city identity conflict")
                continue
            city = self.sync_row(
                "cities", City, current, source,
                country_id=country.id, region=source.region, geoname_id=source.geoname_id,
            )
            cities[source.geoname_id] = city
            if country.id is not None:
                city_names[name_key] = city
            city_photos.append((city, source.photo))
        if self.apply:
            self.session.flush()
        for city, photo in city_photos:
            self.sync_photo("city", city, photo)

        existing_attractions = self.session.scalars(select(Attraction)).all()
        attractions = {row.wikidata_qid: row for row in existing_attractions if row.wikidata_qid is not None}
        attraction_names = {}
        for row in existing_attractions:
            key = (row.city_id, row.name.strip().casefold())
            attraction_names.setdefault(key, []).append(row)
        attraction_photos = []
        for source in snapshot.attractions:
            city = cities.get(source.geoname_id)
            if city is None:
                self.report.conflicts.append(f"Wikidata {source.qid}: the city could not be matched")
                continue
            current = attractions.get(source.qid)
            matches = attraction_names.get((city.id, source.name.strip().casefold()), [])
            unmanaged = [row for row in matches if row.wikidata_qid is None]
            if current is None and unmanaged:
                if len(unmanaged) == 1 and LEGACY_ATTRACTIONS.get(source.qid) == unmanaged[0].name:
                    current = unmanaged[0]
                else:
                    self.report.conflicts.append(f"Wikidata {source.qid}: existing name needs manual reconciliation")
                    continue
            if current is not None and current.city_id != city.id:
                self.report.conflicts.append(f"Wikidata {source.qid}: existing attraction belongs to another city")
                continue
            attraction = self.sync_row(
                "attractions", Attraction, current, source, city_id=city.id, wikidata_qid=source.qid,
            )
            attraction_photos.append((attraction, source.photo))
        if self.apply:
            self.session.flush()
        for attraction, photo in attraction_photos:
            self.sync_photo("attraction", attraction, photo)
        return self.report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Preview the import without writes or downloads (default)")
    mode.add_argument("--prepare-images", action="store_true", help="Download and verify the snapshot thumbnails")
    mode.add_argument("--apply", action="store_true", help="Apply the snapshot to the local TravelBook database")
    parser.add_argument("--snapshot", type=Path, default=CATALOG / "catalog.json")
    parser.add_argument("--assets", type=Path, default=CATALOG / "catalog_assets.json")
    args = parser.parse_args()
    snapshot = CatalogSnapshot.model_validate_json(args.snapshot.read_bytes())
    if args.prepare_images:
        prepare_index(snapshot, args.assets)
        return
    index = ASSET_INDEX.validate_json(args.assets.read_bytes())
    if index.keys() != all_photos(snapshot).keys():
        parser.error("The image index must match all photo assets declared by the snapshot.")
    assets = load_assets(snapshot, index) if args.apply else None
    with get_engine().begin() as connection:
        if connection.scalar(text("SELECT DB_NAME()")) != "TravelBook":
            raise RuntimeError("The catalog importer may only target TravelBook")
        if connection.scalar(text("SELECT version_num FROM dbo.alembic_version")) != "0005":
            raise RuntimeError("Apply the catalog Alembic migration first")
        if args.apply:
            acquire_schema_lock(connection)
        with Session(bind=connection) as session:
            report = CatalogImporter(session, index, assets).run(snapshot)
            if args.apply:
                if report.conflicts:
                    raise RuntimeError(json.dumps(report.as_dict(), ensure_ascii=True))
                session.flush()
    print(json.dumps(report.as_dict(), indent=2))


if __name__ == "__main__":
    main()
