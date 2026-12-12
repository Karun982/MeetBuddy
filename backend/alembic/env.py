"""
Alembic migration environment for MeetBuddy.

Why this file is customized:
1. Reads `DATABASE_URL` directly from `app.core.config.settings` so migrations
   always target the exact same database configured for FastAPI.
2. Connects `target_metadata` to `app.database.base.Base.metadata` so Alembic
   can auto-detect new tables and columns as we add models in Phases 2–11.
3. Enables `render_as_batch=True` for SQLite compatibility when altering columns.
"""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.core.config import settings
from app.database.base import Base

# Import ORM model modules so Alembic sees all tables registered on Base.metadata
from app.modules.action_items import models as action_items_models  # noqa: F401
from app.modules.authentication import models as auth_models  # noqa: F401
from app.modules.intelligence import models as intelligence_models  # noqa: F401
from app.modules.meetings import models as meetings_models  # noqa: F401
from app.modules.notepad import models as notepad_models  # noqa: F401
from app.modules.notifications import models as notifications_models  # noqa: F401
from app.modules.transcription import models as transcription_models  # noqa: F401

# Alembic Config object providing access to values in `alembic.ini`
config = context.config

# Override the URL from `alembic.ini` with MeetBuddy's centralized Settings value
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)

# Configure Python logging from `alembic.ini`
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Link Alembic to our shared SQLAlchemy Declarative Base metadata
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode (generates SQL without opening a DB connection)."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=settings.DATABASE_URL.startswith("sqlite"),
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode using an active SQLAlchemy Engine connection."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=settings.DATABASE_URL.startswith("sqlite"),
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
