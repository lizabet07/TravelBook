"""Refresh the pinned Commons derivatives without changing attribution."""

import json
from collections import Counter
from io import BytesIO
from itertools import batched

from PIL import Image

from app.errors import ApiError
from app.schemas.catalog import CatalogSnapshot, trusted_thumbnail
from build_catalog_snapshot import COMMONS, api, canonical_url, parallel
from catalog_assets import CATALOG, CATALOG_IMAGE_WIDTH, ThumbnailTooLarge, all_photos, cached_photo


def commons_images(page_ids, width):
    pages = api(
        COMMONS, action="query", pageids="|".join(map(str, page_ids)), prop="imageinfo",
        iiprop="url|sha1", iilimit=1, iiurlwidth=width, formatversion=2,
    )["query"]["pages"]
    return {page["pageid"]: page.get("imageinfo", []) for page in pages if "pageid" in page}


def derivative(source, revisions):
    for image in revisions:
        if image.get("sha1") == source.original_sha1:
            url = trusted_thumbnail(canonical_url(image.get("thumburl") or image["url"]))
            return source.model_copy(update={"image_url": url})
    raise ValueError(f"Original revision changed for {source.title}")


def main():
    snapshot_path = CATALOG / "catalog.json"
    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    photos = all_photos(CatalogSnapshot.model_validate(snapshot))
    page_ids = sorted({photo.commons_page_id for photo in photos.values()})
    batches = parallel(lambda ids: commons_images(ids, CATALOG_IMAGE_WIDTH), batched(page_ids, 20))
    revisions = {page_id: images for batch in batches for page_id, images in batch.items()}

    def prepare(source):
        for width in (CATALOG_IMAGE_WIDTH, 960, 640, 480, 330, 250):
            batch = revisions if width == CATALOG_IMAGE_WIDTH else commons_images([source.commons_page_id], width)
            image = batch.get(source.commons_page_id, [])
            candidate = derivative(source, image)
            try:
                info, data = cached_photo(candidate)
            except (ThumbnailTooLarge, ApiError, KeyError) as error:
                # Commons may return a multi-picture JPEG as the original.
                # A smaller derivative can be a regular, browser-ready JPEG.
                can_resize = (
                    isinstance(error, ThumbnailTooLarge)
                    or isinstance(error, ApiError) and error.status_code == 413
                    or isinstance(error, KeyError) and error.args == ("MPO",)
                )
                if width == 250 or not can_resize:
                    raise
                continue
            with Image.open(BytesIO(data)) as decoded:
                return candidate.image_url, info.model_dump(), decoded.width, len(data)

    results = {}
    failures = []

    def attempt(item):
        key, source = item
        try:
            return key, prepare(source)
        except Exception as error:
            print(f"{key}: {type(error).__name__}: {error}", flush=True)
            return key, None

    for key, result in parallel(attempt, photos.items()):
        if result is None:
            failures.append(key)
        else:
            results[key] = result
    if failures:
        raise RuntimeError(f"{len(failures)} images could not be refreshed. The catalog is unchanged.")

    for kind in ("countries", "cities", "attractions"):
        for row in snapshot[kind]:
            if photo := row["photo"]:
                key = f"{photo['commons_page_id']}-{photo['original_sha1']}"
                photo["image_url"] = results[key][0]
    CatalogSnapshot.model_validate(snapshot)
    index = {key: result[1] for key, result in results.items()}
    snapshot_path.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (CATALOG / "catalog_assets.json").write_text(json.dumps(index, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    widths = Counter(result[2] for result in results.values())
    print(f"Verified files: {len(results)}, total bytes: {sum(result[3] for result in results.values())}")
    print(f"Widths: {sorted(widths.items())}")


if __name__ == "__main__":
    main()
