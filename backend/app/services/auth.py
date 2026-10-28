"""Server-side sessions. Only digests of random session credentials are persisted."""

import hashlib
import hmac
import logging
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import case, delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import ApplicationError
from app.core.passwords import DUMMY_HASH, hasher, verify_password
from app.models.auth import AuthSession, AuthThrottle, Credential
from app.models.organization import User

logger = logging.getLogger("opsiq.auth")


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def csrf_token(secret: str) -> str:
    # Session-bound synchronizer token: stable across tabs, never an authentication credential.
    # Standard HMAC PRF; knowing its output cannot recover the 256-bit random cookie secret.
    return hmac.new(secret.encode(), b"opsiq.csrf.v1", hashlib.sha256).hexdigest()


def throttle(db: Session, key: str, limit: int) -> None:
    now = datetime.now(UTC)
    expired = AuthThrottle.window_started_at <= now - timedelta(minutes=5)
    statement = insert(AuthThrottle).values(
        key_digest=digest(key), window_started_at=now, attempts=1
    )
    statement = statement.on_conflict_do_update(
        index_elements=[AuthThrottle.key_digest],
        set_={
            "window_started_at": case((expired, now), else_=AuthThrottle.window_started_at),
            "attempts": case((expired, 1), else_=AuthThrottle.attempts + 1),
        },
    )
    attempts = db.scalar(statement.returning(AuthThrottle.attempts))
    db.execute(delete(AuthThrottle).where(AuthThrottle.window_started_at < now - timedelta(days=1)))
    db.commit()  # Rejected attempts still count, across workers and process restarts.
    if attempts is None or attempts > limit:
        logger.info("Authentication attempt throttled")
        raise ApplicationError(429, "auth_rate_limited", "Too many attempts. Try again later.")


def find_session(db: Session, secret: str | None, settings: Settings) -> AuthSession | None:
    if not secret or len(secret) != 43:
        return None
    now = datetime.now(UTC)
    return db.scalar(
        select(AuthSession)
        .where(
            AuthSession.token_digest == digest(secret),
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > now,
            AuthSession.last_seen_at > now - timedelta(seconds=settings.session_idle_seconds),
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )


def new_session(db: Session, user: User | None, settings: Settings) -> tuple[AuthSession, str]:
    now = datetime.now(UTC)
    secret = secrets.token_urlsafe(32)
    session = AuthSession(
        token_digest=digest(secret),
        user_id=user.id if user else None,
        created_at=now,
        last_seen_at=now,
        expires_at=now + timedelta(seconds=settings.session_absolute_seconds if user else 600),
    )
    db.execute(delete(AuthSession).where(AuthSession.expires_at <= now))
    db.add(session)
    return session, secret


def login(
    db: Session, email: str, password: str, previous: AuthSession, settings: Settings
) -> tuple[User, str]:
    user = db.scalar(select(User).where(func.lower(User.email) == email).with_for_update())
    credential = db.get(Credential, user.id) if user else None
    valid = verify_password(credential.password_hash if credential else DUMMY_HASH, password)
    if not valid or user is None or not user.active or credential is None:
        db.rollback()
        logger.info("Login rejected")
        raise ApplicationError(401, "invalid_credentials", "Email or password is incorrect.")
    if hasher.check_needs_rehash(credential.password_hash):
        credential.password_hash = hasher.hash(password)
        credential.updated_at = datetime.now(UTC)
    previous.revoked_at = datetime.now(UTC)
    _, secret = new_session(db, user, settings)
    db.commit()
    logger.info("Login succeeded")
    return user, secret
