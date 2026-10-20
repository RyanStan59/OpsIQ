"""Real PostgreSQL tests. Never substitute SQLite for PostgreSQL behavior."""

import os
import uuid

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Department, Role, Ticket, User

pytestmark = pytest.mark.integration


@pytest.fixture
def db():
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to a migrated, disposable PostgreSQL database")
    engine = create_engine(url)
    with engine.connect() as connection, connection.begin() as transaction:
        with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
            yield session
        transaction.rollback()
    engine.dispose()


def test_migration_and_connection(db):
    assert db.scalar(text("SELECT 1")) == 1
    assert {"roles", "departments", "locations", "users", "tickets"} <= set(
        inspect(db.get_bind()).get_table_names()
    )
    assert db.scalar(text("SELECT version_num FROM alembic_version")) == "0002"


def test_uuid_utc_defaults_and_case_insensitive_email(db):
    role = Role(name=f"Test-{uuid.uuid4()}")
    department = Department(name=f"Test-{uuid.uuid4()}")
    db.add_all([role, department])
    db.flush()
    email = f"{uuid.uuid4()}@example.test"
    user = User(full_name="Test User", email=email, role_id=role.id, department_id=department.id)
    db.add(user)
    db.flush()
    db.refresh(user)
    assert isinstance(user.id, uuid.UUID)
    assert user.active is True
    assert user.created_at.utcoffset().total_seconds() == 0
    with pytest.raises(IntegrityError), db.begin_nested():
        db.add(
            User(
                full_name="Duplicate",
                email=email.upper(),
                role_id=role.id,
                department_id=department.id,
            )
        )
        db.flush()


def test_foreign_keys_reject_unknown_organization(db):
    with pytest.raises(IntegrityError), db.begin_nested():
        db.add(
            User(
                full_name="Orphan",
                email=f"{uuid.uuid4()}@example.test",
                role_id=uuid.uuid4(),
                department_id=uuid.uuid4(),
            )
        )
        db.flush()


def test_ticket_identity_defaults_and_category_constraint(db):
    ticket = Ticket(
        requester_name="Synthetic Requester",
        requester_email="requester@example.test",
        title="Synthetic access request",
        description="A synthetic request used to verify ticket persistence.",
        category="access",
    )
    db.add(ticket)
    db.flush()
    db.refresh(ticket)

    assert isinstance(ticket.id, uuid.UUID)
    assert ticket.ticket_number > 0
    assert ticket.priority == "normal"
    assert ticket.status == "open"
    assert ticket.created_at.utcoffset().total_seconds() == 0

    with pytest.raises(IntegrityError), db.begin_nested():
        db.add(
            Ticket(
                requester_name="Synthetic Requester",
                requester_email="requester2@example.test",
                title="Invalid category request",
                description="A synthetic request with an invalid category.",
                category="facilities",
            )
        )
        db.flush()
