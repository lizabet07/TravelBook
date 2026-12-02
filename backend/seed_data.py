from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.db import acquire_schema_lock, get_engine
from app.models import Attraction, City, Country, ExpenseCategory


DESTINATIONS = (
    ("RU", "Россия", "Москва", "", "Московский Кремль"),
    ("FR", "Франция", "Париж", "Иль-де-Франс", "Эйфелева башня"),
)
CATEGORIES = ("Транспорт", "Жильё", "Питание", "Развлечения", "Другое")


def seed_data() -> dict[str, int]:
    added = dict.fromkeys(("countries", "cities", "attractions", "expense_categories"), 0)
    with get_engine().begin() as connection:
        database, schema = connection.execute(text("SELECT DB_NAME(), SCHEMA_NAME()")).one()
        if database != "TravelBook" or schema != "dbo":
            raise RuntimeError("Seed data requires the TravelBook database and default schema dbo.")
        acquire_schema_lock(connection)

        with Session(bind=connection) as session:
            for code, country_name, city_name, region, attraction_name in DESTINATIONS:
                country = session.scalar(select(Country).where(Country.code == code))
                if country is None:
                    country = Country(code=code, name=country_name)
                    session.add(country)
                    session.flush()
                    added["countries"] += 1

                city = session.scalar(
                    select(City).where(
                        City.country_id == country.id,
                        City.region == region,
                        City.name == city_name,
                    )
                )
                if city is None:
                    city = City(country=country, region=region, name=city_name)
                    session.add(city)
                    session.flush()
                    added["cities"] += 1

                attraction = session.scalar(
                    select(Attraction.id).where(
                        Attraction.city_id == city.id, Attraction.name == attraction_name
                    )
                )
                if attraction is None:
                    session.add(Attraction(city=city, name=attraction_name))
                    added["attractions"] += 1

            for name in CATEGORIES:
                if session.scalar(select(ExpenseCategory.id).where(ExpenseCategory.name == name)) is None:
                    session.add(ExpenseCategory(name=name))
                    added["expense_categories"] += 1

            session.flush()
    return added


if __name__ == "__main__":
    for table, count in seed_data().items():
        print(f"{table}: added {count}")
