from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.dependencies import get_db
from app.schemas.sale import SaleCreate, SaleResponse, SaleUpdate, SalesAnalyticsResponse
from app.services import customer_service, sales_service

router = APIRouter(prefix="/sales", tags=["sales"])


@router.get("", response_model=list[SaleResponse])
async def list_sales(
    customer_id: UUID | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    category: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    return await sales_service.list_sales(
        db,
        customer_id=customer_id,
        status=status_filter,
        category=category,
        limit=limit,
        offset=offset,
    )


@router.get("/analytics", response_model=SalesAnalyticsResponse)
async def sales_analytics(db: AsyncSession = Depends(get_db)):
    return await sales_service.get_sales_analytics(db)


@router.post("", response_model=SaleResponse, status_code=status.HTTP_201_CREATED)
async def create_sale(payload: SaleCreate, db: AsyncSession = Depends(get_db)):
    customer = await customer_service.get_customer(db, payload.customer_id)
    if customer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")
    return await sales_service.create_sale(db, payload)


@router.get("/{sale_id}", response_model=SaleResponse)
async def get_sale(sale_id: UUID, db: AsyncSession = Depends(get_db)):
    sale = await sales_service.get_sale(db, sale_id)
    if sale is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sale not found.")
    return sale


@router.patch("/{sale_id}", response_model=SaleResponse)
async def update_sale(
    sale_id: UUID,
    payload: SaleUpdate,
    db: AsyncSession = Depends(get_db),
):
    sale = await sales_service.get_sale(db, sale_id)
    if sale is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sale not found.")
    return await sales_service.update_sale(db, sale, payload)


@router.delete("/{sale_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_sale(sale_id: UUID, db: AsyncSession = Depends(get_db)):
    sale = await sales_service.get_sale(db, sale_id)
    if sale is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sale not found.")
    await sales_service.delete_sale(db, sale)
