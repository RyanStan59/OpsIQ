from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    Identity,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, IdentityTimestampMixin
from app.models.organization import User


class Ticket(IdentityTimestampMixin, Base):
    __tablename__ = "tickets"
    __table_args__ = (
        CheckConstraint(
            "category IN ('hardware', 'software', 'access', 'network', 'other')",
            name="category_valid",
        ),
        CheckConstraint("priority IN ('low', 'normal', 'high', 'urgent')", name="priority_valid"),
        CheckConstraint(
            "status IN ('open', 'in_progress', 'waiting', 'resolved', 'closed')",
            name="status_valid",
        ),
        Index("ix_tickets_created_at", "created_at"),
    )

    ticket_number: Mapped[int] = mapped_column(Integer, Identity(always=True), unique=True)
    requester_name: Mapped[str] = mapped_column(String(200))
    requester_email: Mapped[str] = mapped_column(String(320))
    title: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(20))
    priority: Mapped[str] = mapped_column(String(20), default="normal", server_default="normal")
    status: Mapped[str] = mapped_column(
        String(20), default="open", server_default="open", index=True
    )
    assignee_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), index=True
    )
    assignee: Mapped[User | None] = relationship(lazy="selectin")


class TicketHistory(IdentityTimestampMixin, Base):
    """Immutable snapshots; UUIDs are stored as values, not mutable user profiles."""

    __tablename__ = "ticket_history"
    __table_args__ = (
        CheckConstraint("change_type IN ('assignment', 'status')", name="change_type_valid"),
        CheckConstraint("old_value IS DISTINCT FROM new_value", name="actual_change"),
        CheckConstraint("actor_user_id IS NULL", name="actor_unattributed"),
        CheckConstraint(
            "change_type <> 'status' OR (old_value IS NOT NULL AND new_value IS NOT NULL "
            "AND old_value IN ('open', 'in_progress', 'waiting', 'resolved', 'closed') "
            "AND new_value IN ('open', 'in_progress', 'waiting', 'resolved', 'closed'))",
            name="status_values_valid",
        ),
        Index("ix_ticket_history_ticket_sequence", "ticket_id", "sequence"),
    )

    sequence: Mapped[int] = mapped_column(BigInteger, Identity(always=True), unique=True)
    ticket_id: Mapped[UUID] = mapped_column(ForeignKey("tickets.id", ondelete="RESTRICT"))
    change_type: Mapped[str] = mapped_column(String(20))
    old_value: Mapped[str | None] = mapped_column(String(36))
    new_value: Mapped[str | None] = mapped_column(String(36))
    # No authenticated identity exists. A later auth slice must explicitly change this contract.
    actor_user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
