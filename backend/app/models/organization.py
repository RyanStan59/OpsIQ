import uuid

from sqlalchemy import ForeignKey, Index, String, Text, func, true
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IdentityTimestampMixin


class Role(IdentityTimestampMixin, Base):
    __tablename__ = "roles"

    name: Mapped[str] = mapped_column(String(100), unique=True)


class Department(IdentityTimestampMixin, Base):
    __tablename__ = "departments"

    name: Mapped[str] = mapped_column(String(100), unique=True)


class Location(IdentityTimestampMixin, Base):
    __tablename__ = "locations"

    name: Mapped[str] = mapped_column(String(100), unique=True)
    address: Mapped[str | None] = mapped_column(Text)


class User(IdentityTimestampMixin, Base):
    __tablename__ = "users"

    full_name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(320))
    role_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("roles.id", ondelete="RESTRICT"), index=True
    )
    department_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT"), index=True
    )
    active: Mapped[bool] = mapped_column(default=True, server_default=true())

    # Email addresses are treated as case-insensitive business identifiers.
    __table_args__ = (Index("uq_users_email_lower", func.lower(email), unique=True),)
