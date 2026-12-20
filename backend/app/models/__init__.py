from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    ForeignKey,
    FetchedValue,
    Identity,
    Index,
    DECIMAL,
    SmallInteger,
    String,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.mssql import BINARY, BIT, DATETIME2, NVARCHAR, TIME, TIMESTAMP, VARBINARY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

BINARY_COLLATION = "Latin1_General_100_BIN2"
COORDINATE_CHECK = (
    "(latitude IS NULL AND longitude IS NULL) OR "
    "(latitude IS NOT NULL AND longitude IS NOT NULL "
    "AND latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180)"
)


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("email", name="uq_users_email"),
        CheckConstraint(
            "CONVERT(varbinary(508), email) = CONVERT(varbinary(508), LOWER(email))",
            name="ck_users_email_normalized",
        ),
        CheckConstraint(
            "CONVERT(varbinary(10), role) IN (0x75736572, 0x61646D696E)",
            name="ck_users_role",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(start=1, increment=1), primary_key=True)
    email: Mapped[str] = mapped_column(NVARCHAR(254))
    password_hash: Mapped[str] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(NVARCHAR(80))
    role: Mapped[str] = mapped_column(String(10), server_default=text("'user'"))
    created_at: Mapped[datetime] = mapped_column(DATETIME2(precision=3), server_default=text("SYSUTCDATETIME()"))

    trips: Mapped[list[Trip]] = relationship(
        back_populates="user", passive_deletes="all"
    )
    favorites: Mapped[list[Favorite]] = relationship(
        back_populates="user", passive_deletes="all"
    )
    reviews: Mapped[list[Review]] = relationship(
        back_populates="user", passive_deletes="all"
    )


    auth_sessions: Mapped[list[AuthSession]] = relationship(
        back_populates="user", passive_deletes="all"
    )


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    __table_args__ = (
        Index("ix_auth_sessions_user_id", "user_id"),
        Index("ix_auth_sessions_expires_at", "expires_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", name="fk_auth_sessions_user_id", ondelete="CASCADE", onupdate="NO ACTION"),
    )
    refresh_hash: Mapped[bytes] = mapped_column(BINARY(32))
    expires_at: Mapped[datetime] = mapped_column(DATETIME2(precision=3))
    revoked_at: Mapped[datetime | None] = mapped_column(DATETIME2(precision=3))
    user: Mapped[User] = relationship(back_populates="auth_sessions")


class Country(Base):
    __tablename__ = "countries"
    __table_args__ = (
        CheckConstraint(COORDINATE_CHECK, name="ck_countries_coordinates"),
        UniqueConstraint("code", name="uq_countries_code"),
        CheckConstraint(
            "DATALENGTH(code) = 2 AND code LIKE '[A-Z][A-Z]'",
            name="ck_countries_code",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(start=1, increment=1), primary_key=True)
    code: Mapped[str] = mapped_column(String(2, collation=BINARY_COLLATION))
    name: Mapped[str] = mapped_column(NVARCHAR(120))
    description: Mapped[str | None] = mapped_column(NVARCHAR(None))
    latitude: Mapped[Decimal | None] = mapped_column(DECIMAL(9, 6))
    longitude: Mapped[Decimal | None] = mapped_column(DECIMAL(9, 6))

    cities: Mapped[list[City]] = relationship(
        back_populates="country", passive_deletes="all"
    )


class City(Base):
    __tablename__ = "cities"
    __table_args__ = (
        CheckConstraint(COORDINATE_CHECK, name="ck_cities_coordinates"),
        Index("ux_cities_geoname_id", "geoname_id", unique=True, mssql_where=text("geoname_id IS NOT NULL")),
        UniqueConstraint("country_id", "region", "name", name="uq_cities_country_id_region_name"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(start=1, increment=1), primary_key=True)
    country_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("countries.id", name="fk_cities_country_id", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(NVARCHAR(120))
    description: Mapped[str | None] = mapped_column(NVARCHAR(None))
    latitude: Mapped[Decimal | None] = mapped_column(DECIMAL(9, 6))
    longitude: Mapped[Decimal | None] = mapped_column(DECIMAL(9, 6))
    geoname_id: Mapped[int | None] = mapped_column(BigInteger)
    region: Mapped[str] = mapped_column(NVARCHAR(120), server_default=text("N''"))

    country: Mapped[Country] = relationship(back_populates="cities")
    attractions: Mapped[list[Attraction]] = relationship(
        back_populates="city", passive_deletes="all"
    )
    trip_links: Mapped[list[TripCity]] = relationship(
        back_populates="city", passive_deletes="all"
    )


class Attraction(Base):
    __tablename__ = "attractions"
    __table_args__ = (
        Index("ix_attractions_city_id", "city_id"),
        CheckConstraint(COORDINATE_CHECK, name="ck_attractions_coordinates"),
        Index("ux_attractions_wikidata_qid", "wikidata_qid", unique=True, mssql_where=text("wikidata_qid IS NOT NULL")),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(start=1, increment=1), primary_key=True)
    city_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("cities.id", name="fk_attractions_city_id", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(NVARCHAR(160))
    description: Mapped[str | None] = mapped_column(NVARCHAR(None))
    address: Mapped[str | None] = mapped_column(NVARCHAR(240))
    latitude: Mapped[Decimal | None] = mapped_column(DECIMAL(9, 6))
    longitude: Mapped[Decimal | None] = mapped_column(DECIMAL(9, 6))
    wikidata_qid: Mapped[str | None] = mapped_column(String(24, collation=BINARY_COLLATION))
    catalog_photo_override: Mapped[bool] = mapped_column(BIT, server_default=text("0"))

    city: Mapped[City] = relationship(back_populates="attractions")
    favorites: Mapped[list[Favorite]] = relationship(
        back_populates="attraction", passive_deletes="all"
    )
    reviews: Mapped[list[Review]] = relationship(
        back_populates="attraction", passive_deletes="all"
    )
    plan_items: Mapped[list[TripPlanItem]] = relationship(
        back_populates="attraction", passive_deletes="all"
    )


class CatalogPhoto(Base):
    __tablename__ = "catalog_photos"
    __table_args__ = (
        CheckConstraint(
            "(CASE WHEN country_id IS NULL THEN 0 ELSE 1 END + "
            "CASE WHEN city_id IS NULL THEN 0 ELSE 1 END + "
            "CASE WHEN attraction_id IS NULL THEN 0 ELSE 1 END) = 1",
            name="ck_catalog_photos_one_subject",
        ),
        CheckConstraint("DATALENGTH(image) BETWEEN 1 AND 2097152", name="ck_catalog_photos_image_size"),
        CheckConstraint(
            "(commons_page_id IS NOT NULL AND original_sha1 IS NOT NULL AND file_timestamp IS NOT NULL) "
            "OR (attraction_id IS NOT NULL AND commons_page_id IS NULL "
            "AND original_sha1 IS NULL AND file_timestamp IS NULL)",
            name="ck_catalog_photos_provenance",
        ),
        CheckConstraint(
            "media_type IN ('image/jpeg', 'image/png', 'image/webp')",
            name="ck_catalog_photos_media_type",
        ),
        Index("ux_catalog_photos_country_id", "country_id", unique=True, mssql_where=text("country_id IS NOT NULL")),
        Index("ux_catalog_photos_city_id", "city_id", unique=True, mssql_where=text("city_id IS NOT NULL")),
        Index("ux_catalog_photos_attraction_id", "attraction_id", unique=True, mssql_where=text("attraction_id IS NOT NULL")),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(start=1, increment=1), primary_key=True)
    country_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("countries.id", name="fk_catalog_photos_country_id", ondelete="CASCADE", onupdate="NO ACTION")
    )
    city_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("cities.id", name="fk_catalog_photos_city_id", ondelete="CASCADE", onupdate="NO ACTION")
    )
    attraction_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("attractions.id", name="fk_catalog_photos_attraction_id", ondelete="CASCADE", onupdate="NO ACTION")
    )
    commons_page_id: Mapped[int | None] = mapped_column(BigInteger)
    title: Mapped[str] = mapped_column(NVARCHAR(300))
    author: Mapped[str] = mapped_column(NVARCHAR(1024))
    credit: Mapped[str | None] = mapped_column(NVARCHAR(2048))
    license_code: Mapped[str] = mapped_column(String(40))
    license_url: Mapped[str] = mapped_column(String(240))
    source_url: Mapped[str] = mapped_column(String(2048))
    original_sha1: Mapped[str | None] = mapped_column(String(40))
    file_timestamp: Mapped[str | None] = mapped_column(String(24))
    verified_at: Mapped[date] = mapped_column(Date)
    depiction: Mapped[str | None] = mapped_column(String(24))
    media_type: Mapped[str] = mapped_column(String(20))
    image_sha256: Mapped[str] = mapped_column(String(64))
    image: Mapped[bytes] = mapped_column(VARBINARY, deferred=True)


class Favorite(Base):
    __tablename__ = "favorites"
    __table_args__ = (
        Index("ix_favorites_attraction_id", "attraction_id"),
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", name="fk_favorites_user_id", ondelete="CASCADE", onupdate="NO ACTION"),
        primary_key=True,
    )
    attraction_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("attractions.id", name="fk_favorites_attraction_id", ondelete="CASCADE", onupdate="NO ACTION"),
        primary_key=True,
    )
    created_at: Mapped[datetime] = mapped_column(DATETIME2(precision=3), server_default=text("SYSUTCDATETIME()"))

    user: Mapped[User] = relationship(back_populates="favorites")
    attraction: Mapped[Attraction] = relationship(back_populates="favorites")


class Review(Base):
    __tablename__ = "reviews"
    __table_args__ = (
        UniqueConstraint("user_id", "attraction_id", name="uq_reviews_user_id_attraction_id"),
        Index("ix_reviews_attraction_id", "attraction_id"),
        CheckConstraint(
            "rating BETWEEN 1 AND 5",
            name="ck_reviews_rating",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(start=1, increment=1), primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", name="fk_reviews_user_id", ondelete="CASCADE", onupdate="NO ACTION"),
        nullable=False,
    )
    attraction_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("attractions.id", name="fk_reviews_attraction_id", ondelete="CASCADE", onupdate="NO ACTION"),
        nullable=False,
    )
    rating: Mapped[int] = mapped_column(SmallInteger)
    comment: Mapped[str | None] = mapped_column(NVARCHAR(None))
    created_at: Mapped[datetime] = mapped_column(DATETIME2(precision=3), server_default=text("SYSUTCDATETIME()"))
    updated_at: Mapped[datetime] = mapped_column(DATETIME2(precision=3), server_default=text("SYSUTCDATETIME()"))

    user: Mapped[User] = relationship(back_populates="reviews")
    attraction: Mapped[Attraction] = relationship(back_populates="reviews")


class Trip(Base):
    __tablename__ = "trips"
    __table_args__ = (
        CheckConstraint("LEN(LTRIM(title)) > 0", name="ck_trips_title_nonblank"),
        Index("ix_trips_user_id_status", "user_id", "status"),
        CheckConstraint(
            "status IN ('wishlist', 'planned', 'visited') AND DATALENGTH(status) = 7 + CASE WHEN status = 'wishlist' THEN 1 ELSE 0 END",
            name="ck_trips_status",
        ),
        CheckConstraint(
            "(status = 'wishlist' AND start_date IS NULL AND end_date IS NULL) "
            "OR (start_date IS NOT NULL AND end_date IS NOT NULL AND end_date >= start_date)",
            name="ck_trips_dates",
        ),
        CheckConstraint(
            "budget >= 0",
            name="ck_trips_budget",
        ),
        CheckConstraint(
            "DATALENGTH(currency) = 3 AND currency LIKE '[A-Z][A-Z][A-Z]'",
            name="ck_trips_currency",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(start=1, increment=1), primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", name="fk_trips_user_id", ondelete="CASCADE", onupdate="NO ACTION"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(NVARCHAR(160))
    description: Mapped[str | None] = mapped_column(NVARCHAR(None))
    status: Mapped[str] = mapped_column(String(12, collation=BINARY_COLLATION))
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    budget: Mapped[Decimal | None] = mapped_column(DECIMAL(12, 2))
    currency: Mapped[str] = mapped_column(String(3, collation=BINARY_COLLATION))
    created_at: Mapped[datetime] = mapped_column(DATETIME2(precision=3), server_default=text("SYSUTCDATETIME()"))
    updated_at: Mapped[datetime] = mapped_column(DATETIME2(precision=3), server_default=text("SYSUTCDATETIME()"))
    row_version: Mapped[bytes] = mapped_column(
        TIMESTAMP, server_default=FetchedValue(), server_onupdate=FetchedValue()
    )

    user: Mapped[User] = relationship(back_populates="trips")
    city_links: Mapped[list[TripCity]] = relationship(
        back_populates="trip", passive_deletes="all"
    )
    photos: Mapped[list[TripPhoto]] = relationship(
        back_populates="trip", passive_deletes="all"
    )
    plan_items: Mapped[list[TripPlanItem]] = relationship(
        back_populates="trip", passive_deletes="all"
    )
    packing_items: Mapped[list[PackingItem]] = relationship(
        back_populates="trip", passive_deletes="all"
    )
    expenses: Mapped[list[Expense]] = relationship(
        back_populates="trip", passive_deletes="all"
    )


class TripMember(Base):
    __tablename__ = "trip_members"
    __table_args__ = (
        CheckConstraint("role IN ('editor', 'viewer') AND DATALENGTH(role) = 6", name="ck_trip_members_role"),
        Index("ix_trip_members_user_trip", "user_id", "trip_id"),
    )

    trip_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("trips.id", name="fk_trip_members_trip_id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", name="fk_trip_members_user_id", ondelete="NO ACTION"), primary_key=True
    )
    role: Mapped[str] = mapped_column(String(6, collation=BINARY_COLLATION))
    joined_at: Mapped[datetime] = mapped_column(DATETIME2(precision=3), server_default=text("SYSUTCDATETIME()"))


class TripInvitation(Base):
    __tablename__ = "trip_invitations"
    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_trip_invitations_token_hash"),
        CheckConstraint("role IN ('editor', 'viewer') AND DATALENGTH(role) = 6", name="ck_trip_invitations_role"),
        CheckConstraint("role = 'viewer' OR recipient_user_id IS NOT NULL", name="ck_trip_invitations_target"),
        CheckConstraint(
            "(accepted_at IS NULL AND accepted_by IS NULL) OR "
            "(accepted_at IS NOT NULL AND accepted_by IS NOT NULL AND revoked_at IS NULL "
            "AND (recipient_user_id IS NULL OR accepted_by = recipient_user_id))",
            name="ck_trip_invitations_acceptance",
        ),
        CheckConstraint("expires_at > created_at", name="ck_trip_invitations_expiry"),
        Index("ix_trip_invitations_trip_expiry", "trip_id", "expires_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(start=1, increment=1), primary_key=True)
    trip_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("trips.id", name="fk_trip_invitations_trip_id", ondelete="CASCADE")
    )
    created_by: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", name="fk_trip_invitations_created_by", ondelete="NO ACTION")
    )
    recipient_user_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", name="fk_trip_invitations_recipient", ondelete="NO ACTION")
    )
    accepted_by: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", name="fk_trip_invitations_accepted_by", ondelete="NO ACTION")
    )
    role: Mapped[str] = mapped_column(String(6, collation=BINARY_COLLATION))
    token_hash: Mapped[bytes] = mapped_column(BINARY(32))
    created_at: Mapped[datetime] = mapped_column(DATETIME2(precision=3))
    expires_at: Mapped[datetime] = mapped_column(DATETIME2(precision=3))
    accepted_at: Mapped[datetime | None] = mapped_column(DATETIME2(precision=3))
    revoked_at: Mapped[datetime | None] = mapped_column(DATETIME2(precision=3))


class TripCity(Base):
    __tablename__ = "trip_cities"
    __table_args__ = (
        Index("ix_trip_cities_city_id", "city_id"),
    )

    trip_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("trips.id", name="fk_trip_cities_trip_id", ondelete="CASCADE", onupdate="NO ACTION"),
        primary_key=True,
    )
    city_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("cities.id", name="fk_trip_cities_city_id", ondelete="NO ACTION", onupdate="NO ACTION"),
        primary_key=True,
    )

    trip: Mapped[Trip] = relationship(back_populates="city_links")
    city: Mapped[City] = relationship(back_populates="trip_links")


class TripPhoto(Base):
    __tablename__ = "trip_photos"
    __table_args__ = (
        UniqueConstraint("storage_key", name="uq_trip_photos_storage_key"),
        Index("ix_trip_photos_trip_id", "trip_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(start=1, increment=1), primary_key=True)
    trip_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("trips.id", name="fk_trip_photos_trip_id", ondelete="CASCADE", onupdate="NO ACTION"),
        nullable=False,
    )
    storage_key: Mapped[str] = mapped_column(NVARCHAR(450))
    caption: Mapped[str | None] = mapped_column(NVARCHAR(240))
    created_at: Mapped[datetime] = mapped_column(DATETIME2(precision=3), server_default=text("SYSUTCDATETIME()"))

    trip: Mapped[Trip] = relationship(back_populates="photos")


class TripPlanItem(Base):
    __tablename__ = "trip_plan_items"
    __table_args__ = (
        CheckConstraint("LEN(LTRIM(title)) > 0", name="ck_trip_plan_items_title_nonblank"),
        Index("ix_trip_plan_items_trip_id_day_date", "trip_id", "day_date"),
        Index("ix_trip_plan_items_attraction_id", "attraction_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(start=1, increment=1), primary_key=True)
    trip_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("trips.id", name="fk_trip_plan_items_trip_id", ondelete="CASCADE", onupdate="NO ACTION"),
        nullable=False,
    )
    day_date: Mapped[date] = mapped_column(Date)
    starts_at: Mapped[time | None] = mapped_column(TIME(precision=0))
    title: Mapped[str] = mapped_column(NVARCHAR(160))
    notes: Mapped[str | None] = mapped_column(NVARCHAR(None))
    attraction_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("attractions.id", name="fk_trip_plan_items_attraction_id", ondelete="SET NULL", onupdate="NO ACTION"),
        nullable=True,
    )

    trip: Mapped[Trip] = relationship(back_populates="plan_items")
    attraction: Mapped[Attraction | None] = relationship(back_populates="plan_items")


class PackingItem(Base):
    __tablename__ = "packing_items"
    __table_args__ = (
        CheckConstraint("LEN(LTRIM(name)) > 0", name="ck_packing_items_name_nonblank"),
        Index("ix_packing_items_trip_id", "trip_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(start=1, increment=1), primary_key=True)
    trip_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("trips.id", name="fk_packing_items_trip_id", ondelete="CASCADE", onupdate="NO ACTION"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(NVARCHAR(120))
    is_ready: Mapped[bool] = mapped_column(BIT, server_default=text("0"))

    trip: Mapped[Trip] = relationship(back_populates="packing_items")


class ExpenseCategory(Base):
    __tablename__ = "expense_categories"
    __table_args__ = (
        UniqueConstraint("name", name="uq_expense_categories_name"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(start=1, increment=1), primary_key=True)
    name: Mapped[str] = mapped_column(NVARCHAR(80))

    expenses: Mapped[list[Expense]] = relationship(
        back_populates="category", passive_deletes="all"
    )


class Expense(Base):
    __tablename__ = "expenses"
    __table_args__ = (
        Index("ix_expenses_trip_id_category_id", "trip_id", "category_id"),
        Index("ix_expenses_category_id", "category_id"),
        CheckConstraint(
            "amount > 0",
            name="ck_expenses_amount",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(start=1, increment=1), primary_key=True)
    trip_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("trips.id", name="fk_expenses_trip_id", ondelete="CASCADE", onupdate="NO ACTION"),
        nullable=False,
    )
    category_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("expense_categories.id", name="fk_expenses_category_id", ondelete="NO ACTION", onupdate="NO ACTION"),
        nullable=False,
    )
    amount: Mapped[Decimal] = mapped_column(DECIMAL(12, 2))
    spent_on: Mapped[date] = mapped_column(Date)
    description: Mapped[str | None] = mapped_column(NVARCHAR(None))

    trip: Mapped[Trip] = relationship(back_populates="expenses")
    category: Mapped[ExpenseCategory] = relationship(back_populates="expenses")
