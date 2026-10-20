import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.health import ApplicationHealth, DatabaseHealth, ErrorResponse

router = APIRouter(prefix="/health", tags=["Health"])
logger = logging.getLogger("opsiq.health")


@router.get("", response_model=ApplicationHealth)
def application_health() -> ApplicationHealth:
    """Liveness: the API can serve requests, independently of the database."""
    return ApplicationHealth()


@router.get("/db", response_model=DatabaseHealth, responses={503: {"model": ErrorResponse}})
def database_health(db: Annotated[Session, Depends(get_db)]) -> DatabaseHealth:
    """Readiness: a bounded, read-only query checks database connectivity."""
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        logger.warning("Database readiness check failed")
        raise HTTPException(status_code=503, detail="Database is unavailable.") from None
    return DatabaseHealth()
