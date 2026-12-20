"""Prepare an offline TravelBook catalog snapshot from public data sources."""

import argparse
import csv
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from hashlib import sha256
from html.parser import HTMLParser
from io import BytesIO
from itertools import batched
from math import cos, radians
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen
from zipfile import ZipFile

from iso3166 import countries_by_alpha2

from catalog_assets import CATALOG_IMAGE_WIDTH


ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "database" / "catalog"
GEONAMES = "https://download.geonames.org/export/dump/"
WIKIPEDIA = "https://en.wikipedia.org/w/api.php"
WIKIDATA = "https://www.wikidata.org/w/api.php"
COMMONS = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "TravelBook/0.1 (catalog import, https://github.com/lizabet07/TravelBook)"
IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
LICENSE_PATTERN = re.compile(r"https?://creativecommons\.org/licenses/(by(?:-sa)?)/([0-9.]+)/(?:[a-z-]+/)?")
VERSIONS = {"1.0", "2.0", "2.5", "3.0", "4.0"}
# XK is a user-assigned extension in the library, outside ISO 3166-1.
ISO_COUNTRIES = {code: country for code, country in countries_by_alpha2.items() if code != "XK"}
EXTRA_PHOTO_CANDIDATES = {"Q243": ["La Tour Eiffel vue de la Tour Saint-Jacques, Paris août 2014 (2).jpg"]}
COUNTRY_PHOTO_OVERRIDES = {
    "BV": "Bouvet Island west coast.jpg",
    "HM": "Heard Island - HIMI World Heritage area.jpg",
    "IO": "Aircraft Parking Area, Diego Garcia.jpg",
    "SC": "Anse Source d'Argent 2-La Digue.jpg",
    "UM": "Surroundings of Hydroacoustic Station HA11 Wake Island, USA (13288405615).jpg",
}


def fetch(url, params=None):
    if params:
        url += "?" + urlencode(params)
    for attempt in range(4):
        try:
            with urlopen(Request(url, headers={"User-Agent": USER_AGENT}), timeout=45) as response:
                return response.read()
        except HTTPError as error:
            if error.code not in {429, 500, 502, 503, 504} or attempt == 3:
                raise
            delay = error.headers.get("Retry-After", "")
            time.sleep(int(delay) if delay.isdigit() else 2**attempt)
        except (URLError, TimeoutError, ConnectionError):
            if attempt == 3:
                raise
            time.sleep(2**attempt)


def api(url, **params):
    result = json.loads(fetch(url, {"format": "json", **params}))
    if "error" in result:
        raise RuntimeError(f"Upstream API error: {result['error']['code']}")
    return result


def parallel(function, iterable, workers=4):
    with ThreadPoolExecutor(max_workers=workers) as executor:
        return list(executor.map(function, iterable))


def wikipedia_items(titles):
    def batch_items(batch):
        result = api(WIKIPEDIA, action="query", prop="pageprops", ppprop="wikibase_item",
                     redirects=1, formatversion=2, titles="|".join(batch))["query"]
        replacements = {item["from"]: item["to"] for prop in ("normalized", "redirects")
                        for item in result.get(prop, [])}
        ids = {page["title"]: page.get("pageprops", {}).get("wikibase_item") for page in result["pages"]}
        found = {}
        for title in batch:
            current = title
            seen = set()
            while current in replacements and current not in seen:
                seen.add(current)
                current = replacements[current]
            if qid := ids.get(current):
                found[title] = qid
        return found

    return {title: qid for batch in parallel(batch_items, batched(dict.fromkeys(titles), 40))
            for title, qid in batch.items()}


def get_entities(qids):
    def batch_entities(batch):
        return api(WIKIDATA, action="wbgetentities", ids="|".join(batch),
                   props="labels|descriptions|claims|info", languages="ru|en")["entities"]

    return {key: value for batch in parallel(batch_entities, batched(sorted(set(qids)), 24))
            for key, value in batch.items()}


def claims(entity, prop):
    statements = sorted(entity.get("claims", {}).get(prop, []),
                        key=lambda item: item["rank"] != "preferred")
    return [statement["mainsnak"]["datavalue"]["value"] for statement in statements
            if statement["rank"] != "deprecated" and "datavalue" in statement["mainsnak"]]


def localized(entity, prop, fallback=None):
    values = entity.get(prop, {})
    for lang in ("ru", "en"):
        if lang in values:
            return values[lang]["value"]
    return fallback


def coordinates(entity):
    for point in claims(entity, "P625"):
        if point["globe"].endswith("/Q2") and -90 <= point["latitude"] <= 90 and -180 <= point["longitude"] <= 180:
            return [round(point["latitude"], 6), round(point["longitude"], 6)]
    return None


def description(entity):
    for lang in ("ru", "en"):
        if lang in entity.get("descriptions", {}):
            return entity["descriptions"][lang]["value"], lang
    return None, None


def describe(entity, fallback):
    text, lang = description(entity)
    return {
        "name": localized(entity, "labels", fallback),
        "description": text,
        "description_language": lang,
        "qid": entity["id"],
        "wikidata_revision": entity.get("lastrevid"),
        "coordinates": coordinates(entity),
    }


def get_country_entities():
    query = "SELECT ?item ?code WHERE { ?item wdt:P297 ?code . }"
    payload = api("https://query.wikidata.org/sparql", query=query)["results"]["bindings"]
    return [(row["code"]["value"], row["item"]["value"].rsplit("/", 1)[-1]) for row in payload
            if row["code"]["value"] in ISO_COUNTRIES]


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def plain_text(html):
    parser = PlainText()
    parser.feed(html)
    return " ".join(" ".join(parser.parts).split())


def canonical_url(url):
    parsed = urlsplit(url)
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "", ""))


def license_identity(short_name, url):
    normalized = url.rstrip("/") + "/"
    match = LICENSE_PATTERN.fullmatch(normalized)
    if match and match[2] in VERSIONS:
        expected = f"CC {match[1].upper()} {match[2]}"
        if short_name.upper().startswith(expected):
            return expected, normalized.replace("http://", "https://", 1)
    if short_name.upper() == "CC0" and canonical_url(normalized).removeprefix("http://").removeprefix("https://") == "creativecommons.org/publicdomain/zero/1.0/":
        return "CC0 1.0", "https://creativecommons.org/publicdomain/zero/1.0/"
    # Public domain metadata can describe different jurisdictions; leave it for manual review.
    return None


def checked_photo(page):
    if page.get("imagerepository") != "local" or not page.get("imageinfo"):
        return None
    image = page["imageinfo"][0]
    ext = image.get("extmetadata", {})

    def field(name):
        return plain_text(ext.get(name, {}).get("value", ""))

    license = license_identity(field("LicenseShortName"), field("LicenseUrl"))
    author = field("Artist")
    credit = field("Attribution")
    if not license or not author or len(author) > 1024 or len(credit) > 2048 or field("Restrictions"):
        return None
    url = canonical_url(image.get("thumburl") or image.get("url", ""))
    if image.get("mime") not in IMAGE_TYPES or urlsplit(url).hostname not in {"thumb.wikimedia.org", "upload.wikimedia.org"}:
        return None
    return {
        "commons_page_id": page["pageid"],
        "title": page["title"],
        "author": author,
        "credit": credit or None,
        "license_code": license[0],
        "license_url": license[1],
        "source_url": image["descriptionurl"],
        "image_url": url,
        "original_sha1": image["sha1"],
        "file_timestamp": image["timestamp"],
        "verified_at": datetime.now(UTC).date().isoformat(),
    }


def commons_photos(filenames):
    def photo_batch(names):
        response = api(
            COMMONS, action="query", titles="|".join("File:" + name for name in names),
            redirects=1, prop="imageinfo", iiprop="url|mime|extmetadata|sha1|timestamp",
            iilimit=1, iiurlwidth=CATALOG_IMAGE_WIDTH, formatversion=2,
            iiextmetadatafilter="Artist|Attribution|LicenseShortName|LicenseUrl|UsageTerms|Restrictions|Copyrighted",
        )["query"]
        replacements = {item["from"]: item["to"] for prop in ("normalized", "redirects")
                        for item in response.get(prop, [])}
        photos = {page["title"]: checked_photo(page) for page in response["pages"]}
        found = {}
        for name in names:
            title = "File:" + name
            seen = set()
            while title in replacements and title not in seen:
                seen.add(title)
                title = replacements[title]
            if photo := photos.get(title):
                found[name] = photo
        return found

    return {name: photo for batch in parallel(photo_batch, batched(sorted(set(filenames)), 12), workers=3)
            for name, photo in batch.items()}


def geonames_data():
    country_bytes, city_bytes, region_bytes = parallel(fetch, (
        GEONAMES + "countryInfo.txt", GEONAMES + "cities15000.zip", GEONAMES + "admin1CodesASCII.txt",
    ))
    countries = {row[0]: row[4] for row in csv.reader(country_bytes.decode("utf-8").splitlines(), delimiter="\t")
                 if row and row[0] in ISO_COUNTRIES}
    regions = {row[0]: row[1] for row in csv.reader(region_bytes.decode("utf-8").splitlines(), delimiter="\t")}
    with ZipFile(BytesIO(city_bytes)) as archive:
        cities = {row[0]: row for row in csv.reader(archive.read("cities15000.txt").decode("utf-8").splitlines(),
                                                   delimiter="\t")}
    hashes = {name: sha256(value).hexdigest() for name, value in
              zip(("countryInfo.txt", "cities15000.zip", "admin1CodesASCII.txt"), (country_bytes, city_bytes, region_bytes))}
    return countries, cities, regions, hashes


def distance_squared(first, second):
    return (first[0] - second[0])**2 + ((first[1] - second[1]) * cos(radians(first[0])))**2


def match_city(geo, country, entity, title):
    for gid in claims(entity, "P1566"):
        if gid in geo and geo[gid][8] == country:
            return geo[gid]
    point = coordinates(entity)
    if point is None:
        raise RuntimeError(f"No GeoNames ID or coordinate match for {title}")
    nearby = [
        row for row in geo.values()
        if row[8] == country and distance_squared(point, (float(row[4]), float(row[5]))) < .16
        and title.casefold() in {row[1].casefold(), row[2].casefold(), *(name.casefold() for name in row[3].split(","))}
    ]
    if not nearby:
        raise RuntimeError(f"No GeoNames match for {title}")
    return min(nearby, key=lambda row: distance_squared(point, (float(row[4]), float(row[5]))))


def first_photo(entity, photos, *, country=False):
    names = claims(entity, "P18") + EXTRA_PHOTO_CANDIDATES.get(entity.get("id"), [])
    for name in names:
        if country and re.search(r"\b(map|flag|locator|emblem|coat of arms)\b", name, re.I):
            continue
        if name in photos:
            return photos[name]
    return None


def build():
    selection = [line.split("|") for line in (CATALOG / "selection.txt").read_text(encoding="utf-8").splitlines()
                 if line and not line.startswith("#")]
    names = [name for row in selection for name in row[1:]]
    ids, country_items, geo = parallel(lambda operation: operation(), (
        lambda: wikipedia_items(names), get_country_entities, geonames_data,
    ), workers=3)
    country_names, geo_cities, regions, hashes = geo
    print(f"Resolved {len(ids)}/{len(names)} article titles and {len(country_items)} country candidates", flush=True)
    entities = get_entities([*ids.values(), *(qid for _, qid in country_items)])
    country_entities = {}
    for code, qid in sorted(country_items):
        entity = entities[qid]
        if "missing" not in entity and not claims(entity, "P576"):
            country_entities.setdefault(code, entity)
    capital_ids = {item["id"] for country in country_entities.values() for item in claims(country, "P36")}
    entities.update(get_entities(capital_ids - entities.keys()))
    photo_entities = [*entities.values()]
    filenames = [photo for entity in photo_entities for photo in claims(entity, "P18")[:4]]
    filenames.extend(photo for group in EXTRA_PHOTO_CANDIDATES.values() for photo in group)
    print(f"Checking licenses for {len(set(filenames))} Commons candidates", flush=True)
    photos = commons_photos(filenames)
    print(f"Accepted {len(photos)} Commons files with license metadata", flush=True)

    countries = []
    for code, iso in sorted(ISO_COUNTRIES.items()):
        entity = country_entities.get(code)
        row = describe(entity, country_names.get(code, iso.name)) if entity else {
            "name": country_names.get(code, iso.name), "qid": None, "wikidata_revision": None,
            "description": None, "description_language": None, "coordinates": None,
        }
        photo = first_photo(entity, photos, country=True) if entity else None
        if photo is None and entity:
            photo = next((found for capital in claims(entity, "P36")
                          if (found := first_photo(entities.get(capital["id"], {}), photos))), None)
            if photo:
                photo = {**photo, "depicts_capital": True}
        countries.append({**row, "code": code, "photo": photo})

    cities, chosen, reserves = [], [], []
    used_qids = set()
    for code, title, *attraction_titles in selection:
        entity = entities[ids[title]]
        city = describe(entity, title)
        geo_row = match_city(geo_cities, code, entity, title)
        city["coordinates"] = [round(float(geo_row[4]), 6), round(float(geo_row[5]), 6)]
        city["geoname_id"] = int(geo_row[0])
        city["country_code"] = code
        city["region"] = regions.get(f"{code}.{geo_row[10]}", "")
        if title == "Moscow":
            city.update(name="Москва", region="")
        elif title == "Paris":
            city.update(name="Париж", region="Иль-де-Франс")
        city["photo"] = first_photo(entity, photos)
        candidates = []
        for name in attraction_titles:
            qid = ids.get(name)
            if qid is None or qid in used_qids:
                continue
            attraction = describe(entities[qid], name)
            photo = first_photo(entities[qid], photos)
            point = attraction["coordinates"]
            if not (photo and point and attraction["description"] and distance_squared(city["coordinates"], point) < .36):
                continue
            if qid == "Q133274":
                attraction["name"] = "Московский Кремль"
            if qid == "Q243":
                attraction["name"] = "Эйфелева башня"
            used_qids.add(qid)
            candidates.append({**attraction, "geoname_id": city["geoname_id"], "photo": photo})
        if city["photo"] is None and candidates:
            city["photo"] = {**candidates[0]["photo"], "depicts_city_attraction": True}
        cities.append(city)
        chosen.extend(candidates[:4])
        reserves.extend(candidates[4:])
        print(f"{title}: {len(candidates)} eligible attractions; city photo={bool(city['photo'])}", flush=True)
    attractions = (chosen + reserves)[:200]
    return {
        "version": 1,
        "generated_at": datetime.now(UTC).date().isoformat(),
        "geonames_sha256": hashes,
        "countries": countries,
        "cities": cities,
        "attractions": attractions,
    }


def enrich_country_photos(snapshot):
    missing = {row["code"]: row for row in snapshot["countries"] if row["photo"] is None}
    selections = {}
    for line in (CATALOG / "country_photo_places.txt").read_text(encoding="utf-8").splitlines():
        code, *names = line.split("|")
        if code in missing:
            selections[code] = names
    ids = wikipedia_items(name for names in selections.values() for name in names)
    entities = get_entities(ids.values())
    files = [name for entity in entities.values() for name in claims(entity, "P18")[:8]]
    files.extend(filename for code, filename in COUNTRY_PHOTO_OVERRIDES.items() if code in missing)
    photos = commons_photos(files)
    for code, names in selections.items():
        for name in names:
            photo = first_photo(entities.get(ids.get(name), {}), photos, country=True)
            if photo:
                missing[code]["photo"] = {**photo, "depicts_country_place": True}
                print(f"{code}: verified image of a place in the country", flush=True)
                break
    for code, filename in COUNTRY_PHOTO_OVERRIDES.items():
        if code in missing and missing[code]["photo"] is None and (photo := photos.get(filename)):
            missing[code]["photo"] = {**photo, "depicts_country_place": True}
            print(f"{code}: verified reviewed Commons file", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=CATALOG / "catalog.json")
    parser.add_argument("--country-photos-only", action="store_true")
    args = parser.parse_args()
    snapshot = json.loads(args.output.read_text(encoding="utf-8")) if args.country_photos_only else build()
    enrich_country_photos(snapshot)
    args.output.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for kind in ("countries", "cities", "attractions"):
        rows = snapshot[kind]
        print(f"{kind}: {len(rows)}; licensed photos: {sum(row['photo'] is not None for row in rows)}")


if __name__ == "__main__":
    main()
