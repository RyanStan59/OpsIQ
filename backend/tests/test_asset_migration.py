"""Only the new asset table is removed on downgrade; existing records stay intact."""

from uuid import uuid4

import pytest
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session

from alembic import command
from app.core.config import Settings
from app.models import Credential, Department, Location, Role, Ticket, TicketHistory, User
from app.schemas.assets import AssetCreate
from app.services.assets import create_asset
from app.services.auth import new_session

pytestmark = pytest.mark.integration


def test_asset_upgrade_downgrade_preserves_existing_data(database_engine, monkeypatch):
    name = f"opsiq_asset_migration_{uuid4().hex}"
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
    tables = [
        "departments",
        "locations",
        "roles",
        "users",
        "tickets",
        "ticket_history",
        "auth_credentials",
        "auth_sessions",
    ]

    def snapshot():
        with engine.connect() as connection:
            return {
                table: connection.execute(text(f'SELECT * FROM "{table}"')).all()
                for table in tables
            }

    try:
        command.upgrade(config, "0004")
        with Session(engine) as db:
            department = Department(name="Synthetic migration department")
            role = Role(name="Synthetic migration role")
            location = Location(name="Synthetic migration room")
            db.add_all([department, role, location])
            db.flush()
            user = User(
                full_name="Synthetic migration user",
                email="migration@example.test",
                role_id=role.id,
                department_id=department.id,
            )
            ticket = Ticket(
                requester_name="Synthetic requester",
                requester_email="requester@example.test",
                title="Synthetic migration ticket",
                description="Synthetic only",
                category="access",
            )
            db.add_all([user, ticket])
            db.flush()
            db.add(Credential(user_id=user.id, password_hash="unusable-test-hash"))
            new_session(db, user, Settings())
            db.add(
                TicketHistory(
                    ticket_id=ticket.id,
                    change_type="status",
                    old_value="open",
                    new_value="resolved",
                    actor_user_id=user.id,
                )
            )
            db.commit()
            department_id, location_id = department.id, location.id
        before = snapshot()
        command.upgrade(config, "head")
        command.check(config)
        assert snapshot() == before
        with Session(engine) as db:
            create_asset(
                db,
                AssetCreate(
                    asset_tag="DEMO-MIGRATION",
                    name="Synthetic laptop",
                    category="laptop",
                    department_id=department_id,
                    location_id=location_id,
                ),
            )
        command.downgrade(config, "0004")
        assert "assets" not in inspect(engine).get_table_names()
        assert snapshot() == before
        command.upgrade(config, "head")
        command.check(config)
        assert snapshot() == before
        with engine.connect() as db:
            assert db.scalar(text("SELECT count(*) FROM assets")) == 0
    finally:
        engine.dispose()
        with database_engine.connect().execution_options(isolation_level="AUTOCOMMIT") as admin:
            admin.execute(text(f'DROP DATABASE "{name}"'))
