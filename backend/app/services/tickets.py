from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ApplicationError
from app.models.organization import User
from app.models.ticket import Ticket, TicketHistory
from app.schemas.tickets import TicketCreate, TicketRead
from app.services.ticket_lifecycle import TicketStatus, allowed_transitions


def create_ticket(db: Session, ticket_data: TicketCreate) -> Ticket:
    ticket = Ticket(**ticket_data.model_dump())
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


def list_tickets(db: Session, *, limit: int, offset: int) -> tuple[list[Ticket], int]:
    statement = (
        select(Ticket)
        .order_by(Ticket.created_at.desc(), Ticket.ticket_number.desc())
        .limit(limit)
        .offset(offset)
    )
    tickets = list(db.scalars(statement).all())
    total = db.scalar(select(func.count()).select_from(Ticket)) or 0
    return tickets, total


def get_ticket(db: Session, ticket_id: UUID, *, lock: bool = False) -> Ticket:
    statement = select(Ticket).where(Ticket.id == ticket_id)
    if lock:
        # Refresh after waiting for another writer: rules/history must use the latest row.
        statement = statement.with_for_update().execution_options(populate_existing=True)
    ticket = db.scalar(statement)
    if ticket is None:
        raise ApplicationError(404, "ticket_not_found", "Ticket not found.")
    return ticket


def list_assignees(db: Session, *, search: str, limit: int, offset: int) -> tuple[list[User], int]:
    filters = [User.active.is_(True), User.full_name.icontains(search, autoescape=True)]
    users = list(
        db.scalars(
            select(User)
            .where(*filters)
            .order_by(User.full_name, User.id)
            .limit(limit)
            .offset(offset)
        ).all()
    )
    total = db.scalar(select(func.count()).select_from(User).where(*filters)) or 0
    return users, total


def _save_change(
    db: Session,
    ticket: Ticket,
    change_type: str,
    old_value: str | None,
    new_value: str | None,
    actor_user_id: UUID,
) -> TicketRead:
    db.add(
        TicketHistory(
            ticket_id=ticket.id,
            change_type=change_type,
            old_value=old_value,
            new_value=new_value,
            actor_user_id=actor_user_id,
        )
    )
    db.flush()
    # Validate the response before committing; no lazy read after a successful commit.
    result = TicketRead.model_validate(ticket)
    db.commit()
    return result


def assign_ticket(
    db: Session, ticket_id: UUID, assignee_id: UUID | None, *, actor_user_id: UUID
) -> TicketRead:
    ticket = get_ticket(db, ticket_id, lock=True)
    if ticket.status == TicketStatus.CLOSED:
        raise ApplicationError(409, "ticket_closed", "Closed tickets cannot change assignment.")
    user = None
    if assignee_id is not None:
        # A shared row lock prevents deactivation/deletion between validation and commit.
        user = db.scalar(
            select(User)
            .where(User.id == assignee_id)
            .with_for_update(read=True)
            .execution_options(populate_existing=True)
        )
        if user is None or not user.active:
            raise ApplicationError(
                422, "invalid_assignee", "Assignee must be an existing active user."
            )
    if ticket.assignee_id == assignee_id:
        result = TicketRead.model_validate(ticket)
        db.commit()  # An idempotent assignment releases the lock without adding history.
        return result
    previous = str(ticket.assignee_id) if ticket.assignee_id else None
    ticket.assignee_id = assignee_id
    ticket.assignee = user
    return _save_change(
        db, ticket, "assignment", previous, str(assignee_id) if assignee_id else None, actor_user_id
    )


def change_ticket_status(
    db: Session, ticket_id: UUID, status: TicketStatus, *, actor_user_id: UUID
) -> TicketRead:
    ticket = get_ticket(db, ticket_id, lock=True)
    if status not in allowed_transitions(ticket.status):
        raise ApplicationError(
            409, "transition_not_allowed", "This status transition is not allowed."
        )
    previous = ticket.status
    ticket.status = status
    return _save_change(db, ticket, "status", previous, status, actor_user_id)


def list_ticket_history(
    db: Session, ticket_id: UUID, *, limit: int, offset: int
) -> tuple[list[TicketHistory], int]:
    get_ticket(db, ticket_id)
    condition = TicketHistory.ticket_id == ticket_id
    items = list(
        db.scalars(
            select(TicketHistory)
            .where(condition)
            .order_by(TicketHistory.sequence.desc())
            .limit(limit)
            .offset(offset)
        ).all()
    )
    total = db.scalar(select(func.count()).select_from(TicketHistory).where(condition)) or 0
    return items, total
