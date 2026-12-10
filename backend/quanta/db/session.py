"""Engine and session lifecycle; SQLModel tables are registered by models."""

import os

from sqlalchemy.engine import Engine
from sqlmodel import Session, create_engine

from quanta.core.config import STORAGE
from quanta.db import migrations, models  # noqa: F401

url = os.getenv("DATABASE_URL", f"sqlite:///{STORAGE}/quanta.db")
engine = create_engine(
    url,
    connect_args={"check_same_thread": False} if url.startswith("sqlite") else {},
    pool_pre_ping=True,
)


def get_session():
    with Session(engine) as session:
        yield session


def initialize(bind: Engine | None = None) -> str:
    """Bring the schema to the newest migration (docs/DATABASE_MIGRATIONS.md).

    Returns what was done: created, adopted (a database made before migrations),
    upgraded or current.
    """
    return migrations.upgrade(bind if bind is not None else engine)
