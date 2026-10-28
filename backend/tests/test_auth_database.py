import secrets
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import Settings
from app.db.session import get_db
from app.main import create_app
from app.manage_auth import provision
from app.models import AuthSession, Credential, TicketHistory
from app.services.auth import digest

pytestmark = pytest.mark.integration
ORIGIN = "http://localhost:5173"


@pytest.fixture
def auth_api(anonymous_client, db, actor):
    password = secrets.token_urlsafe(24)
    provision(db, actor, password)
    anonymous_client.app.dependency_overrides[get_db] = lambda: db
    anonymous_client.headers["Origin"] = ORIGIN
    return anonymous_client, actor, password


def bootstrap(client):
    response = client.get("/api/v1/auth/csrf")
    assert response.status_code == 200
    return response.json()["csrf_token"]


def sign_in(client, user, password):
    token = bootstrap(client)
    response = client.post(
        "/api/v1/auth/login",
        json={"email": user.email, "password": password},
        headers={"X-CSRF-Token": token},
    )
    assert response.status_code == 200
    return bootstrap(client)


def create_ticket(client, csrf):
    response = client.post(
        "/api/v1/tickets",
        headers={"X-CSRF-Token": csrf},
        json={
            "requester_name": "Synthetic Requester",
            "requester_email": "requester@example.test",
            "title": "Synthetic authenticated request",
            "description": "Synthetic test data only.",
            "category": "access",
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_session_rotation_storage_me_logout_and_actor(auth_api, db, caplog):
    client, user, password = auth_api
    before = bootstrap(client)
    previous = client.cookies.get("opsiq_session")
    response = client.post(
        "/api/v1/auth/login",
        json={"email": user.email.upper(), "password": password},
        headers={"X-CSRF-Token": before},
    )
    assert response.status_code == 200
    assert response.json() == {"id": str(user.id), "full_name": user.full_name}
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie and "Path=/" in cookie
    assert "Domain=" not in cookie
    secret = client.cookies.get("opsiq_session")
    assert secret != previous
    session = db.scalar(select(AuthSession).where(AuthSession.token_digest == digest(secret)))
    assert session.user_id == user.id
    assert session.token_digest != secret
    assert db.scalar(
        select(AuthSession).where(AuthSession.token_digest == digest(previous))
    ).revoked_at
    assert client.get("/api/v1/auth/me").json() == response.json()
    csrf = bootstrap(client)
    assert csrf != before and csrf != secret
    assert bootstrap(client) == csrf  # Other tabs can read the same token without invalidation.
    ticket_id = create_ticket(client, csrf)
    for suffix, body in [
        ("assignment", {"assignee_id": str(user.id)}),
        ("status", {"status": "resolved"}),
    ]:
        assert (
            client.patch(
                f"/api/v1/tickets/{ticket_id}/{suffix}", headers={"X-CSRF-Token": csrf}, json=body
            ).status_code
            == 200
        )
    history = client.get(f"/api/v1/tickets/{ticket_id}/history").json()["items"]
    assert len(history) == 2
    assert all(event["actor_user_id"] == str(user.id) for event in history)
    assert client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf}).status_code == 204
    client.cookies.set("opsiq_session", secret)
    assert client.get("/api/v1/auth/me").status_code == 401
    assert all(value not in caplog.text for value in [password, secret, csrf])


@pytest.mark.parametrize("kind", ["wrong", "unknown", "inactive", "unprovisioned"])
def test_invalid_logins_are_indistinguishable(auth_api, db, kind):
    client, user, password = auth_api
    if kind == "inactive":
        user.active = False
    if kind == "unprovisioned":
        db.delete(db.get(Credential, user.id))
    db.commit()
    token = bootstrap(client)
    response = client.post(
        "/api/v1/auth/login",
        headers={"X-CSRF-Token": token},
        json={
            "email": "missing@example.test" if kind == "unknown" else user.email,
            "password": secrets.token_urlsafe(24) if kind == "wrong" else password,
        },
    )
    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Email or password is incorrect."
    assert response.json()["error"]["code"] == "invalid_credentials"
    assert client.get("/api/v1/auth/me").status_code == 401


@pytest.mark.parametrize("kind", ["idle", "absolute", "revoked", "inactive", "unknown"])
def test_invalid_sessions_cannot_read_or_write(auth_api, db, kind):
    client, user, password = auth_api
    csrf = sign_in(client, user, password)
    session = db.scalar(
        select(AuthSession).where(
            AuthSession.token_digest == digest(client.cookies.get("opsiq_session"))
        )
    )
    now = datetime.now(UTC)
    if kind == "idle":
        session.last_seen_at = now - timedelta(hours=1)
    if kind == "absolute":
        session.created_at = now - timedelta(hours=10)
        session.expires_at = now - timedelta(seconds=1)
    if kind == "revoked":
        session.revoked_at = now
    if kind == "inactive":
        user.active = False
    if kind == "unknown":
        client.cookies.clear()
        client.cookies.set("opsiq_session", secrets.token_urlsafe(32))
    db.commit()
    assert client.get("/api/v1/tickets").status_code == 401
    assert (
        client.post("/api/v1/tickets", json={}, headers={"X-CSRF-Token": csrf}).status_code == 401
    )


@pytest.mark.parametrize(
    "bad_headers",
    [{}, {"X-CSRF-Token": "x" * 64}, {"Origin": "https://evil.example.test"}, {"Origin": "null"}],
)
def test_csrf_rejects_forged_login_and_writes(auth_api, db, bad_headers):
    client, user, password = auth_api
    token = bootstrap(client)
    headers = {"X-CSRF-Token": token, **bad_headers} if "Origin" in bad_headers else bad_headers
    assert (
        client.post(
            "/api/v1/auth/login", headers=headers, json={"email": user.email, "password": password}
        ).status_code
        == 403
    )
    csrf = sign_in(client, user, password)
    ticket_id = create_ticket(client, csrf)
    headers = {"X-CSRF-Token": csrf, **bad_headers} if "Origin" in bad_headers else bad_headers
    assert (
        client.patch(
            f"/api/v1/tickets/{ticket_id}/status", headers=headers, json={"status": "resolved"}
        ).status_code
        == 403
    )
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 403
    assert db.scalars(select(TicketHistory).where(TicketHistory.ticket_id == ticket_id)).all() == []


def test_bootstrap_requires_trusted_origin_and_allows_same_origin_referer(auth_api):
    client, _, _ = auth_api
    client.headers.pop("Origin")
    assert client.get("/api/v1/auth/csrf").status_code == 403
    assert (
        client.get("/api/v1/auth/csrf", headers={"Referer": f"{ORIGIN}/login"}).status_code == 200
    )


def test_throttle_persists_failed_attempts(auth_api):
    client, user, _ = auth_api
    client.app.state.settings.login_account_limit = 2
    csrf = bootstrap(client)
    responses = [
        client.post(
            "/api/v1/auth/login",
            headers={"X-CSRF-Token": csrf},
            json={
                "email": user.email,
                "password": secrets.token_urlsafe(24),
            },
        )
        for _ in range(3)
    ]
    assert [response.status_code for response in responses] == [401, 401, 429]


def test_reset_revokes_sessions_and_requires_explicit_reset(auth_api, db):
    client, user, password = auth_api
    sign_in(client, user, password)
    with pytest.raises(ValueError, match="already exist"):
        provision(db, user, secrets.token_urlsafe(24))
    replacement = secrets.token_urlsafe(24)
    provision(db, user, replacement, reset=True)
    assert client.get("/api/v1/auth/me").status_code == 401
    sign_in(client, user, replacement)


def test_production_cookie_is_secure_and_host_only(db, actor):
    settings = Settings(
        _env_file=None, app_env="production", cors_origins=["https://app.example.test"]
    )
    with TestClient(create_app(settings), base_url="https://api.example.test") as client:
        client.app.dependency_overrides[get_db] = lambda: db
        response = client.get("/api/v1/auth/csrf", headers={"Origin": "https://app.example.test"})
        assert response.status_code == 200
        cookie = response.headers["set-cookie"]
        assert cookie.startswith("__Host-opsiq_session=")
        assert "Secure" in cookie and "HttpOnly" in cookie and "Domain=" not in cookie
