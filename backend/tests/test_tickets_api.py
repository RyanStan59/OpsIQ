from datetime import UTC, datetime
from unittest.mock import MagicMock
from uuid import uuid4

from sqlalchemy.exc import OperationalError

from app.db.session import get_db
from app.models.ticket import Ticket


def mock_database(client):
    db = MagicMock()
    client.app.dependency_overrides[get_db] = lambda: db
    return db


def make_ticket(**overrides):
    values = {
        "requester_name": "Avery Sample",
        "requester_email": "avery@example.test",
        "title": "VPN access request",
        "description": "Please enable access to the Northstar VPN.",
        "category": "access",
        "priority": "high",
        "status": "open",
    }
    values.update(overrides)
    ticket = Ticket(**values)
    ticket.id = uuid4()
    ticket.ticket_number = 1042
    ticket.created_at = datetime(2026, 10, 19, 14, 30, tzinfo=UTC)
    return ticket


def test_create_ticket_returns_persisted_record(client):
    db = mock_database(client)
    db.refresh.side_effect = lambda ticket: (
        setattr(ticket, "id", uuid4()),
        setattr(ticket, "ticket_number", 1042),
        setattr(ticket, "created_at", datetime(2026, 10, 19, 14, 30, tzinfo=UTC)),
        setattr(ticket, "status", "open"),
    )

    response = client.post(
        "/api/v1/tickets",
        json={
            "requester_name": "Avery Sample",
            "requester_email": "AVERY@EXAMPLE.TEST",
            "title": "VPN access request",
            "description": "Please enable access to the Northstar VPN.",
            "category": "access",
            "priority": "high",
        },
    )

    assert response.status_code == 201
    assert response.json()["ticket_number"] == 1042
    assert response.json()["requester_email"] == "avery@example.test"
    assert response.json()["status"] == "open"
    assert db.add.call_args.args[0].requester_email == "avery@example.test"
    db.commit.assert_called_once()


def test_create_ticket_rejects_invalid_input(client):
    db = mock_database(client)
    response = client.post(
        "/api/v1/tickets",
        json={
            "requester_name": "A",
            "requester_email": "not-an-email",
            "title": "VPN",
            "description": "",
            "category": "unknown",
            "unexpected": "value",
        },
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    db.add.assert_not_called()


def test_list_tickets_returns_page_and_total(client):
    db = mock_database(client)
    db.scalars.return_value.all.return_value = [make_ticket()]
    db.scalar.return_value = 12

    response = client.get("/api/v1/tickets?limit=5&offset=10")

    assert response.status_code == 200
    assert response.json()["total"] == 12
    assert response.json()["limit"] == 5
    assert response.json()["offset"] == 10
    assert response.json()["items"][0]["ticket_number"] == 1042


def test_list_tickets_rejects_unbounded_pagination(client):
    response = client.get("/api/v1/tickets?limit=1000")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_database_failure_returns_safe_service_error(client):
    db = mock_database(client)
    db.add.side_effect = OperationalError("INSERT", {}, Exception("private-database-detail"))

    response = client.post(
        "/api/v1/tickets",
        json={
            "requester_name": "Avery Sample",
            "requester_email": "avery@example.test",
            "title": "VPN access request",
            "description": "Please enable access to the Northstar VPN.",
            "category": "access",
        },
    )

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "database_unavailable"
    assert "private-database-detail" not in response.text
    db.rollback.assert_called_once()
