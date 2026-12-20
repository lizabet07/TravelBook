"""Use portable user checks and reject blank trip labels."""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

LABELS = (
    ("trips", "title", "ck_trips_title_nonblank"),
    ("trip_plan_items", "title", "ck_trip_plan_items_title_nonblank"),
    ("packing_items", "name", "ck_packing_items_name_nonblank"),
)


def upgrade():
    for table, field, name in LABELS:
        op.create_check_constraint(name, table, f"LEN(LTRIM({field})) > 0")
    op.drop_constraint("ck_users_email_normalized", "users", type_="check")
    op.drop_constraint("ck_users_role", "users", type_="check")
    # T-SQL needs COLLATE DATABASE_DEFAULT to remove the explicit binary collation.
    op.execute("ALTER TABLE users ALTER COLUMN role varchar(10) COLLATE DATABASE_DEFAULT NOT NULL")
    op.create_check_constraint(
        "ck_users_email_normalized", "users",
        "CONVERT(varbinary(508), email) = CONVERT(varbinary(508), LOWER(email))",
    )
    op.create_check_constraint(
        "ck_users_role", "users", "CONVERT(varbinary(10), role) IN (0x75736572, 0x61646D696E)",
    )
    op.execute(
        "CREATE PROCEDURE dbo.register_travelbook_user "
        "@email nvarchar(254), @display_name nvarchar(80), @password_hash varchar(255) AS "
        "BEGIN SET NOCOUNT ON; "
        "INSERT INTO dbo.users (email, display_name, password_hash) OUTPUT INSERTED.id "
        "VALUES (@email, @display_name, @password_hash); END"
    )


def downgrade():
    op.execute("DROP PROCEDURE IF EXISTS dbo.register_travelbook_user")
    op.drop_constraint("ck_users_email_normalized", "users", type_="check")
    op.drop_constraint("ck_users_role", "users", type_="check")
    op.alter_column("users", "role", existing_type=sa.String(10),
                    type_=sa.String(10, collation="Latin1_General_100_BIN2"), existing_nullable=False)
    op.create_check_constraint(
        "ck_users_email_normalized", "users",
        "email COLLATE Latin1_General_100_BIN2 = LOWER(email) COLLATE Latin1_General_100_BIN2",
    )
    op.create_check_constraint("ck_users_role", "users", "role IN ('user', 'admin') AND DATALENGTH(role) IN (4, 5)")
    for table, _, name in reversed(LABELS):
        op.drop_constraint(name, table, type_="check")
