"""Database-independent tests of the exact keyset algorithm and SQL dialect."""

from types import SimpleNamespace

import pytest
from pydantic import ValidationError
from sqlalchemy import Column, Integer, MetaData, Table, create_engine, select
from sqlalchemy.dialects import mssql
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from app.schemas.common import CursorPagination
from app.services.cursor import cursor_page


@pytest.mark.parametrize("cursor", ["0", "-1", "x", str(2**63)])
def test_invalid_cursor(cursor):
    with pytest.raises(ValidationError):
        CursorPagination(cursor=cursor)


def test_cursor_does_not_skip_with_deleted_anchor_and_id_gaps():
    engine = create_engine("sqlite://")
    class Base(DeclarativeBase):
        pass

    class Record(Base):
        __tablename__ = "records"
        id: Mapped[int] = mapped_column(primary_key=True)

    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add_all(Record(id=n) for n in (1, 4, 9, 15, 21))
        db.flush()
        query = select(Record)
        page, cursor = cursor_page(db, query, Record, CursorPagination(limit=2))
        assert [row.id for row in page] == [1, 4] and cursor == "4"
        db.delete(db.get(Record, 4))
        db.flush()
        page, cursor = cursor_page(db, query, Record, CursorPagination(limit=2, cursor=cursor))
        assert [row.id for row in page] == [9, 15] and cursor == "15"
        page, cursor = cursor_page(db, query, Record, CursorPagination(limit=2, cursor=cursor))
        assert [row.id for row in page] == [21] and cursor is None
        page, cursor = cursor_page(db, query, Record, CursorPagination(limit=2, cursor="21"))
        assert page == [] and cursor is None


def test_query_uses_key_and_top_not_offset():
    records = Table("records", MetaData(), Column("id", Integer, primary_key=True))

    class InspectSession:
        def scalars(self, query):
            sql = str(query.compile(dialect=mssql.dialect(), compile_kwargs={"literal_binds": True}))
            assert "TOP 13" in sql and "records.id > 10" in sql and "ORDER BY records.id" in sql
            assert "OFFSET" not in sql.upper() and "COUNT" not in sql.upper()
            return self

        def all(self):
            return []

    cursor_page(InspectSession(), select(records), SimpleNamespace(id=records.c.id),
                CursorPagination(cursor="10", limit=12))


def test_catalog_http_cursor_pages(configured_app, monkeypatch):
    """Exercise all three public HTTP routes with local fixture rows, no SQL Server."""
    from fastapi.testclient import TestClient
    from sqlalchemy import event, text
    from sqlalchemy.pool import StaticPool

    from app.db import get_db
    from app.models import Attraction, CatalogPhoto, City, Country, Review

    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def sqlite_functions(connection, _):
        # The real database supplies this SQL Server collation and aggregation.
        connection.create_collation("Cyrillic_General_100_CI_AS",
                                    lambda a, b: (a.casefold() > b.casefold()) - (a.casefold() < b.casefold()))

        class Count:
            def __init__(self):
                self.value = 0

            def step(self, value):
                self.value += value is not None

            def finalize(self):
                return self.value

        connection.create_aggregate("count_big", 1, Count)

    with engine.begin() as conn:
        for model in (Country, City, Attraction, CatalogPhoto, Review):
            # Read-only fixture schema: actual ORM table/column names, without
            # SQL Server-specific DDL constraints (tested by sql_client separately).
            columns = ", ".join(f'"{column.name}" ' + ("INTEGER" if column.name.endswith("id") else "TEXT")
                                for column in model.__table__.columns)
            conn.execute(text(f'CREATE TABLE "{model.__tablename__}" ({columns})'))
        conn.execute(text("INSERT INTO countries (id, name, code) VALUES (1, 'North', 'NO'), (7, 'South', 'SO')"))
        conn.execute(text("INSERT INTO cities (id, name, region, country_id) VALUES "
                          "(3, 'Alpha', '', 1), (9, 'Beta', '', 1), (15, 'Gamma', '', 7)"))
        conn.execute(text("INSERT INTO attractions (id, name, description, city_id) VALUES "
                          "(2, 'Museum', 'Gallery', 3), (6, 'Park', NULL, 3), (13, 'Museum II', NULL, 9),"
                          "(25, 'Bridge', NULL, 15)"))

    def testing_db():
        with Session(engine) as session:
            yield session

    monkeypatch.setitem(configured_app.dependency_overrides, get_db, testing_db)
    with TestClient(configured_app) as client:
        for kind, params, expected in (
            ("countries", {}, ["1", "7"]),
            ("cities", {"country_id": "1"}, ["3", "9"]),
            ("attractions", {"country_id": "1"}, ["2", "6", "13"]),
            ("attractions", {"country_id": "1", "q": "Museum"}, ["2", "13"]),
            ("attractions", {"q": "Gallery", "search_details": True}, ["2"]),
        ):
            cursor = None
            ids = []
            while True:
                query = {**params, "limit": 1}
                if cursor is not None:
                    query["cursor"] = cursor
                page = client.get(f"/api/v1/{kind}", params=query).raise_for_status().json()
                assert set(page) == {"items", "limit", "next_cursor"}
                ids += [item["id"] for item in page["items"]]
                if page["next_cursor"] is None:
                    break
                assert page["next_cursor"] != cursor
                cursor = page["next_cursor"]
            assert ids == expected
            assert client.get(f"/api/v1/{kind}", params={"offset": 1}).status_code == 422

    engine.dispose()
