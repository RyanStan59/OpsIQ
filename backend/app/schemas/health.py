from typing import Literal

from pydantic import BaseModel


class ApplicationHealth(BaseModel):
    status: Literal["ok"] = "ok"
    service: str = "opsiq-api"
    version: str = "0.1.0"


class DatabaseHealth(BaseModel):
    status: Literal["ok"] = "ok"
    database: Literal["connected"] = "connected"


class ErrorDetail(BaseModel):
    code: str
    message: str
    request_id: str


class ErrorResponse(BaseModel):
    error: ErrorDetail
