"""HTTP contracts and lifecycle invariants on migrated PostgreSQL, never SQLite."""

import time
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from uuid import uuid4

import pytest
from sqlalchemy import event, select, text
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.api.auth_dependencies import current_user
from app.core.errors import ApplicationError
from app.db.session import get_db
from app.models import Department, Role, Ticket, TicketHistory, User
from app.schemas.auth import CurrentUser
from app.services.ticket_lifecycle import TicketStatus
from app.services.tickets import assign_ticket, change_ticket_status

pytestmark = pytest.mark.integration

# This explicit expectation represents the approved requirements, not the implementation map.
APPROVED = {
    "open": ["in_progress", "waiting", "resolved"],
    "in_progress": ["waiting", "resolved"],
    "waiting": ["in_progress", "resolved"],
    "resolved": ["in_progress", "closed"],
    "closed": [],
}


def seed_ticket(db, **overrides):
    ticket = Ticket(
        requester_name="Synthetic Requester",
        requester_email="requester@example.test",
        title="Synthetic lifecycle test",
        description="Synthetic test data only.",
        category="access",
        **overrides,
    )
    db.add(ticket)
    db.flush()
    return ticket


def seed_users(db):
    role = Role(name=f"Synthetic role {uuid4()}")
    department = Department(name=f"Synthetic department {uuid4()}")
    db.add_all([role, department])
    db.flush()
    users = [
        User(
            full_name=name,
            email=f"{uuid4()}@example.test",
            role_id=role.id,
            department_id=department.id,
            active=active,
        )
        for name, active in [
            ("Synthetic Avery", True),
            ("Synthetic Blair", True),
            ("Synthetic Inactive", False),
        ]
    ]
    db.add_all(users)
    db.flush()
    return users


@pytest.fixture
def api(client, db, actor):
    client.app.dependency_overrides[get_db] = lambda: db
    client.app.dependency_overrides[current_user] = lambda: CurrentUser.model_validate(actor)
    return client


@pytest.mark.parametrize("current", APPROVED)
@pytest.mark.parametrize("target", APPROVED)
def test_complete_transition_matrix(api, db, actor, current, target):
    ticket = seed_ticket(db, status=current)
    ticket_id = ticket.id
    response = api.patch(f"/api/v1/tickets/{ticket_id}/status", json={"status": target})
    allowed = target in APPROVED[current]
    assert response.status_code == (200 if allowed else 409)
    db.expire_all()
    saved = db.get(Ticket, ticket_id)
    assert saved.status == (target if allowed else current)
    assert saved.assignee_id is None  # No assignment prerequisite or automatic assignment.
    history = db.scalars(select(TicketHistory).where(TicketHistory.ticket_id == ticket_id)).all()
    assert len(history) == (1 if allowed else 0)
    if allowed:
        assert response.json()["allowed_statuses"] == APPROVED[target]
        assert (history[0].old_value, history[0].new_value) == (current, target)
        assert history[0].change_type == "status"
        assert history[0].actor_user_id == actor.id
        assert history[0].created_at.utcoffset().total_seconds() == 0
    else:
        assert response.json()["error"]["code"] == "transition_not_allowed"
        assert response.json()["error"]["request_id"] == response.headers["X-Request-ID"]


def test_assignment_reassignment_unassignment_and_history(api, db, actor):
    first, second, _ = seed_users(db)
    first_id, second_id = first.id, second.id
    ticket = seed_ticket(db)
    ticket_id = ticket.id
    path = f"/api/v1/tickets/{ticket_id}"
    assert api.get(path).json()["assignee"] is None
    for assignee_id in [first_id, first_id, second_id, None, None]:
        response = api.patch(
            f"{path}/assignment",
            json={"assignee_id": str(assignee_id) if assignee_id else None},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "open"  # Assignment never changes status.
        assert body["assignee_id"] == (str(assignee_id) if assignee_id else None)
        if assignee_id:
            assert set(body["assignee"]) == {"id", "full_name", "active"}
            assert body["assignee"]["id"] == str(assignee_id)
            assert body["assignee"]["active"] is True
            listed = api.get("/api/v1/tickets").json()["items"]
            assert (
                next(item for item in listed if item["id"] == str(ticket_id))["assignee"]
                == (body["assignee"])
            )
        else:
            assert body["assignee"] is None

    response = api.get(f"{path}/history?limit=2&offset=1")
    assert response.status_code == 200
    body = response.json()
    assert (body["total"], body["limit"], body["offset"]) == (3, 2, 1)
    events = body["items"]
    assert [(item["old_value"], item["new_value"]) for item in events] == [
        (str(first_id), str(second_id)),
        (None, str(first_id)),
    ]
    assert events[0]["sequence"] > events[1]["sequence"]
    assert all(item["actor_user_id"] == str(actor.id) for item in events)
    newest = api.get(f"{path}/history?limit=1").json()["items"][0]
    assert (newest["old_value"], newest["new_value"]) == (str(second_id), None)


def test_invalid_assignees_and_closed_assignment_leave_no_history(api, db):
    active, _, inactive = seed_users(db)
    ticket = seed_ticket(db)
    path = f"/api/v1/tickets/{ticket.id}"
    for invalid in [uuid4(), inactive.id]:
        response = api.patch(f"{path}/assignment", json={"assignee_id": str(invalid)})
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "invalid_assignee"
        assert response.json()["error"]["request_id"] == response.headers["X-Request-ID"]
    ticket.status = "closed"
    db.flush()
    for value in [str(active.id), None]:
        response = api.patch(f"{path}/assignment", json={"assignee_id": value})
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "ticket_closed"
    assert api.get(f"{path}/history").json()["total"] == 0
    assert api.get(path).json()["assignee_id"] is None


def test_inactive_current_assignee_remains_visible_and_can_be_cleared(api, db):
    active, _, _ = seed_users(db)
    ticket = seed_ticket(db)
    path = f"/api/v1/tickets/{ticket.id}"
    user_id = str(active.id)
    assert api.patch(f"{path}/assignment", json={"assignee_id": user_id}).status_code == 200
    active.active = False
    db.flush()
    assert api.get(path).json()["assignee"]["active"] is False
    # Re-selecting an inactive user is rejected even if already assigned.
    assert api.patch(f"{path}/assignment", json={"assignee_id": user_id}).status_code == 422
    assert api.patch(f"{path}/assignment", json={"assignee_id": None}).status_code == 200


def test_assignee_search_is_active_only_bounded_and_minimal(api, db):
    first, second, _ = seed_users(db)
    response = api.get("/api/v1/tickets/assignees?search=synthetic&limit=1&offset=1")
    assert response.status_code == 200
    assert response.json() == {
        "items": [{"id": str(second.id), "full_name": second.full_name, "active": True}],
        "total": 2,
        "limit": 1,
        "offset": 1,
    }
    assert api.get("/api/v1/tickets/assignees?search=AVERY").json()["items"][0]["id"] == str(
        first.id
    )
    # User search uses literal substrings, not SQL wildcard expansion.
    assert api.get("/api/v1/tickets/assignees?search=%25").json()["items"] == []


def test_assignee_fk_and_history_retention_constraints(db):
    first, _, _ = seed_users(db)
    ticket = seed_ticket(db)
    ticket_id = ticket.id
    with pytest.raises(IntegrityError), db.begin_nested():
        ticket.assignee_id = uuid4()
        db.flush()
    assign_ticket(db, ticket_id, first.id, actor_user_id=first.id)
    with pytest.raises(IntegrityError), db.begin_nested():
        db.delete(first)
        db.flush()
    with pytest.raises(IntegrityError), db.begin_nested():
        db.delete(db.get(Ticket, ticket_id))
        db.flush()


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE ticket_history SET new_value = 'waiting'",
        "DELETE FROM ticket_history",
        "TRUNCATE ticket_history",
    ],
)
def test_postgres_rejects_history_mutation(db, actor, statement):
    ticket = seed_ticket(db)
    change_ticket_status(db, ticket.id, TicketStatus.RESOLVED, actor_user_id=actor.id)
    with pytest.raises(IntegrityError, match="append-only"), db.begin_nested():
        db.execute(text(statement))
    assert db.scalar(
        select(TicketHistory).where(TicketHistory.ticket_id == ticket.id)
    ).new_value == ("resolved")


@pytest.mark.parametrize("invalid_actor", [None, uuid4()])
def test_history_rejects_missing_or_unknown_actor(db, invalid_actor):
    ticket = seed_ticket(db)
    with pytest.raises(IntegrityError), db.begin_nested():
        db.add(
            TicketHistory(
                ticket_id=ticket.id,
                change_type="status",
                old_value="open",
                new_value="resolved",
                actor_user_id=invalid_actor,
            )
        )
        db.flush()


@pytest.mark.parametrize("kind", ["assignment", "status"])
def test_history_insert_failure_rolls_back_ticket_change(api, db, kind):
    active, _, _ = seed_users(db)
    ticket = seed_ticket(db)
    ticket_id, user_id = ticket.id, active.id
    db.commit()  # Save the baseline in the outer test transaction, before API savepoint.

    def fail_history_insert(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith("INSERT INTO ticket_history"):
            raise OperationalError(statement, {}, Exception("synthetic history failure"))

    connection = db.connection()
    event.listen(connection, "before_cursor_execute", fail_history_insert)
    try:
        body = {"status": "resolved"} if kind == "status" else {"assignee_id": str(user_id)}
        response = api.patch(f"/api/v1/tickets/{ticket_id}/{kind}", json=body)
    finally:
        event.remove(connection, "before_cursor_execute", fail_history_insert)
    assert response.status_code == 503
    assert "synthetic history failure" not in response.text
    db.expire_all()
    saved = db.get(Ticket, ticket_id)
    assert saved.status == "open"
    assert saved.assignee_id is None
    assert db.scalars(select(TicketHistory).where(TicketHistory.ticket_id == ticket_id)).all() == []


@pytest.mark.parametrize("operation", ["assignment", "status"])
def test_competing_update_checks_status_after_lock_wait(database_engine, operation):
    # This test needs committed rows across connections. Its synthetic rows remain only
    # in the explicitly disposable TEST_DATABASE_URL database until that DB is dropped.
    with Session(database_engine) as seed:
        role = Role(name=f"Race role {uuid4()}")
        department = Department(name=f"Race department {uuid4()}")
        seed.add_all([role, department])
        seed.flush()
        operator = User(
            full_name="Concurrent operator",
            email=f"{uuid4()}@example.test",
            role_id=role.id,
            department_id=department.id,
        )
        seed.add(operator)
        seed.flush()
        actor_id = operator.id
        ticket_id = seed_ticket(seed, status="resolved").id
        seed.commit()
    worker_ready = Event()
    worker_pid = []

    def competing_update():
        with Session(database_engine) as worker:
            worker_pid.append(worker.scalar(text("SELECT pg_backend_pid()")))
            # Preload stale state to exercise SQLAlchemy's identity map as well.
            stale = worker.get(Ticket, ticket_id)
            assert stale.status == "resolved"
            worker_ready.set()
            try:
                if operation == "assignment":
                    assign_ticket(worker, ticket_id, None, actor_user_id=actor_id)
                else:
                    change_ticket_status(
                        worker, ticket_id, TicketStatus.IN_PROGRESS, actor_user_id=actor_id
                    )
            except ApplicationError as exc:
                return exc.code
            return "unexpected_success"

    with Session(database_engine) as owner, ThreadPoolExecutor(max_workers=1) as executor:
        owner.scalar(select(Ticket).where(Ticket.id == ticket_id).with_for_update())
        future = executor.submit(competing_update)
        try:
            assert worker_ready.wait(timeout=5)
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                blocked = owner.scalar(
                    text("SELECT cardinality(pg_blocking_pids(:pid))"), {"pid": worker_pid[0]}
                )
                if blocked:
                    break
                time.sleep(0.02)
            assert blocked, "Competing request never reached the ticket row lock"
            change_ticket_status(owner, ticket_id, TicketStatus.CLOSED, actor_user_id=actor_id)
        finally:
            owner.rollback()  # Also releases the lock if an assertion failed.
        expected = "ticket_closed" if operation == "assignment" else "transition_not_allowed"
        assert future.result(timeout=5) == expected

    with Session(database_engine) as check:
        assert check.get(Ticket, ticket_id).status == "closed"
        history = check.scalars(
            select(TicketHistory).where(TicketHistory.ticket_id == ticket_id)
        ).all()
        assert [(item.old_value, item.new_value) for item in history] == [("resolved", "closed")]


def test_assignment_rechecks_user_after_concurrent_deactivation(database_engine):
    # Committed synthetic fixtures are confined to the disposable integration database.
    with Session(database_engine) as seed:
        users = seed_users(seed)
        for user in users:
            user.full_name = f"Concurrent test custodian {user.id}"
        user_id = users[0].id
        ticket_id = seed_ticket(seed).id
        seed.commit()
    worker_ready = Event()
    worker_pid = []

    def competing_assignment():
        with Session(database_engine) as worker:
            worker_pid.append(worker.scalar(text("SELECT pg_backend_pid()")))
            assert worker.get(User, user_id).active is True
            worker_ready.set()
            try:
                assign_ticket(worker, ticket_id, user_id, actor_user_id=user_id)
            except ApplicationError as exc:
                return exc.code
            return "unexpected_success"

    with Session(database_engine) as owner, ThreadPoolExecutor(max_workers=1) as executor:
        user = owner.scalar(select(User).where(User.id == user_id).with_for_update())
        future = executor.submit(competing_assignment)
        try:
            assert worker_ready.wait(timeout=5)
            deadline = time.monotonic() + 5
            blocked = False
            while time.monotonic() < deadline:
                blocked = owner.scalar(
                    text("SELECT cardinality(pg_blocking_pids(:pid))"), {"pid": worker_pid[0]}
                )
                if blocked:
                    break
                time.sleep(0.02)
            assert blocked, "Assignment never reached the user row lock"
            user.active = False
            owner.commit()
        finally:
            owner.rollback()
        assert future.result(timeout=5) == "invalid_assignee"

    with Session(database_engine) as check:
        assert check.get(Ticket, ticket_id).assignee_id is None
        assert (
            check.scalars(select(TicketHistory).where(TicketHistory.ticket_id == ticket_id)).all()
            == []
        )
