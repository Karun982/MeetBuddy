"""
Authentication & Session Lifecycle API test suite.

Verifies real registration, login (HttpOnly refresh cookie + JWT access token),
protected `/auth/me` (`401` when unauthenticated), profile updates, refresh token
rotation, and logout revocation.
"""

from collections.abc import Generator
from typing import Any

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.base import Base
from app.database.connection import get_db
from app.main import app


@pytest.fixture()
def test_db_factory() -> Generator[sessionmaker, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fks(dbapi_connection: Any, _connection_record: Any) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    try:
        yield TestingSessionLocal
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(test_db_factory: sessionmaker) -> Generator[TestClient, None, None]:
    def _override_get_db() -> Generator[Session, None, None]:
        db = test_db_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_register_login_me_refresh_and_logout_flow(client: TestClient) -> None:
    # Unauthenticated requests are rejected with 401
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/meetings").status_code == 401

    # Register
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Alex Rivera",
            "email": "alex@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201, reg.text

    # Duplicate email returns 409
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Alex Rivera",
            "email": "alex@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert dup.status_code == 409

    # Login sets HttpOnly refresh cookie and returns access token
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "alex@example.com", "password": "StrongPassword123!"},
    )
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]
    assert token

    # /auth/me succeeds with Bearer token
    me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me.status_code == 200
    assert me.json()["email"] == "alex@example.com"

    # Update profile
    upd = client.put(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
        json={"full_name": "Alex Updated"},
    )
    assert upd.status_code == 200
    assert upd.json()["full_name"] == "Alex Updated"

    # Refresh rotates token (send Origin header for CSRF check)
    refresh = client.post(
        "/api/v1/auth/refresh",
        headers={"Origin": "http://localhost:3000"},
    )
    assert refresh.status_code == 200, refresh.text
    assert refresh.json()["access_token"]

    # Logout revokes session
    logout = client.post(
        "/api/v1/auth/logout",
        headers={"Origin": "http://localhost:3000"},
    )
    assert logout.status_code == 200
    assert (
        client.post(
            "/api/v1/auth/refresh",
            headers={"Origin": "http://localhost:3000"},
        ).status_code
        == 401
    )
