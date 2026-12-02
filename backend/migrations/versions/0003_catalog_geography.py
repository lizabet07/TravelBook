"""Store catalog geography, source identifiers and licensed thumbnails."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mssql

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

COORDINATE_CHECK = (
    "(latitude IS NULL AND longitude IS NULL) OR "
    "(latitude IS NOT NULL AND longitude IS NOT NULL "
    "AND latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180)"
)
TABLES = ("countries", "cities", "attractions")
SUBJECTS = (("country_id", "countries"), ("city_id", "cities"), ("attraction_id", "attractions"))


def upgrade() -> None:
    for table in TABLES:
        op.add_column(table, sa.Column("latitude", sa.DECIMAL(9, 6), nullable=True))
        op.add_column(table, sa.Column("longitude", sa.DECIMAL(9, 6), nullable=True))
        op.create_check_constraint(f"ck_{table}_coordinates", table, COORDINATE_CHECK)
    for table in ("countries", "cities"):
        op.add_column(table, sa.Column("description", mssql.NVARCHAR(), nullable=True))

    op.add_column("cities", sa.Column("geoname_id", sa.BigInteger(), nullable=True))
    op.add_column("attractions", sa.Column(
        "wikidata_qid", sa.String(24, collation="Latin1_General_100_BIN2"), nullable=True,
    ))
    op.create_index("ux_cities_geoname_id", "cities", ["geoname_id"], unique=True,
                    mssql_where=sa.text("geoname_id IS NOT NULL"))
    op.create_index("ux_attractions_wikidata_qid", "attractions", ["wikidata_qid"], unique=True,
                    mssql_where=sa.text("wikidata_qid IS NOT NULL"))

    op.create_table(
        "catalog_photos",
        sa.Column("id", sa.BigInteger(), sa.Identity(start=1, increment=1), primary_key=True),
        *(sa.Column(
            field, sa.BigInteger(),
            sa.ForeignKey(f"{table}.id", name=f"fk_catalog_photos_{field}", ondelete="CASCADE", onupdate="NO ACTION"),
            nullable=True,
        ) for field, table in SUBJECTS),
        sa.Column("commons_page_id", sa.BigInteger(), nullable=False),
        sa.Column("title", mssql.NVARCHAR(300), nullable=False),
        sa.Column("author", mssql.NVARCHAR(1024), nullable=False),
        sa.Column("credit", mssql.NVARCHAR(2048), nullable=True),
        sa.Column("license_code", sa.String(40), nullable=False),
        sa.Column("license_url", sa.String(240), nullable=False),
        sa.Column("source_url", sa.String(2048), nullable=False),
        sa.Column("original_sha1", sa.String(40), nullable=False),
        sa.Column("file_timestamp", sa.String(24), nullable=False),
        sa.Column("verified_at", sa.Date(), nullable=False),
        sa.Column("depiction", sa.String(24), nullable=True),
        sa.Column("media_type", sa.String(20), nullable=False),
        sa.Column("image_sha256", sa.String(64), nullable=False),
        sa.Column("image", mssql.VARBINARY(), nullable=False),
        sa.CheckConstraint(
            "(CASE WHEN country_id IS NULL THEN 0 ELSE 1 END + "
            "CASE WHEN city_id IS NULL THEN 0 ELSE 1 END + "
            "CASE WHEN attraction_id IS NULL THEN 0 ELSE 1 END) = 1",
            name="ck_catalog_photos_one_subject",
        ),
        sa.CheckConstraint("DATALENGTH(image) BETWEEN 1 AND 2097152", name="ck_catalog_photos_image_size"),
        sa.CheckConstraint("media_type IN ('image/jpeg', 'image/png', 'image/webp')",
                           name="ck_catalog_photos_media_type"),
    )
    for field, _ in SUBJECTS:
        op.create_index(f"ux_catalog_photos_{field}", "catalog_photos", [field], unique=True,
                        mssql_where=sa.text(f"{field} IS NOT NULL"))


def downgrade() -> None:
    op.drop_table("catalog_photos")
    op.drop_index("ux_attractions_wikidata_qid", table_name="attractions")
    op.drop_index("ux_cities_geoname_id", table_name="cities")
    op.drop_column("attractions", "wikidata_qid")
    op.drop_column("cities", "geoname_id")
    for table in ("countries", "cities"):
        op.drop_column(table, "description")
    for table in TABLES:
        op.drop_constraint(f"ck_{table}_coordinates", table, type_="check")
        op.drop_column(table, "longitude")
        op.drop_column(table, "latitude")
