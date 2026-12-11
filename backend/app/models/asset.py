from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, IdentityTimestampMixin
from app.models.organization import Department, Location


class Asset(IdentityTimestampMixin, Base):
    __tablename__ = "assets"
    __table_args__ = (
        CheckConstraint("asset_tag ~ '^[A-Z0-9][A-Z0-9_-]{0,49}$'", name="tag_canonical"),
        CheckConstraint("name ~ '[^[:space:]]'", name="name_nonblank"),
        CheckConstraint(
            "category IN ('laptop', 'desktop', 'monitor', 'mobile_device', "
            "'network_device', 'printer', 'other_hardware')",
            name="category_valid",
        ),
        CheckConstraint("status = 'in_stock'", name="status_valid"),
        CheckConstraint(
            "serial_number IS NULL OR serial_number ~ '[^[:space:]]'",
            name="serial_nonblank",
        ),
        Index("ix_assets_created_at_id", "created_at", "id"),
    )

    asset_tag: Mapped[str] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(160))
    category: Mapped[str] = mapped_column(String(20))
    department_id: Mapped[UUID] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"), index=True
    )
    location_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT"), index=True
    )
    serial_number: Mapped[str | None] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(20), default="in_stock", server_default="in_stock")
    department: Mapped[Department] = relationship(lazy="joined")
    location: Mapped[Location | None] = relationship(lazy="joined")
