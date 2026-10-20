from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.ticket import Ticket
from app.schemas.tickets import TicketCreate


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
