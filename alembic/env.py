import os
import sys
from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool

from alembic import context

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from src.core.config import get_settings
from src.db.database import Base

# Import all models so Alembic can detect them
from src.models import (
    approval,
    compoff,
    country,
    employee,
    file_upload,
    grade,
    leave,
    legal_employers,
    location,
    project,
    punch,
    rbac,
    roster,
    shift,
    group_term_insurance,
    delegation,
    notification,
)

settings = get_settings()

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def get_url():
    return settings.database_url


def run_migrations_offline() -> None:
    url = get_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """
    Run migrations using sync database engine.

    NOTE: This is the ONLY place in the application where sync database
    access is allowed. Alembic requires a synchronous engine for migrations.
    All other database operations in the application use AsyncSession.
    """
    configuration = config.get_section(config.config_ini_section)
    configuration["sqlalchemy.url"] = get_url()
    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
