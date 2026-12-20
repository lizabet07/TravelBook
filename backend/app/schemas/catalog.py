from datetime import date
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, Field, StringConstraints, field_validator, model_validator

from app.schemas.maps import Coordinates


ISOCode = Annotated[str, StringConstraints(pattern=r"^[A-Z]{2}$")]
QID = Annotated[str, StringConstraints(pattern=r"^Q[1-9][0-9]{0,22}$")]
SHA1 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{40}$")]
SHA256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
CatalogKind = Literal["countries", "cities", "attractions"]
THUMBNAIL_HOSTS = {"thumb.wikimedia.org", "upload.wikimedia.org"}
MAX_THUMBNAIL_BYTES = 2 * 1024 * 1024
ManualPhotoLicense = Literal["CC BY 4.0", "CC BY-SA 4.0", "CC0 1.0"]
MANUAL_LICENSE_URLS = {
    "CC BY 4.0": "https://creativecommons.org/licenses/by/4.0/",
    "CC BY-SA 4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
    "CC0 1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
}


def trusted_thumbnail(url: str) -> str:
    parts = urlsplit(url)
    if (
        parts.scheme != "https"
        or parts.netloc not in THUMBNAIL_HOSTS
        or not parts.path.startswith("/wikipedia/commons/")
    ):
        raise ValueError("Expected an HTTPS Wikimedia Commons image URL")
    return url


class PhotoSource(BaseModel):
    commons_page_id: int = Field(gt=0)
    title: str = Field(min_length=1, max_length=300)
    author: str = Field(min_length=1, max_length=1024)
    credit: str | None = Field(default=None, max_length=2048)
    license_code: str = Field(pattern=r"^(?:CC BY(?:-SA)? (?:1\.0|2\.0|2\.5|3\.0|4\.0)|CC0 1\.0)$")
    license_url: str = Field(max_length=240)
    source_url: str = Field(max_length=2048)
    image_url: str = Field(max_length=2048)
    original_sha1: SHA1
    file_timestamp: str = Field(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")
    verified_at: date
    depicts_capital: bool = False
    depicts_city_attraction: bool = False
    depicts_country_place: bool = False

    @field_validator("image_url")
    @classmethod
    def validate_image_url(cls, url: str) -> str:
        return trusted_thumbnail(url)

    @model_validator(mode="after")
    def verify_license_metadata(self):
        source = urlsplit(self.source_url)
        if source.scheme != "https" or source.netloc != "commons.wikimedia.org" or not source.path.startswith("/wiki/File:"):
            raise ValueError("Expected a Wikimedia Commons file page")
        if self.license_code == "CC0 1.0":
            expected = "https://creativecommons.org/publicdomain/zero/1.0/"
        else:
            _, family, version = self.license_code.split()
            expected = f"https://creativecommons.org/licenses/{family.lower()}/{version}/"
        if not self.license_url.startswith(expected):
            raise ValueError("The Creative Commons code and URL do not match")
        return self

    @property
    def asset_key(self) -> str:
        return f"{self.commons_page_id}-{self.original_sha1}"


class SourceEntity(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    description: str | None
    description_language: Literal["ru", "en"] | None
    qid: QID | None
    wikidata_revision: int | None
    coordinates: tuple[Annotated[float, Field(ge=-90, le=90)], Annotated[float, Field(ge=-180, le=180)]] | None
    photo: PhotoSource | None


class CountrySource(SourceEntity):
    code: ISOCode
    name: str = Field(min_length=1, max_length=120)


class CitySource(SourceEntity):
    country_code: ISOCode
    geoname_id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=120)
    region: str = Field(max_length=120)


class AttractionSource(SourceEntity):
    qid: QID
    geoname_id: int = Field(gt=0)


class CatalogSnapshot(BaseModel):
    version: Literal[1]
    generated_at: date
    geonames_sha256: dict[str, SHA256]
    countries: list[CountrySource]
    cities: list[CitySource]
    attractions: list[AttractionSource]

    @model_validator(mode="after")
    def verify_references(self):
        codes = {country.code for country in self.countries}
        cities = {city.geoname_id for city in self.cities}
        attractions = {attraction.qid for attraction in self.attractions}
        if len(codes) != len(self.countries) or len(cities) != len(self.cities) or len(attractions) != len(self.attractions):
            raise ValueError("Duplicate source IDs in the catalog snapshot")
        if any(city.country_code not in codes for city in self.cities):
            raise ValueError("A city references an unknown country")
        if any(attraction.geoname_id not in cities for attraction in self.attractions):
            raise ValueError("An attraction references an unknown city")
        return self


class AssetInfo(BaseModel):
    sha256: SHA256
    media_type: Literal["image/jpeg", "image/png", "image/webp"]


class CatalogPhotoResponse(BaseModel):
    id: str
    title: str
    author: str
    credit: str | None
    license_code: str
    license_url: str
    source_url: str
    verified_at: date
    depiction: str | None
    content_url: str


class CatalogCountryResponse(BaseModel):
    id: str
    code: str
    name: str
    description: str | None
    coordinates: Coordinates | None
    photo: CatalogPhotoResponse | None


class CatalogCityResponse(BaseModel):
    id: str
    country_id: str
    name: str
    region: str
    description: str | None
    coordinates: Coordinates | None
    photo: CatalogPhotoResponse | None


class CatalogCountryPage(BaseModel):
    items: list[CatalogCountryResponse]
    total: int
    limit: int
    offset: int


class CatalogCityPage(BaseModel):
    items: list[CatalogCityResponse]
    total: int
    limit: int
    offset: int
