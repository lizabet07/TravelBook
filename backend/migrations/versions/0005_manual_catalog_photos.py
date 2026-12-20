"""Support manual attraction photos and preserve editorial overrides."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mssql

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

COMMONS_COLUMNS = (
    ("commons_page_id", sa.BigInteger()),
    ("original_sha1", sa.String(40)),
    ("file_timestamp", sa.String(24)),
)


def upgrade():
    op.add_column(
        "attractions",
        sa.Column("catalog_photo_override", mssql.BIT(), nullable=False, server_default=sa.text("0")),
    )
    for column, sql_type in COMMONS_COLUMNS:
        op.alter_column("catalog_photos", column, existing_type=sql_type, nullable=True)
    op.create_check_constraint(
        "ck_catalog_photos_provenance", "catalog_photos",
        "(commons_page_id IS NOT NULL AND original_sha1 IS NOT NULL AND file_timestamp IS NOT NULL) "
        "OR (attraction_id IS NOT NULL AND commons_page_id IS NULL "
        "AND original_sha1 IS NULL AND file_timestamp IS NULL)",
    )


def downgrade():
    bind = op.get_bind()
    if bind.scalar(sa.text(
        "SELECT TOP (1) 1 FROM attractions WHERE catalog_photo_override = 1 "
        "UNION ALL SELECT TOP (1) 1 FROM catalog_photos WHERE commons_page_id IS NULL"
    )):
        raise RuntimeError("Cannot downgrade while manual catalog photos or deletion overrides exist.")
    op.drop_constraint("ck_catalog_photos_provenance", "catalog_photos", type_="check")
    for column, sql_type in COMMONS_COLUMNS:
        op.alter_column("catalog_photos", column, existing_type=sql_type, nullable=False)
    op.drop_column("attractions", "catalog_photo_override", mssql_drop_default=True)
