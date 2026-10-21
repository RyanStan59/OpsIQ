import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def client():
    settings = Settings(_env_file=None, app_env="test", postgres_password="test-only")
    with TestClient(create_app(settings)) as test_client:
        yield test_client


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
