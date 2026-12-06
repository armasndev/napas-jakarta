"""Alembic environment: connects with POSTGRES_DSN, the same variable the app uses."""

import os
import time

from alembic import context
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

# Concurrent deploys (api and ingestion) must not race on alembic_version.
LOCK_ID = 727_001


def database_url() -> str:
    dsn = os.getenv("POSTGRES_DSN", "").strip()
    if not dsn:
        raise RuntimeError("POSTGRES_DSN is required to run migrations")
    for prefix in ("postgresql://", "postgres://"):
        if dsn.startswith(prefix):
            return "postgresql+psycopg://" + dsn[len(prefix) :]
    return dsn


def connect_with_retry(attempts: int = 3):
    """Connect, retrying while a slept database wakes up (see app.db.connect)."""
    engine = create_engine(database_url(), connect_args={"connect_timeout": 5})
    for attempt in range(attempts):
        try:
            return engine.connect()
        except OperationalError:
            if attempt == attempts - 1:
                raise
            time.sleep(2**attempt)
    raise ValueError("attempts must be at least 1")


with connect_with_retry() as connection:
    connection.execute(text("SELECT pg_advisory_lock(:id)"), {"id": LOCK_ID})
    context.configure(connection=connection, target_metadata=None)
    with context.begin_transaction():
        context.run_migrations()
    connection.commit()
