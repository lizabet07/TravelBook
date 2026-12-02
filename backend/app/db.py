import os
from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import ArgumentError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


load_dotenv(Path(__file__).resolve().parents[2] / ".env")


class Base(DeclarativeBase):
    pass


SessionLocal = sessionmaker()


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise ArgumentError("DATABASE_URL is not configured")
    return create_engine(
        database_url,
        pool_pre_ping=True,
        connect_args={"timeout": 5},
    )


def get_db() -> Iterator[Session]:
    with SessionLocal(bind=get_engine()) as session:
        yield session


def acquire_schema_lock(connection: Connection) -> None:
    result = connection.execute(
        text(
            "DECLARE @result int; "
            "EXEC @result = sys.sp_getapplock "
            "@Resource = 'TravelBook schema', @LockMode = 'Exclusive', "
            "@LockOwner = 'Transaction', @LockTimeout = 5000; "
            "SELECT @result"
        )
    ).scalar_one()
    if result < 0:
        raise RuntimeError("Could not acquire the TravelBook schema lock.")
