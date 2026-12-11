from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator


class AssetCategory(StrEnum):
    LAPTOP = "laptop"
    DESKTOP = "desktop"
    MONITOR = "monitor"
    MOBILE_DEVICE = "mobile_device"
    NETWORK_DEVICE = "network_device"
    PRINTER = "printer"
    OTHER_HARDWARE = "other_hardware"


SerialNumber = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
]


class AssetCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    asset_tag: str = Field(min_length=1, max_length=50, pattern=r"^[A-Z0-9][A-Z0-9_-]{0,49}$")
    name: str = Field(min_length=1, max_length=160)
    category: AssetCategory
    department_id: UUID
    location_id: UUID | None = None
    serial_number: SerialNumber | None = None

    @field_validator("asset_tag", mode="before")
    @classmethod
    def normalize_tag(cls, value: object) -> object:
        return value.strip().upper() if isinstance(value, str) else value


class AssetReference(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str


class AssetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    asset_tag: str
    name: str
    category: AssetCategory
    department_id: UUID
    location_id: UUID | None
    serial_number: str | None
    status: Literal["in_stock"]
    created_at: datetime
    department: AssetReference
    location: AssetReference | None


class AssetPage(BaseModel):
    items: list[AssetRead]
    total: int
    limit: int
    offset: int
