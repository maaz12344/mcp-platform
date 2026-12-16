from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ActionLogCreate(BaseModel):
    customer_id: UUID
    sale_id: UUID | None = None
    action_type: str = Field(min_length=1, max_length=100)
    summary: str = Field(min_length=1)
    performed_by: str = Field(default="api-user", max_length=100)
    metadata_json: dict[str, Any] | None = None


class ActionLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    customer_id: UUID
    sale_id: UUID | None
    action_type: str
    summary: str
    performed_by: str
    metadata_json: dict[str, Any] | None
    created_at: datetime
