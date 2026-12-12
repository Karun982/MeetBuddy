"""Shared test helpers for creating users and Bearer JWTs directly in SQLite."""

from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.main import app
from app.modules.authentication.models import User
from app.modules.authentication.security import create_access_token, hash_password


def create_user_and_token(
    db: Session,
    *,
    email: str,
    full_name: str = "Test User",
    password: str = "StrongPassword123!",
) -> tuple[str, str]:
    """Create (or reuse) a test `User` in `db` and return `(access_token, user_id)`."""
    user = db.query(User).filter(User.email == email).first()
    if user is None:
        user = User(
            full_name=full_name,
            email=email,
            hashed_password=hash_password(password),
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    token, _expires_in = create_access_token(user.id)
    return token, user.id


def auth_headers_for_user(
    email: str,
    full_name: str = "Test User",
    password: str = "StrongPassword123!",
) -> dict[str, str]:
    """Return Bearer headers for a DB-created user using the active `get_db` override."""
    db_gen = app.dependency_overrides[get_db]()
    db = next(db_gen)
    try:
        token, _ = create_user_and_token(
            db, email=email, full_name=full_name, password=password
        )
        return {"Authorization": f"Bearer {token}"}
    finally:
        try:
            next(db_gen)
        except StopIteration:
            pass
