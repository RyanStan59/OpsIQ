import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.api.auth_dependencies import current_user
from app.core.config import Settings
from app.main import create_app
from app.models import Department, Role, User
from app.schemas.auth import CurrentUser


@pytest.fixture
def anonymous_client():
    settings = Settings(_env_file=None, app_env="test", postgres_password="test-only")
    with TestClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture
def client(anonymous_client):
    # Existing API unit tests isolate ticket behavior. Security tests use anonymous_client.
    anonymous_client.app.dependency_overrides[current_user] = lambda: CurrentUser(
        id=uuid4(), full_name="Test Operator"
    )
    return anonymous_client


@pytest.fixture
def actor(db):
    role = Role(name=f"Operator role {uuid4()}")
    department = Department(name=f"Operator department {uuid4()}")
    db.add_all([role, department])
    db.flush()
    user = User(
        full_name="Demo Operator",
        email=f"{uuid4()}@example.test",
        role_id=role.id,
        department_id=department.id,
    )
    db.add(user)
    db.flush()
    return user


@pytest.fixture
def database_engine():
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to a migrated, disposable PostgreSQL database")
    if not url.startswith("postgresql"):
        pytest.fail("Database integration requires PostgreSQL; SQLite is not supported.")
    engine = create_engine(url, connect_args={"options": "-c timezone=UTC"})
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def db(database_engine):
    with database_engine.connect() as connection, connection.begin() as transaction:
        with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
            yield session
        transaction.rollback()
