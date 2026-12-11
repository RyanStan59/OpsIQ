from unittest.mock import MagicMock

from sqlalchemy.exc import OperationalError

from app.db.session import get_db


def test_application_is_live_without_database(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "opsiq-api", "version": "0.1.0"}
    assert response.headers["x-request-id"]


def test_database_ready(client):
    session = MagicMock()
    client.app.dependency_overrides[get_db] = lambda: session
    response = client.get("/api/v1/health/db")
    assert response.status_code == 200
    assert response.json()["database"] == "connected"
    assert str(session.execute.call_args.args[0]) == "SELECT 1"


def test_database_failure_returns_safe_503(client):
    session = MagicMock()
    session.execute.side_effect = OperationalError("SELECT 1", {}, Exception("secret-password"))
    client.app.dependency_overrides[get_db] = lambda: session
    response = client.get("/api/v1/health/db")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "database_unavailable"
    assert response.json()["error"]["request_id"] == response.headers["x-request-id"]
    assert "secret-password" not in response.text


def test_unknown_route_uses_error_contract(client):
    response = client.get("/api/v1/not-a-route")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "http_404"


def test_local_cors_and_untrusted_origin(client):
    allowed = client.get("/api/v1/health", headers={"Origin": "http://localhost:5173"})
    denied = client.get("/api/v1/health", headers={"Origin": "https://untrusted.example"})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-origin" not in denied.headers


def test_openapi_lists_health_and_ticket_operations(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert set(paths) == {
        "/api/v1/health",
        "/api/v1/health/db",
        "/api/v1/auth/login",
        "/api/v1/auth/me",
        "/api/v1/auth/logout",
        "/api/v1/auth/csrf",
        "/api/v1/tickets",
        "/api/v1/tickets/assignees",
        "/api/v1/tickets/{ticket_id}",
        "/api/v1/tickets/{ticket_id}/assignment",
        "/api/v1/tickets/{ticket_id}/status",
        "/api/v1/tickets/{ticket_id}/history",
        "/api/v1/assets",
        "/api/v1/assets/{asset_id}",
    }
    assert set(paths["/api/v1/tickets"]) == {"get", "post"}
    assert set(paths["/api/v1/assets"]) == {"get", "post"}
    assert set(paths["/api/v1/assets/{asset_id}"]) == {"get"}


def test_local_cors_allows_ticket_creation(client):
    response = client.options(
        "/api/v1/tickets",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert response.status_code == 200
    assert "POST" in response.headers["access-control-allow-methods"]


def test_local_cors_allows_ticket_updates(client):
    response = client.options(
        "/api/v1/tickets/example/status",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert response.status_code == 200
    assert "PATCH" in response.headers["access-control-allow-methods"]
