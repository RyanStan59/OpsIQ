import hmac
from datetime import UTC, datetime
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import Depends, Request
from fastapi.security import APIKeyCookie
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import ApplicationError
from app.db.session import get_db
from app.models.auth import AuthSession
from app.models.organization import User
from app.schemas.auth import CurrentUser
from app.services.auth import csrf_token, find_session

cookie_scheme = APIKeyCookie(
    name="opsiq_session",
    auto_error=False,
    description="HttpOnly session; production cookie name is __Host-opsiq_session.",
)


def settings_for(request: Request) -> Settings:
    return request.app.state.settings  # type: ignore[no-any-return]


def require_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin is None and request.headers.get("referer"):
        reference = urlsplit(request.headers["referer"])
        origin = f"{reference.scheme}://{reference.netloc}"
    if origin not in settings_for(request).cors_origins:
        raise ApplicationError(403, "csrf_rejected", "Request origin or CSRF token is invalid.")


def require_csrf(request: Request, secret: str) -> None:
    require_origin(request)
    supplied = request.headers.get("x-csrf-token", "")
    if len(supplied) != 64 or not hmac.compare_digest(supplied, csrf_token(secret)):
        raise ApplicationError(403, "csrf_rejected", "Request origin or CSRF token is invalid.")


def session_for(request: Request, db: Session) -> tuple[AuthSession, str]:
    settings = settings_for(request)
    secret = request.cookies.get(settings.session_cookie_name)
    session = find_session(db, secret, settings)
    if session is None or secret is None:
        raise ApplicationError(401, "authentication_required", "Sign in to continue.")
    return session, secret


def current_user(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    _cookie: Annotated[str | None, Depends(cookie_scheme)],
) -> CurrentUser:
    try:
        session, secret = session_for(request, db)
        user = db.scalar(select(User).where(User.id == session.user_id, User.active.is_(True)))
        if user is None:
            raise ApplicationError(401, "authentication_required", "Sign in to continue.")
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            require_csrf(request, secret)
        session.last_seen_at = datetime.now(UTC)
        result = CurrentUser.model_validate(user)
        db.commit()
        return result
    except SQLAlchemyError:
        db.rollback()
        raise ApplicationError(
            503, "database_unavailable", "Authentication service is unavailable."
        ) from None
