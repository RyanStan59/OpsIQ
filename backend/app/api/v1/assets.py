import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.auth_dependencies import current_user
from app.db.session import get_db
from app.schemas.assets import AssetCreate, AssetPage, AssetRead
from app.schemas.health import ErrorResponse
from app.services.assets import create_asset, get_asset, list_assets

router = APIRouter(
    prefix="/assets",
    tags=["Assets"],
    dependencies=[Depends(current_user)],
    responses={code: {"model": ErrorResponse} for code in (401, 403, 404, 409, 422, 503)},
)
logger = logging.getLogger("opsiq.assets")


def _database_unavailable(db: Session) -> HTTPException:
    db.rollback()
    logger.warning("Asset request failed because the database operation failed")
    return HTTPException(status_code=503, detail="Asset service is unavailable.")


@router.post("", response_model=AssetRead, status_code=status.HTTP_201_CREATED)
def post_asset(data: AssetCreate, db: Annotated[Session, Depends(get_db)]) -> AssetRead:
    try:
        return create_asset(db, data)
    except SQLAlchemyError:
        raise _database_unavailable(db) from None


@router.get("", response_model=AssetPage)
def get_assets(
    db: Annotated[Session, Depends(get_db)],
    q: Annotated[str, Query(max_length=100)] = "",
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AssetPage:
    try:
        assets, total = list_assets(db, q=q, limit=limit, offset=offset)
        return AssetPage(items=assets, total=total, limit=limit, offset=offset)
    except SQLAlchemyError:
        raise _database_unavailable(db) from None


@router.get("/{asset_id}", response_model=AssetRead)
def get_asset_detail(asset_id: UUID, db: Annotated[Session, Depends(get_db)]) -> AssetRead:
    try:
        return AssetRead.model_validate(get_asset(db, asset_id))
    except SQLAlchemyError:
        raise _database_unavailable(db) from None
