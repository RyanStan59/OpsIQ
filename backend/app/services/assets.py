from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ApplicationError
from app.models.asset import Asset
from app.models.organization import Department, Location
from app.schemas.assets import AssetCreate, AssetRead


def _invalid_reference() -> ApplicationError:
    return ApplicationError(
        422, "invalid_asset_reference", "Department or location does not exist."
    )


def create_asset(db: Session, data: AssetCreate) -> AssetRead:
    department = db.get(Department, data.department_id)
    location = db.get(Location, data.location_id) if data.location_id is not None else None
    if department is None or (data.location_id is not None and location is None):
        raise _invalid_reference()
    asset = Asset(**data.model_dump(), department=department, location=location)
    db.add(asset)
    try:
        db.flush()
        result = AssetRead.model_validate(asset)
        db.commit()
        return result
    except IntegrityError as exc:
        db.rollback()
        # Match named constraints, never expose or parse database error messages.
        constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
        if constraint == "uq_assets_asset_tag":
            raise ApplicationError(
                409, "asset_tag_exists", "An asset with this tag already exists."
            ) from None
        if constraint in {"fk_assets_department_id_departments", "fk_assets_location_id_locations"}:
            raise _invalid_reference() from None
        raise


def get_asset(db: Session, asset_id: UUID) -> Asset:
    asset = db.scalar(select(Asset).where(Asset.id == asset_id))
    if asset is None:
        raise ApplicationError(404, "asset_not_found", "Asset not found.")
    return asset


def list_assets(db: Session, *, q: str, limit: int, offset: int) -> tuple[list[Asset], int]:
    search = q.strip()
    filters = []
    if search:
        filters.append(
            or_(
                Asset.asset_tag.icontains(search, autoescape=True),
                Asset.name.icontains(search, autoescape=True),
            )
        )
    statement = (
        select(Asset)
        .where(*filters)
        .order_by(Asset.created_at.desc(), Asset.id.desc())
        .limit(limit)
        .offset(offset)
    )
    assets = list(db.scalars(statement).all())
    total = db.scalar(select(func.count()).select_from(Asset).where(*filters)) or 0
    return assets, total
