from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr

from app.schemas.tickets import EmailAddress


class LoginInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailAddress
    # Do not strip or normalize passwords. A legacy short password still gets generic 401.
    password: SecretStr = Field(min_length=1, max_length=128)


class CurrentUser(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str


class CsrfResponse(BaseModel):
    csrf_token: str
