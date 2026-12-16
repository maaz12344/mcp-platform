from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.dependencies import get_db
from app.schemas.action_log import ActionLogCreate, ActionLogResponse
from app.schemas.customer import (
    CustomerCreate,
    CustomerResponse,
    CustomerSummary,
    CustomerUpdate,
)
from app.services import customer_service

router = APIRouter(prefix="/customers", tags=["customers"])


@router.get("", response_model=list[CustomerSummary])
async def list_customers(
    q: str | None = Query(default=None, description="Search by name, email, or company"),
    status_filter: str | None = Query(default=None, alias="status"),
    segment: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    return await customer_service.list_customers(
        db,
        query=q,
        status=status_filter,
        segment=segment,
        limit=limit,
        offset=offset,
    )


@router.post("", response_model=CustomerResponse, status_code=status.HTTP_201_CREATED)
async def create_customer(payload: CustomerCreate, db: AsyncSession = Depends(get_db)):
    existing = await customer_service.get_customer_by_email(db, payload.email)
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Customer with this email already exists.",
        )
    return await customer_service.create_customer(db, payload)


@router.get("/needing-action")
async def customers_needing_action(db: AsyncSession = Depends(get_db)):
    return await customer_service.find_customers_needing_action(db)


@router.get("/{customer_id}", response_model=CustomerResponse)
async def get_customer(customer_id: UUID, db: AsyncSession = Depends(get_db)):
    customer = await customer_service.get_customer(db, customer_id)
    if customer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")
    return customer


@router.patch("/{customer_id}", response_model=CustomerResponse)
async def update_customer(
    customer_id: UUID,
    payload: CustomerUpdate,
    db: AsyncSession = Depends(get_db),
):
    customer = await customer_service.get_customer(db, customer_id)
    if customer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")
    return await customer_service.update_customer(db, customer, payload)


@router.delete("/{customer_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_customer(customer_id: UUID, db: AsyncSession = Depends(get_db)):
    customer = await customer_service.get_customer(db, customer_id)
    if customer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")
    await customer_service.delete_customer(db, customer)


@router.get("/{customer_id}/actions", response_model=list[ActionLogResponse])
async def list_customer_actions(customer_id: UUID, db: AsyncSession = Depends(get_db)):
    customer = await customer_service.get_customer(db, customer_id)
    if customer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")
    return await customer_service.list_customer_actions(db, customer_id)


@router.post("/{customer_id}/actions", response_model=ActionLogResponse, status_code=status.HTTP_201_CREATED)
async def create_customer_action(
    customer_id: UUID,
    payload: ActionLogCreate,
    db: AsyncSession = Depends(get_db),
):
    customer = await customer_service.get_customer(db, customer_id)
    if customer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")
    if payload.customer_id != customer_id:
        payload = payload.model_copy(update={"customer_id": customer_id})
    return await customer_service.log_customer_action(db, payload)
