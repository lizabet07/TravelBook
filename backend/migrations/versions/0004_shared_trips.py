"""Add trip collaboration while preserving existing owners and trips."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mssql

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("trips", sa.Column("row_version", mssql.ROWVERSION(), nullable=False))
    op.create_table(
        "trip_members",
        sa.Column("trip_id", sa.BigInteger(), sa.ForeignKey(
            "trips.id", name="fk_trip_members_trip_id", ondelete="CASCADE",
        ), primary_key=True),
        sa.Column("user_id", sa.BigInteger(), sa.ForeignKey(
            "users.id", name="fk_trip_members_user_id", ondelete="NO ACTION",
        ), primary_key=True),
        sa.Column("role", sa.String(6, collation="Latin1_General_100_BIN2"), nullable=False),
        sa.Column("joined_at", mssql.DATETIME2(precision=3), nullable=False, server_default=sa.text("SYSUTCDATETIME()")),
        sa.CheckConstraint("role IN ('editor', 'viewer') AND DATALENGTH(role) = 6", name="ck_trip_members_role"),
    )
    op.create_index("ix_trip_members_user_trip", "trip_members", ["user_id", "trip_id"])
    op.create_table(
        "trip_invitations",
        sa.Column("id", sa.BigInteger(), sa.Identity(start=1, increment=1), primary_key=True),
        sa.Column("trip_id", sa.BigInteger(), sa.ForeignKey(
            "trips.id", name="fk_trip_invitations_trip_id", ondelete="CASCADE",
        ), nullable=False),
        sa.Column("created_by", sa.BigInteger(), sa.ForeignKey(
            "users.id", name="fk_trip_invitations_created_by", ondelete="NO ACTION",
        ), nullable=False),
        sa.Column("recipient_user_id", sa.BigInteger(), sa.ForeignKey(
            "users.id", name="fk_trip_invitations_recipient", ondelete="NO ACTION",
        ), nullable=True),
        sa.Column("accepted_by", sa.BigInteger(), sa.ForeignKey(
            "users.id", name="fk_trip_invitations_accepted_by", ondelete="NO ACTION",
        ), nullable=True),
        sa.Column("role", sa.String(6, collation="Latin1_General_100_BIN2"), nullable=False),
        sa.Column("token_hash", mssql.BINARY(32), nullable=False),
        sa.Column("created_at", mssql.DATETIME2(precision=3), nullable=False),
        sa.Column("expires_at", mssql.DATETIME2(precision=3), nullable=False),
        sa.Column("accepted_at", mssql.DATETIME2(precision=3), nullable=True),
        sa.Column("revoked_at", mssql.DATETIME2(precision=3), nullable=True),
        sa.UniqueConstraint("token_hash", name="uq_trip_invitations_token_hash"),
        sa.CheckConstraint("role IN ('editor', 'viewer') AND DATALENGTH(role) = 6", name="ck_trip_invitations_role"),
        sa.CheckConstraint("role = 'viewer' OR recipient_user_id IS NOT NULL", name="ck_trip_invitations_target"),
        sa.CheckConstraint(
            "(accepted_at IS NULL AND accepted_by IS NULL) OR "
            "(accepted_at IS NOT NULL AND accepted_by IS NOT NULL AND revoked_at IS NULL "
            "AND (recipient_user_id IS NULL OR accepted_by = recipient_user_id))",
            name="ck_trip_invitations_acceptance",
        ),
        sa.CheckConstraint("expires_at > created_at", name="ck_trip_invitations_expiry"),
    )
    op.create_index("ix_trip_invitations_trip_expiry", "trip_invitations", ["trip_id", "expires_at"])


def downgrade() -> None:
    op.drop_table("trip_invitations")
    op.drop_table("trip_members")
    op.drop_column("trips", "row_version")
