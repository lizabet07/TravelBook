from itertools import groupby
from operator import attrgetter

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Attraction, City, Country, Trip, TripCity
from app.schemas.common import Pagination
from app.schemas.maps import MapAttraction, MapAttractionPage, MapCity, MapCountry, TripMap, UserMap
from app.schemas.trips import TripStatus
from app.services.catalog import stored_coordinates
from app.services.trip_access import require_trip_access


STATUS_PRIORITY: tuple[TripStatus, ...] = ("visited", "planned", "wishlist")


def country_for_map(country: Country, statuses: set[str]) -> MapCountry:
    ordered = [status for status in STATUS_PRIORITY if status in statuses]
    return MapCountry(
        id=str(country.id), code=country.code, name=country.name,
        statuses=ordered, display_status=ordered[0],
    )


def city_for_map(city: City, country: Country) -> MapCity:
    return MapCity(
        id=str(city.id), country_id=str(country.id), country_code=country.code,
        name=city.name, region=city.region,
        coordinates=stored_coordinates(city),
    )


def user_map(db: Session, user_id: int) -> UserMap:
    # Select only comparable catalog fields; no trip titles or dates are needed.
    countries_query = (
        select(Country, Trip.status)
        .join(City, City.country_id == Country.id)
        .join(TripCity, TripCity.city_id == City.id)
        .join(Trip, Trip.id == TripCity.trip_id)
        .where(Trip.user_id == user_id)
        .distinct()
        .order_by(Country.id)
    )
    countries = [
        country_for_map(country, {row[1] for row in rows})
        for country, rows in groupby(db.execute(countries_query), key=lambda row: row[0])
    ]

    visited_query = (
        select(City, Country)
        .join(Country, Country.id == City.country_id)
        .join(TripCity, TripCity.city_id == City.id)
        .join(Trip, Trip.id == TripCity.trip_id)
        .where(Trip.user_id == user_id, Trip.status == "visited")
        .distinct()
        .order_by(City.id)
    )
    visited_cities = [city_for_map(city, country) for city, country in db.execute(visited_query)]
    return UserMap(countries=countries, visited_cities=visited_cities)


def trip_map(db: Session, user_id: int, trip_id: int, pagination: Pagination) -> TripMap:
    trip, _ = require_trip_access(db, user_id, trip_id, "read")
    cities_query = (
        select(City, Country)
        .join(Country, Country.id == City.country_id)
        .join(TripCity, TripCity.city_id == City.id)
        .where(TripCity.trip_id == trip_id)
        .order_by(City.id)
    )
    city_rows = db.execute(cities_query).all()
    countries = {country.id: country for _, country in city_rows}

    attractions_query = (
        select(Attraction)
        .join(TripCity, TripCity.city_id == Attraction.city_id)
        .where(TripCity.trip_id == trip_id)
    )
    total = db.scalar(attractions_query.with_only_columns(func.count_big(Attraction.id)))
    attractions: list[MapAttraction] = []
    if pagination.offset < total:
        page = db.scalars(
            attractions_query.order_by(Attraction.id).offset(pagination.offset).limit(pagination.limit)
        )
        for item in page:
            attractions.append(MapAttraction(
                id=str(item.id), city_id=str(item.city_id), name=item.name,
                address=item.address, coordinates=stored_coordinates(item),
            ))
    return TripMap(
        trip_id=str(trip.id),
        status=trip.status,
        countries=[
            country_for_map(country, {trip.status})
            for country in sorted(countries.values(), key=attrgetter("id"))
        ],
        cities=[city_for_map(city, country) for city, country in city_rows],
        attractions=MapAttractionPage(
            items=attractions, total=total, limit=pagination.limit, offset=pagination.offset
        ),
    )
