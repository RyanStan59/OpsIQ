import secrets
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError

from app.core.config import Settings
from app.core.passwords import hash_password, verify_password
from app.db.session import get_db


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "/tickets"),
        ("POST", "/tickets"),
        ("GET", "/tickets/assignees"),
        ("GET", f"/tickets/{uuid4()}"),
        ("GET", f"/tickets/{uuid4()}/history"),
        ("PATCH", f"/tickets/{uuid4()}/assignment"),
        ("PATCH", f"/tickets/{uuid4()}/status"),
        ("GET", "/auth/me"),
        ("GET", "/assets"),
        ("POST", "/assets"),
        ("GET", f"/assets/{uuid4()}"),
    ],
)
def test_anonymous_business_requests_fail_closed(anonymous_client, method, path):
    db = MagicMock()
    anonymous_client.app.dependency_overrides[get_db] = lambda: db
    response = anonymous_client.request(method, f"/api/v1{path}", json={})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "authentication_required"
    assert response.headers["cache-control"] == "no-store"
    db.scalar.assert_not_called()


def test_auth_database_failure_is_safe(anonymous_client):
    db = MagicMock()
    db.scalar.side_effect = OperationalError("private SQL", {}, Exception("secret"))
    anonymous_client.app.dependency_overrides[get_db] = lambda: db
    anonymous_client.cookies.set("opsiq_session", secrets.token_urlsafe(32))
    response = anonymous_client.get("/api/v1/auth/me")
    assert response.status_code == 503
    assert "secret" not in response.text
    db.rollback.assert_called_once()


@pytest.mark.parametrize(
    "origins,environment",
    [
        (["*"], "test"),
        (["https://*.example.test"], "test"),
        (["http://localhost:5173"], "production"),
        (["https://app.example.test/path"], "production"),
    ],
)
def test_unsafe_cors_configuration_is_rejected(origins, environment):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, cors_origins=origins, app_env=environment)


def test_passwords_use_salted_argon2id_and_bounds():
    password = secrets.token_urlsafe(24)
    first, second = hash_password(password), hash_password(password)
    assert first.startswith("$argon2id$")
    assert first != second
    assert verify_password(first, password)
    assert not verify_password(first, secrets.token_urlsafe(24))
    assert not verify_password("invalid-hash", password)
    for value in ["x" * 14, "x" * 129]:
        with pytest.raises(ValueError):
            hash_password(value)


def test_csrf_cors_preflight_and_public_health(anonymous_client):
    response = anonymous_client.options(
        "/api/v1/auth/login",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,x-csrf-token",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-credentials"] == "true"
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert anonymous_client.get("/api/v1/health").status_code == 200
    db = MagicMock()
    anonymous_client.app.dependency_overrides[get_db] = lambda: db
    assert anonymous_client.get("/api/v1/health/db").status_code == 200


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"email": "invalid", "password": "x"},
        {"email": "demo@example.test", "password": "x" * 129},
        {"email": "demo@example.test", "password": "x", "actor_user_id": str(uuid4())},
    ],
)
def test_login_validation_never_echoes_submitted_values(anonymous_client, body):
    response = anonymous_client.post("/api/v1/auth/login", json=body)
    assert response.status_code == 422
    assert response.json()["error"]["message"] == "Request validation failed."
