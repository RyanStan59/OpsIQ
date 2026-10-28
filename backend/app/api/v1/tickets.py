import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.auth_dependencies import current_user
from app.db.session import get_db
from app.schemas.auth import CurrentUser
from app.schemas.health import ErrorResponse
from app.schemas.tickets import (
    AssigneeListResponse,
    AssigneeRead,
    TicketAssignmentUpdate,
    TicketCreate,
    TicketHistoryRead,
    TicketHistoryResponse,
    TicketListResponse,
    TicketRead,
    TicketStatusUpdate,
)
from app.services.tickets import (
    assign_ticket,
    change_ticket_status,
    create_ticket,
    get_ticket,
    list_assignees,
    list_ticket_history,
    list_tickets,
)

router = APIRouter(
    prefix="/tickets",
    tags=["Service tickets"],
    dependencies=[Depends(current_user)],
    responses={code: {"model": ErrorResponse} for code in (401, 403, 404, 409, 422, 503)},
)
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
        return TicketListResponse(items=tickets, total=total, limit=limit, offset=offset)
    except SQLAlchemyError:
        raise _database_unavailable(db) from None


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


@router.get("/assignees", response_model=AssigneeListResponse)
def get_assignees(
    db: Annotated[Session, Depends(get_db)],
    search: Annotated[str, Query(max_length=100)] = "",
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> AssigneeListResponse:
    """Search active users by name; no email, role, or department data is returned."""
    try:
        users, total = list_assignees(db, search=search.strip(), limit=limit, offset=offset)
        return AssigneeListResponse(
            items=[AssigneeRead.model_validate(user) for user in users],
            total=total,
            limit=limit,
            offset=offset,
        )
    except SQLAlchemyError:
        raise _database_unavailable(db) from None


@router.get("/{ticket_id}", response_model=TicketRead)
def get_ticket_detail(ticket_id: UUID, db: Annotated[Session, Depends(get_db)]) -> TicketRead:
    try:
        return TicketRead.model_validate(get_ticket(db, ticket_id))
    except SQLAlchemyError:
        raise _database_unavailable(db) from None


@router.patch("/{ticket_id}/assignment", response_model=TicketRead)
def patch_ticket_assignment(
    ticket_id: UUID,
    update: TicketAssignmentUpdate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[CurrentUser, Depends(current_user)],
) -> TicketRead:
    try:
        return assign_ticket(db, ticket_id, update.assignee_id, actor_user_id=user.id)
    except SQLAlchemyError:
        raise _database_unavailable(db) from None


@router.patch("/{ticket_id}/status", response_model=TicketRead)
def patch_ticket_status(
    ticket_id: UUID,
    update: TicketStatusUpdate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[CurrentUser, Depends(current_user)],
) -> TicketRead:
    try:
        return change_ticket_status(db, ticket_id, update.status, actor_user_id=user.id)
    except SQLAlchemyError:
        raise _database_unavailable(db) from None


@router.get("/{ticket_id}/history", response_model=TicketHistoryResponse)
def get_history(
    ticket_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TicketHistoryResponse:
    try:
        items, total = list_ticket_history(db, ticket_id, limit=limit, offset=offset)
        return TicketHistoryResponse(
            items=[TicketHistoryRead.model_validate(item) for item in items],
            total=total,
            limit=limit,
            offset=offset,
        )
    except SQLAlchemyError:
        raise _database_unavailable(db) from None
