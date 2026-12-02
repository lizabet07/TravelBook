"""Add persistent authentication sessions."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mssql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "auth_sessions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id",
            sa.BigInteger(),
            sa.ForeignKey("users.id", name="fk_auth_sessions_user_id", ondelete="CASCADE", onupdate="NO ACTION"),
            nullable=False,
        ),
        sa.Column("refresh_hash", mssql.BINARY(32), nullable=False),
        sa.Column("expires_at", mssql.DATETIME2(precision=3), nullable=False),
        sa.Column("revoked_at", mssql.DATETIME2(precision=3), nullable=True),
    )
    op.create_index("ix_auth_sessions_user_id", "auth_sessions", ["user_id"])
    op.create_index("ix_auth_sessions_expires_at", "auth_sessions", ["expires_at"])


def downgrade() -> None:
    op.drop_table("auth_sessions")
