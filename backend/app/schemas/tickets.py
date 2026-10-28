from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, computed_field

from app.services.ticket_lifecycle import TicketStatus, allowed_transitions


class TicketCategory(StrEnum):
    HARDWARE = "hardware"
    SOFTWARE = "software"
    ACCESS = "access"
    NETWORK = "network"
    OTHER = "other"


class TicketPriority(StrEnum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


EmailAddress = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_lower=True,
        min_length=3,
        max_length=320,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    ),
]


class TicketCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    requester_name: str = Field(min_length=2, max_length=200)
    requester_email: EmailAddress
    title: str = Field(min_length=4, max_length=160)
    description: str = Field(min_length=1, max_length=10_000)
    category: TicketCategory
    priority: TicketPriority = TicketPriority.NORMAL


class AssigneeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    active: bool


class TicketAssignmentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Required key: explicit null unassigns; an omitted value is a validation error.
    assignee_id: UUID | None


class TicketStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: TicketStatus


class TicketRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    ticket_number: int
    requester_name: str
    requester_email: str
    title: str
    description: str
    category: TicketCategory
    priority: TicketPriority
    status: TicketStatus
    created_at: datetime
    assignee_id: UUID | None = None
    assignee: AssigneeRead | None = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def allowed_statuses(self) -> tuple[TicketStatus, ...]:
        return allowed_transitions(self.status)


class TicketListResponse(BaseModel):
    items: list[TicketRead]
    total: int
    limit: int
    offset: int


class AssigneeListResponse(BaseModel):
    items: list[AssigneeRead]
    total: int
    limit: int
    offset: int


class TicketHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    sequence: int
    ticket_id: UUID
    change_type: Literal["assignment", "status"]
    old_value: str | None
    new_value: str | None
    actor_user_id: UUID | None
    created_at: datetime


class TicketHistoryResponse(BaseModel):
    items: list[TicketHistoryRead]
    total: int
    limit: int
    offset: int
