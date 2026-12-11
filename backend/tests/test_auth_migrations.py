"""Each migration test owns a fresh database; never downgrade the main test database."""

from uuid import uuid4

import pytest
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

from alembic import command

pytestmark = pytest.mark.integration


@pytest.fixture
def migration_db(database_engine, monkeypatch):
    name = f"opsiq_auth_migration_{uuid4().hex}"
    url = database_engine.url.set(database=name)
    with database_engine.connect().execution_options(isolation_level="AUTOCOMMIT") as admin:
        admin.execute(text(f'CREATE DATABASE "{name}"'))
    for key, value in {
        "POSTGRES_HOST": url.host,
        "POSTGRES_PORT": str(url.port or 5432),
        "POSTGRES_USER": url.username,
        "POSTGRES_PASSWORD": url.password or "",
        "POSTGRES_DB": name,
        "APP_ENV": "test",
    }.items():
        monkeypatch.setenv(key, value)
    engine = create_engine(url)
    config = Config("alembic.ini")
    try:
        command.upgrade(config, "0003")
        with engine.begin() as db:
            role = db.scalar(
                text("INSERT INTO roles (name) VALUES ('Migration role') RETURNING id")
            )
            dept = db.scalar(
                text("INSERT INTO departments (name) VALUES ('Migration department') RETURNING id")
            )
            user = db.scalar(
                text(
                    "INSERT INTO users (full_name, email, role_id, department_id) "
                    "VALUES ('Migration User', 'migration@example.test', :role, :dept) RETURNING id"
                ),
                {"role": role, "dept": dept},
            )
            ticket = db.scalar(
                text(
                    "INSERT INTO tickets "
                    "(requester_name, requester_email, title, description, category) "
                    "VALUES ('Synthetic', 'requester@example.test', 'Migration test', "
                    "'Synthetic data', 'access') RETURNING id"
                )
            )
            legacy = db.scalar(
                text(
                    "INSERT INTO ticket_history (ticket_id, change_type, old_value, new_value) "
                    "VALUES (:ticket, 'status', 'open', 'resolved') RETURNING id"
                ),
                {"ticket": ticket},
            )
        yield config, engine, ticket, user, legacy
    finally:
        engine.dispose()
        with database_engine.connect().execution_options(isolation_level="AUTOCOMMIT") as admin:
            admin.execute(text(f'DROP DATABASE "{name}"'))


def test_auth_upgrade_preserves_legacy_rows_and_round_trips(migration_db):
    config, engine, ticket, user, legacy = migration_db
    command.upgrade(config, "head")
    command.check(config)
    with engine.connect() as db:
        assert (
            db.scalar(text("SELECT actor_user_id FROM ticket_history WHERE id=:id"), {"id": legacy})
            is None
        )
        assert db.scalar(text("SELECT id FROM users WHERE id=:id"), {"id": user}) == user
        assert db.scalar(text("SELECT id FROM tickets WHERE id=:id"), {"id": ticket}) == ticket
    command.downgrade(config, "0003")
    command.upgrade(config, "head")
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    command.check(config)


def test_downgrade_refuses_to_erase_authenticated_history(migration_db):
    config, engine, ticket, user, legacy = migration_db
    command.upgrade(config, "head")
    with engine.begin() as db:
        event = db.scalar(
            text(
                "INSERT INTO ticket_history "
                "(ticket_id, change_type, old_value, new_value, actor_user_id) "
                "VALUES (:ticket, 'status', 'resolved', 'closed', :actor) RETURNING id"
            ),
            {"ticket": ticket, "actor": user},
        )
    with pytest.raises(DBAPIError, match="Cannot downgrade authentication"):
        command.downgrade(config, "0003")
    with engine.connect() as db:
        assert (
            db.scalar(text("SELECT actor_user_id FROM ticket_history WHERE id=:id"), {"id": event})
            == user
        )
        assert (
            db.scalar(text("SELECT actor_user_id FROM ticket_history WHERE id=:id"), {"id": legacy})
            is None
        )
        assert db.scalar(text("SELECT version_num FROM alembic_version")) == "0005"
