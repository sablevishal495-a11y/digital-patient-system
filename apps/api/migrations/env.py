"""Migrations run as dprs_owner, never as the role the running app uses."""

import os

from alembic import context
from sqlalchemy import create_engine

from app.core.db import Base
from app.modules import models  # noqa: F401  (registers every table)

target_metadata = Base.metadata


def run() -> None:
    engine = create_engine(os.environ["DATABASE_OWNER_URL"], hide_parameters=True)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    raise SystemExit("Offline migrations are not supported.")
run()
