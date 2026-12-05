import os
import sys
from unittest.mock import patch, AsyncMock
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

# Ensure test secrets and db paths exist before config is imported
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("JWT_SECRET_KEY", "super-secret-test-jwt-key-32-chars-long!")
test_database_url = os.environ.get("TEST_DATABASE_URL", "sqlite:///./test.db")
os.environ["DATABASE_URL"] = test_database_url

from app.main import app
from app.db.database import Base, get_db
from app.core.config import settings

TEST_DATABASE_URL = os.environ["DATABASE_URL"]

# Connect args needed for SQLite threaded tests
connect_args = {"check_same_thread": False} if TEST_DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(TEST_DATABASE_URL, connect_args=connect_args, future=True)
TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(autouse=True)
def disable_scheduler_and_rate_limits():
    """
    Prevents background APScheduler threads from spawning during test execution,
    and bypasses Redis rate limiting so repetitive test authentication calls never return 429.
    """
    with patch("app.main.start_scheduler"), \
         patch("app.main.stop_scheduler"), \
         patch("app.monitoring.scheduler.start_scheduler"), \
         patch("app.monitoring.scheduler.stop_scheduler"), \
         patch("app.api.routes.auth.check_rate_limit", new_callable=AsyncMock), \
         patch("app.cache.rate_limiter.check_rate_limit", new_callable=AsyncMock):
        yield


@pytest.fixture(scope="function")
def db_session():
    """
    Creates all tables fresh before each test, drops them after.
    Ensures complete test isolation — no leftover data between tests.
    """
    Base.metadata.create_all(bind=engine)
    session = TestSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def client(db_session):
    """
    FastAPI TestClient with the DB dependency overridden to use
    the test session instead of the real database.
    """
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def registered_user(client):
    """Registers a test user and returns their credentials."""
    payload = {"name": "Test User", "email": "testuser@example.com", "password": "testpass123"}
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 201
    return payload


@pytest.fixture
def auth_token(client, registered_user):
    """Logs in the registered test user and returns a valid JWT."""
    response = client.post(
        "/api/auth/login",
        json={"email": registered_user["email"], "password": registered_user["password"]},
    )
    assert response.status_code == 200
    return response.json()["access_token"]


@pytest.fixture
def auth_headers(auth_token):
    return {"Authorization": f"Bearer {auth_token}"}
