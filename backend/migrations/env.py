from alembic import context
from sqlalchemy import text

from app import models
from app.db import acquire_schema_lock, get_engine


if context.is_offline_mode():
    raise RuntimeError("TravelBook migrations require a live connection for database checks.")

with get_engine().begin() as connection:
    database, default_schema, can_view_metadata = connection.execute(
        text("SELECT DB_NAME(), SCHEMA_NAME(), HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'VIEW DEFINITION')")
    ).one()
    if database != "TravelBook" or default_schema != "dbo" or can_view_metadata != 1:
        raise RuntimeError(
            "Migration requires the TravelBook database, default schema dbo, and database VIEW DEFINITION."
        )

    acquire_schema_lock(connection)

    version_table_exists = connection.execute(
        text("SELECT OBJECT_ID(N'dbo.alembic_version', N'U')")
    ).scalar_one() is not None
    if not version_table_exists:
        existing_table = connection.execute(
            text("SELECT TOP (1) name FROM sys.tables WHERE is_ms_shipped = 0")
        ).scalar_one_or_none()
        if existing_table is not None:
            raise RuntimeError("Initial migration requires a database without user tables.")

    context.configure(
        connection=connection,
        target_metadata=models.Base.metadata,
        transactional_ddl=True,
    )
    with context.begin_transaction():
        context.run_migrations()
