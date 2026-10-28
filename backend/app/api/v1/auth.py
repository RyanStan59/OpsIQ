from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.auth_dependencies import (
    current_user,
    require_csrf,
    require_origin,
    session_for,
    settings_for,
)
from app.core.errors import ApplicationError
from app.db.session import get_db
from app.schemas.auth import CsrfResponse, CurrentUser, LoginInput
from app.services.auth import csrf_token, find_session, login, new_session, throttle

router = APIRouter(prefix="/auth", tags=["Authentication"])


def set_session_cookie(request: Request, response: Response, secret: str, lifetime: int) -> None:
    settings = settings_for(request)
    response.set_cookie(
        settings.session_cookie_name,
        secret,
        max_age=lifetime,
        httponly=True,
        secure=settings.app_env == "production",
        samesite="lax",
        path="/",
    )


def unavailable(db: Session) -> ApplicationError:
    db.rollback()
    return ApplicationError(503, "database_unavailable", "Authentication service is unavailable.")


@router.get("/csrf", response_model=CsrfResponse)
def get_csrf(
    request: Request, response: Response, db: Annotated[Session, Depends(get_db)]
) -> CsrfResponse:
    require_origin(request)
    settings = settings_for(request)
    try:
        throttle(db, f"bootstrap:{request.client.host if request.client else 'unknown'}", 60)
        secret = request.cookies.get(settings.session_cookie_name)
        session = find_session(db, secret, settings)
        if session is None:
            _, secret = new_session(db, None, settings)
            db.commit()
            set_session_cookie(request, response, secret, 600)
        else:
            db.commit()
        assert secret is not None
        return CsrfResponse(csrf_token=csrf_token(secret))
    except SQLAlchemyError:
        raise unavailable(db) from None


@router.post("/login", response_model=CurrentUser)
def post_login(
    body: LoginInput, request: Request, response: Response, db: Annotated[Session, Depends(get_db)]
) -> CurrentUser:
    require_origin(request)
    settings = settings_for(request)
    try:
        throttle(
            db,
            f"login-ip:{request.client.host if request.client else 'unknown'}",
            settings.login_ip_limit,
        )
        throttle(db, f"login-account:{body.email}", settings.login_account_limit)
        session, secret = session_for(request, db)
        require_csrf(request, secret)
        user, new_secret = login(
            db, body.email, body.password.get_secret_value(), session, settings
        )
        set_session_cookie(request, response, new_secret, settings.session_absolute_seconds)
        return CurrentUser.model_validate(user)
    except SQLAlchemyError:
        raise unavailable(db) from None


@router.get("/me", response_model=CurrentUser)
def get_me(user: Annotated[CurrentUser, Depends(current_user)]) -> CurrentUser:
    return user


@router.post("/logout", status_code=204)
def post_logout(request: Request, db: Annotated[Session, Depends(get_db)]) -> Response:
    try:
        # Also permits revocation of a pre-login session or a now-inactive user's session.
        session, secret = session_for(request, db)
        require_csrf(request, secret)
        session.revoked_at = datetime.now(UTC)
        db.commit()
        response = Response(status_code=204)
        settings = settings_for(request)
        response.delete_cookie(
            settings.session_cookie_name,
            path="/",
            httponly=True,
            secure=settings.app_env == "production",
            samesite="lax",
        )
        return response
    except SQLAlchemyError:
        raise unavailable(db) from None
