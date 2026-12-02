from pydantic import BaseModel, ConfigDict, Field

from app.schemas.trips import TripStatus


class Coordinates(BaseModel):
    model_config = ConfigDict(frozen=True)

    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class MapCountry(BaseModel):
    id: str
    code: str
    name: str
    statuses: list[TripStatus]
    display_status: TripStatus


class MapCity(BaseModel):
    id: str
    country_id: str
    country_code: str
    name: str
    region: str
    coordinates: Coordinates | None


class MapAttraction(BaseModel):
    id: str
    city_id: str
    name: str
    address: str | None
    coordinates: Coordinates | None


class MapAttractionPage(BaseModel):
    items: list[MapAttraction]
    total: int
    limit: int
    offset: int


class UserMap(BaseModel):
    countries: list[MapCountry]
    visited_cities: list[MapCity]


class TripMap(BaseModel):
    trip_id: str
    status: TripStatus
    countries: list[MapCountry]
    cities: list[MapCity]
    attractions: MapAttractionPage
