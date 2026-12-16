from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

SaleStatus = Literal["pending", "completed", "refunded", "cancelled"]


class SaleCreate(BaseModel):
    customer_id: UUID
    product_name: str = Field(min_length=1, max_length=200)
    category: str = Field(default="software", min_length=1, max_length=100)
    quantity: int = Field(default=1, ge=1)
    unit_price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    currency: str = Field(default="USD", min_length=3, max_length=10)
    status: SaleStatus = "completed"
    sale_date: datetime | None = None
    notes: str | None = None


class SaleUpdate(BaseModel):
    product_name: str | None = Field(default=None, min_length=1, max_length=200)
    category: str | None = Field(default=None, min_length=1, max_length=100)
    quantity: int | None = Field(default=None, ge=1)
    unit_price: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    status: SaleStatus | None = None
    notes: str | None = None


class SaleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    customer_id: UUID
    order_number: str
    product_name: str
    category: str
    quantity: int
    unit_price: Decimal
    total_amount: Decimal
    currency: str
    status: str
    sale_date: datetime
    notes: str | None
    created_at: datetime
    updated_at: datetime


class TopCustomerMetric(BaseModel):
    customer_id: UUID
    name: str
    company: str | None
    email: str
    order_count: int
    total_spent: Decimal


class SalesAnalyticsResponse(BaseModel):
    total_revenue: Decimal
    total_orders: int
    completed_orders: int
    pending_orders: int
    refunded_orders: int
    average_order_value: Decimal
    revenue_by_category: dict[str, Decimal]
    orders_by_status: dict[str, int]
    top_customers: list[TopCustomerMetric]
