from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

CustomerSegment = Literal["enterprise", "mid_market", "smb", "starter"]
CustomerStatus = Literal["active", "inactive", "at_risk", "churned"]


class CustomerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=50)
    company: str | None = Field(default=None, max_length=150)
    segment: CustomerSegment = "smb"
    status: CustomerStatus = "active"
    notes: str | None = None


class CustomerUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=50)
    company: str | None = Field(default=None, max_length=150)
    segment: CustomerSegment | None = None
    status: CustomerStatus | None = None
    notes: str | None = None


class CustomerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    email: EmailStr
    phone: str | None
    company: str | None
    segment: str
    status: str
    notes: str | None
    created_at: datetime
    updated_at: datetime


class CustomerSummary(CustomerResponse):
    total_orders: int = 0
    total_spent: Decimal = Decimal("0.00")
    last_sale_date: datetime | None = None
