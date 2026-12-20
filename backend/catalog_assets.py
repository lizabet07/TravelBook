"""Verify and cache Commons thumbnails used by the catalog importer."""

import json
import time
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from pydantic import TypeAdapter

from app.photo_storage import MEDIA_TYPES
from app.schemas.catalog import AssetInfo, CatalogSnapshot, MAX_THUMBNAIL_BYTES, PhotoSource, trusted_thumbnail
from app.services.photos import image_extension


ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "database" / "catalog"
CACHE = ROOT / ".travelbook-catalog-cache"
USER_AGENT = "TravelBook/0.1 (catalog import, https://github.com/lizabet07/TravelBook)"
CATALOG_IMAGE_WIDTH = 1280
ASSET_INDEX = TypeAdapter(dict[str, AssetInfo])


class WikimediaRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, trusted_thumbnail(newurl))


class ThumbnailTooLarge(ValueError):
    pass


def all_photos(snapshot: CatalogSnapshot) -> dict[str, PhotoSource]:
    return {
        row.photo.asset_key: row.photo
        for rows in (snapshot.countries, snapshot.cities, snapshot.attractions)
        for row in rows
        if row.photo is not None
    }


def identify(data: bytes) -> AssetInfo:
    if len(data) > MAX_THUMBNAIL_BYTES:
        raise ThumbnailTooLarge("Thumbnail exceeds the catalog size limit")
    if not data:
        raise ValueError("Thumbnail is empty")
    return AssetInfo(sha256=sha256(data).hexdigest(), media_type=MEDIA_TYPES[image_extension(data)])


def download_photo(source: PhotoSource) -> bytes:
    opener = build_opener(WikimediaRedirects())
    request = Request(source.image_url, headers={"User-Agent": USER_AGENT})
    for attempt in range(3):
        try:
            with opener.open(request, timeout=30) as response:
                return response.read(MAX_THUMBNAIL_BYTES + 1)
        except HTTPError as error:
            if error.code not in {429, 500, 502, 503, 504} or attempt == 2:
                raise
            delay = error.headers.get("Retry-After", "")
            time.sleep(int(delay) if delay.isdigit() else 2**attempt)
        except (URLError, TimeoutError, ConnectionError):
            if attempt == 2:
                raise
            time.sleep(2**attempt)
    raise RuntimeError("Thumbnail download failed")


def cached_photo(source: PhotoSource, expected: AssetInfo | None = None) -> tuple[AssetInfo, bytes]:
    CACHE.mkdir(parents=True, exist_ok=True)
    variant = sha256(source.image_url.encode()).hexdigest()[:16]
    path = CACHE / f"{source.asset_key}-{variant}.bin"
    if path.is_file():
        with path.open("rb") as file:
            data = file.read(MAX_THUMBNAIL_BYTES + 1)
    else:
        data = download_photo(source)
    info = identify(data)
    if expected is not None and info != expected:
        raise ValueError("Thumbnail bytes changed since verification")
    if not path.exists():
        with NamedTemporaryFile(mode="wb", dir=CACHE, prefix=f"{source.asset_key}-", suffix=".tmp",
                                delete=False) as file:
            temporary = Path(file.name)
            file.write(data)
        try:
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
    return info, data


def prepare_index(snapshot: CatalogSnapshot, path: Path) -> None:
    sources = all_photos(snapshot)
    index = {}
    failures = []

    def prepare(pair):
        key, source = pair
        try:
            return key, cached_photo(source)[0], None
        except Exception as error:
            return key, None, f"{type(error).__name__}: {error}"

    with ThreadPoolExecutor(max_workers=4) as executor:
        for key, info, error in executor.map(prepare, sources.items()):
            if info is not None:
                index[key] = info.model_dump()
            else:
                failures.append((key, error))
    for key, error in failures:
        print(f"Skipped thumbnail {key}: {error}")
    if failures:
        raise RuntimeError("The image index is unchanged. Retry downloading the failed thumbnails.")
    path.write_text(json.dumps(index, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Verified thumbnail bytes: {len(index)}/{len(sources)}")


def load_assets(snapshot: CatalogSnapshot, index: dict[str, AssetInfo]) -> dict[str, bytes]:
    sources = all_photos(snapshot)
    with ThreadPoolExecutor(max_workers=4) as executor:
        keys = [key for key in sources if key in index]
        results = executor.map(lambda key: cached_photo(sources[key], index[key])[1], keys)
        return dict(zip(keys, results))
