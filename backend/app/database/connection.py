"""
Centralized SQLite + SQLAlchemy engine and session management.

Why this file exists:
- Keeps database engine creation and session lifecycle in one place so business
  modules never open raw database connections directly.
- Enforces SQLite foreign keys (`PRAGMA foreign_keys=ON`) on every connection,
  because SQLite disables foreign-key checks by default.
"""

from collections.abc import Generator
from typing import Any

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

# SQLite requires `check_same_thread=False` when used with FastAPI because
# FastAPI can serve requests across worker threads in a threadpool.
connect_args: dict[str, Any] = (
    {"check_same_thread": False}
    if settings.DATABASE_URL.startswith("sqlite")
    else {}
)

# SQLAlchemy Engine manages the connection pool to the SQLite database file.
engine = create_engine(
    settings.DATABASE_URL,
    connect_args=connect_args,
    echo=settings.DEBUG,  # Prints SQL statements in development for easier debugging
)


@event.listens_for(engine, "connect")
def enable_sqlite_foreign_keys(dbapi_connection: Any, _connection_record: Any) -> None:
    """
    Configure SQLite pragmas on every new connection:
    - `foreign_keys=ON`: enforce relational integrity across all tables
    - `busy_timeout=5000`: wait up to 5s under concurrent FastAPI requests
    - `journal_mode=WAL` + `synchronous=NORMAL`: improve concurrent read/write throughput
    """
    if settings.DATABASE_URL.startswith("sqlite"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
        if ":memory:" not in settings.DATABASE_URL:
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.close()


# SessionLocal is a factory that creates an isolated database session per HTTP request.
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


def get_db() -> Generator[Session, None, None]:
    """
    FastAPI dependency that yields a database session for a single request
    and guarantees the session is always closed when the request finishes.

    Example usage in future phases:
        @router.get("/meetings")
        def list_meetings(db: Session = Depends(get_db)):
            ...
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
