"""Initial TravelBook schema

Revision ID: 0001
Revises: None
Create Date: 2026-12-01 22:21:25.883348

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mssql

# revision identifiers, used by Alembic.
revision: str = '0001'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    existing_table = op.get_bind().execute(
        sa.text(
            "SELECT TOP (1) object_id FROM sys.tables "
            "WHERE is_ms_shipped = 0 "
            "AND object_id <> COALESCE(OBJECT_ID(N'dbo.alembic_version', N'U'), -1)"
        )
    ).scalar_one_or_none()
    if existing_table is not None:
        raise RuntimeError("Initial migration requires a database without user tables.")

    op.create_table(
        'countries',
        sa.Column('id', sa.BigInteger(), sa.Identity(always=False, start=1, increment=1), nullable=False),
        sa.Column('code', sa.String(length=2, collation='Latin1_General_100_BIN2'), nullable=False),
        sa.Column('name', sa.NVARCHAR(length=120), nullable=False),
        sa.CheckConstraint("DATALENGTH(code) = 2 AND code LIKE '[A-Z][A-Z]'", name='ck_countries_code'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('code', name='uq_countries_code'),
    )
    op.create_table(
        'expense_categories',
        sa.Column('id', sa.BigInteger(), sa.Identity(always=False, start=1, increment=1), nullable=False),
        sa.Column('name', sa.NVARCHAR(length=80), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name', name='uq_expense_categories_name'),
    )
    op.create_table(
        'users',
        sa.Column('id', sa.BigInteger(), sa.Identity(always=False, start=1, increment=1), nullable=False),
        sa.Column('email', sa.NVARCHAR(length=254), nullable=False),
        sa.Column('password_hash', sa.String(length=255), nullable=False),
        sa.Column('display_name', sa.NVARCHAR(length=80), nullable=False),
        sa.Column('role', sa.String(length=10, collation='Latin1_General_100_BIN2'), server_default=sa.text("'user'"), nullable=False),
        sa.Column('created_at', mssql.DATETIME2(precision=3), server_default=sa.text('SYSUTCDATETIME()'), nullable=False),
        sa.CheckConstraint("role IN ('user', 'admin') AND DATALENGTH(role) IN (4, 5)", name='ck_users_role'),
        sa.CheckConstraint('email COLLATE Latin1_General_100_BIN2 = LOWER(email) COLLATE Latin1_General_100_BIN2', name='ck_users_email_normalized'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('email', name='uq_users_email'),
    )
    op.create_table(
        'cities',
        sa.Column('id', sa.BigInteger(), sa.Identity(always=False, start=1, increment=1), nullable=False),
        sa.Column('country_id', sa.BigInteger(), nullable=False),
        sa.Column('name', sa.NVARCHAR(length=120), nullable=False),
        sa.Column('region', sa.NVARCHAR(length=120), server_default=sa.text("N''"), nullable=False),
        sa.ForeignKeyConstraint(['country_id'], ['countries.id'], name='fk_cities_country_id', onupdate='NO ACTION', ondelete='NO ACTION'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('country_id', 'region', 'name', name='uq_cities_country_id_region_name'),
    )
    op.create_table(
        'trips',
        sa.Column('id', sa.BigInteger(), sa.Identity(always=False, start=1, increment=1), nullable=False),
        sa.Column('user_id', sa.BigInteger(), nullable=False),
        sa.Column('title', sa.NVARCHAR(length=160), nullable=False),
        sa.Column('description', sa.NVARCHAR(), nullable=True),
        sa.Column('status', sa.String(length=12, collation='Latin1_General_100_BIN2'), nullable=False),
        sa.Column('start_date', sa.Date(), nullable=True),
        sa.Column('end_date', sa.Date(), nullable=True),
        sa.Column('budget', sa.DECIMAL(precision=12, scale=2), nullable=True),
        sa.Column('currency', sa.String(length=3, collation='Latin1_General_100_BIN2'), nullable=False),
        sa.Column('created_at', mssql.DATETIME2(precision=3), server_default=sa.text('SYSUTCDATETIME()'), nullable=False),
        sa.Column('updated_at', mssql.DATETIME2(precision=3), server_default=sa.text('SYSUTCDATETIME()'), nullable=False),
        sa.CheckConstraint("(status = 'wishlist' AND start_date IS NULL AND end_date IS NULL) OR (start_date IS NOT NULL AND end_date IS NOT NULL AND end_date >= start_date)", name='ck_trips_dates'),
        sa.CheckConstraint("DATALENGTH(currency) = 3 AND currency LIKE '[A-Z][A-Z][A-Z]'", name='ck_trips_currency'),
        sa.CheckConstraint("status IN ('wishlist', 'planned', 'visited') AND DATALENGTH(status) = 7 + CASE WHEN status = 'wishlist' THEN 1 ELSE 0 END", name='ck_trips_status'),
        sa.CheckConstraint('budget >= 0', name='ck_trips_budget'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], name='fk_trips_user_id', onupdate='NO ACTION', ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_trips_user_id_status', 'trips', ['user_id', 'status'], unique=False)
    op.create_table(
        'attractions',
        sa.Column('id', sa.BigInteger(), sa.Identity(always=False, start=1, increment=1), nullable=False),
        sa.Column('city_id', sa.BigInteger(), nullable=False),
        sa.Column('name', sa.NVARCHAR(length=160), nullable=False),
        sa.Column('description', sa.NVARCHAR(), nullable=True),
        sa.Column('address', sa.NVARCHAR(length=240), nullable=True),
        sa.ForeignKeyConstraint(['city_id'], ['cities.id'], name='fk_attractions_city_id', onupdate='NO ACTION', ondelete='NO ACTION'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_attractions_city_id', 'attractions', ['city_id'], unique=False)
    op.create_table(
        'expenses',
        sa.Column('id', sa.BigInteger(), sa.Identity(always=False, start=1, increment=1), nullable=False),
        sa.Column('trip_id', sa.BigInteger(), nullable=False),
        sa.Column('category_id', sa.BigInteger(), nullable=False),
        sa.Column('amount', sa.DECIMAL(precision=12, scale=2), nullable=False),
        sa.Column('spent_on', sa.Date(), nullable=False),
        sa.Column('description', sa.NVARCHAR(), nullable=True),
        sa.CheckConstraint('amount > 0', name='ck_expenses_amount'),
        sa.ForeignKeyConstraint(['category_id'], ['expense_categories.id'], name='fk_expenses_category_id', onupdate='NO ACTION', ondelete='NO ACTION'),
        sa.ForeignKeyConstraint(['trip_id'], ['trips.id'], name='fk_expenses_trip_id', onupdate='NO ACTION', ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_expenses_category_id', 'expenses', ['category_id'], unique=False)
    op.create_index('ix_expenses_trip_id_category_id', 'expenses', ['trip_id', 'category_id'], unique=False)
    op.create_table(
        'packing_items',
        sa.Column('id', sa.BigInteger(), sa.Identity(always=False, start=1, increment=1), nullable=False),
        sa.Column('trip_id', sa.BigInteger(), nullable=False),
        sa.Column('name', sa.NVARCHAR(length=120), nullable=False),
        sa.Column('is_ready', mssql.BIT(), server_default=sa.text('0'), nullable=False),
        sa.ForeignKeyConstraint(['trip_id'], ['trips.id'], name='fk_packing_items_trip_id', onupdate='NO ACTION', ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_packing_items_trip_id', 'packing_items', ['trip_id'], unique=False)
    op.create_table(
        'trip_cities',
        sa.Column('trip_id', sa.BigInteger(), nullable=False),
        sa.Column('city_id', sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(['city_id'], ['cities.id'], name='fk_trip_cities_city_id', onupdate='NO ACTION', ondelete='NO ACTION'),
        sa.ForeignKeyConstraint(['trip_id'], ['trips.id'], name='fk_trip_cities_trip_id', onupdate='NO ACTION', ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('trip_id', 'city_id'),
    )
    op.create_index('ix_trip_cities_city_id', 'trip_cities', ['city_id'], unique=False)
    op.create_table(
        'trip_photos',
        sa.Column('id', sa.BigInteger(), sa.Identity(always=False, start=1, increment=1), nullable=False),
        sa.Column('trip_id', sa.BigInteger(), nullable=False),
        sa.Column('storage_key', sa.NVARCHAR(length=450), nullable=False),
        sa.Column('caption', sa.NVARCHAR(length=240), nullable=True),
        sa.Column('created_at', mssql.DATETIME2(precision=3), server_default=sa.text('SYSUTCDATETIME()'), nullable=False),
        sa.ForeignKeyConstraint(['trip_id'], ['trips.id'], name='fk_trip_photos_trip_id', onupdate='NO ACTION', ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('storage_key', name='uq_trip_photos_storage_key'),
    )
    op.create_index('ix_trip_photos_trip_id', 'trip_photos', ['trip_id'], unique=False)
    op.create_table(
        'favorites',
        sa.Column('user_id', sa.BigInteger(), nullable=False),
        sa.Column('attraction_id', sa.BigInteger(), nullable=False),
        sa.Column('created_at', mssql.DATETIME2(precision=3), server_default=sa.text('SYSUTCDATETIME()'), nullable=False),
        sa.ForeignKeyConstraint(['attraction_id'], ['attractions.id'], name='fk_favorites_attraction_id', onupdate='NO ACTION', ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], name='fk_favorites_user_id', onupdate='NO ACTION', ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('user_id', 'attraction_id'),
    )
    op.create_index('ix_favorites_attraction_id', 'favorites', ['attraction_id'], unique=False)
    op.create_table(
        'reviews',
        sa.Column('id', sa.BigInteger(), sa.Identity(always=False, start=1, increment=1), nullable=False),
        sa.Column('user_id', sa.BigInteger(), nullable=False),
        sa.Column('attraction_id', sa.BigInteger(), nullable=False),
        sa.Column('rating', sa.SmallInteger(), nullable=False),
        sa.Column('comment', sa.NVARCHAR(), nullable=True),
        sa.Column('created_at', mssql.DATETIME2(precision=3), server_default=sa.text('SYSUTCDATETIME()'), nullable=False),
        sa.Column('updated_at', mssql.DATETIME2(precision=3), server_default=sa.text('SYSUTCDATETIME()'), nullable=False),
        sa.CheckConstraint('rating BETWEEN 1 AND 5', name='ck_reviews_rating'),
        sa.ForeignKeyConstraint(['attraction_id'], ['attractions.id'], name='fk_reviews_attraction_id', onupdate='NO ACTION', ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], name='fk_reviews_user_id', onupdate='NO ACTION', ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'attraction_id', name='uq_reviews_user_id_attraction_id'),
    )
    op.create_index('ix_reviews_attraction_id', 'reviews', ['attraction_id'], unique=False)
    op.create_table(
        'trip_plan_items',
        sa.Column('id', sa.BigInteger(), sa.Identity(always=False, start=1, increment=1), nullable=False),
        sa.Column('trip_id', sa.BigInteger(), nullable=False),
        sa.Column('day_date', sa.Date(), nullable=False),
        sa.Column('starts_at', mssql.TIME(precision=0), nullable=True),
        sa.Column('title', sa.NVARCHAR(length=160), nullable=False),
        sa.Column('notes', sa.NVARCHAR(), nullable=True),
        sa.Column('attraction_id', sa.BigInteger(), nullable=True),
        sa.ForeignKeyConstraint(['attraction_id'], ['attractions.id'], name='fk_trip_plan_items_attraction_id', onupdate='NO ACTION', ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['trip_id'], ['trips.id'], name='fk_trip_plan_items_trip_id', onupdate='NO ACTION', ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_trip_plan_items_attraction_id', 'trip_plan_items', ['attraction_id'], unique=False)
    op.create_index('ix_trip_plan_items_trip_id_day_date', 'trip_plan_items', ['trip_id', 'day_date'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('ix_trip_plan_items_trip_id_day_date', table_name='trip_plan_items')
    op.drop_index('ix_trip_plan_items_attraction_id', table_name='trip_plan_items')
    op.drop_table('trip_plan_items')
    op.drop_index('ix_reviews_attraction_id', table_name='reviews')
    op.drop_table('reviews')
    op.drop_index('ix_favorites_attraction_id', table_name='favorites')
    op.drop_table('favorites')
    op.drop_index('ix_trip_photos_trip_id', table_name='trip_photos')
    op.drop_table('trip_photos')
    op.drop_index('ix_trip_cities_city_id', table_name='trip_cities')
    op.drop_table('trip_cities')
    op.drop_index('ix_packing_items_trip_id', table_name='packing_items')
    op.drop_table('packing_items')
    op.drop_index('ix_expenses_trip_id_category_id', table_name='expenses')
    op.drop_index('ix_expenses_category_id', table_name='expenses')
    op.drop_table('expenses')
    op.drop_index('ix_attractions_city_id', table_name='attractions')
    op.drop_table('attractions')
    op.drop_index('ix_trips_user_id_status', table_name='trips')
    op.drop_table('trips')
    op.drop_table('cities')
    op.drop_table('users')
    op.drop_table('expense_categories')
    op.drop_table('countries')
