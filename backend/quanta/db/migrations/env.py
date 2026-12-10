"""Alembic environment: runs revisions against the application's database.

Start-up (`quanta.db.migrations.upgrade`) passes its own locked connection in
`config.attributes["connection"]`. The command line passes none, so this opens one on the
application engine (DATABASE_URL), under the same lock.
"""

from alembic import context
from sqlmodel import SQLModel

from quanta.db import migrations

target_metadata = SQLModel.metadata


def run(connection) -> None:
    context.configure(
        connection=connection, target_metadata=target_metadata, **migrations.CONTEXT_OPTIONS
    )
    # A connection already in a transaction is the caller's: Alembic commits nothing.
    with context.begin_transaction():
        context.run_migrations()


def run_offline() -> None:
    """`--sql`: print the SQL instead of running it. Batch operations need a live SQLite."""
    from quanta.db.session import url

    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        **migrations.CONTEXT_OPTIONS,
    )
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    run_offline()
elif (connection := context.config.attributes.get("connection")) is not None:
    run(connection)
else:
    from quanta.db.session import engine

    with migrations.locked(engine) as connection:
        run(connection)
