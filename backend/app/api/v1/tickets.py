import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.tickets import TicketCreate, TicketListResponse, TicketRead
from app.services.tickets import create_ticket, list_tickets

router = APIRouter(prefix="/tickets", tags=["Service tickets"])
logger = logging.getLogger("opsiq.tickets")


def _database_unavailable(db: Session) -> HTTPException:
    db.rollback()
    logger.warning("Ticket request failed because the database operation failed")
    return HTTPException(status_code=503, detail="Ticket service is unavailable.")


@router.get("", response_model=TicketListResponse)
def get_tickets(
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TicketListResponse:
    try:
        tickets, total = list_tickets(db, limit=limit, offset=offset)
    except SQLAlchemyError:
        raise _database_unavailable(db) from None
    return TicketListResponse(items=tickets, total=total, limit=limit, offset=offset)


@router.post("", response_model=TicketRead, status_code=status.HTTP_201_CREATED)
def post_ticket(
    ticket_data: TicketCreate,
    db: Annotated[Session, Depends(get_db)],
) -> TicketRead:
    try:
        ticket = create_ticket(db, ticket_data)
        return TicketRead.model_validate(ticket)
    except SQLAlchemyError:
        raise _database_unavailable(db) from None
