from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from sqlalchemy.exc import OperationalError
from test_tickets_api import make_ticket, mock_database

from app.db.session import get_db


@pytest.mark.parametrize(
    ("method", "suffix", "body"),
    [
        ("get", "", None),
        ("get", "/history", None),
        ("patch", "/assignment", {"assignee_id": None}),
        ("patch", "/status", {"status": "resolved"}),
    ],
)
def test_missing_ticket_returns_consistent_error(client, method, suffix, body):
    db = mock_database(client)
    db.scalar.return_value = None
    response = client.request(method, f"/api/v1/tickets/{uuid4()}{suffix}", json=body)
    assert response.status_code == 404
    assert response.json()["error"] == {
        "code": "ticket_not_found",
        "message": "Ticket not found.",
        "request_id": response.headers["X-Request-ID"],
    }
    db.commit.assert_not_called()


@pytest.mark.parametrize(
    ("suffix", "body"),
    [
        ("assignment", {}),
        ("assignment", {"assignee_id": "not-a-uuid"}),
        ("assignment", {"assignee_id": None, "actor_user_id": str(uuid4())}),
        ("status", {}),
        ("status", {"status": "unknown"}),
        ("status", {"status": None}),
        ("status", {"status": "resolved", "actor_user_id": None}),
        ("status", {"status": "resolved", "assignee_id": None}),
    ],
)
def test_update_validation_rejects_invalid_or_unapproved_fields(client, suffix, body):
    db = mock_database(client)
    response = client.patch(f"/api/v1/tickets/{uuid4()}/{suffix}", json=body)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert response.json()["error"]["request_id"] == response.headers["X-Request-ID"]
    db.scalar.assert_not_called()
    db.commit.assert_not_called()


@pytest.mark.parametrize("stage", ["flush", "commit"])
@pytest.mark.parametrize(
    ("suffix", "body", "initial"),
    [
        ("assignment", {"assignee_id": None}, {"assignee_id": uuid4()}),
        ("status", {"status": "resolved"}, {}),
    ],
)
def test_database_failure_rolls_back_and_hides_details(client, stage, suffix, body, initial):
    db = mock_database(client)
    db.scalar.return_value = make_ticket(**initial)
    getattr(db, stage).side_effect = OperationalError(
        "private SQL", {}, Exception("private-database-detail")
    )
    response = client.patch(f"/api/v1/tickets/{uuid4()}/{suffix}", json=body)
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "database_unavailable"
    assert "private" not in response.text
    db.rollback.assert_called_once()


@pytest.mark.parametrize(
    "path",
    [
        "assignees?limit=101",
        "assignees?offset=-1",
        f"assignees?search={'x' * 101}",
        f"{uuid4()}/history?limit=0",
        f"{uuid4()}/history?offset=-1",
        "not-a-uuid",
    ],
)
def test_new_reads_validate_paths_and_pagination(client, path):
    client.app.dependency_overrides[get_db] = lambda: MagicMock()
    response = client.get(f"/api/v1/tickets/{path}")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
