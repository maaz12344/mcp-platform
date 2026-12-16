import uuid
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.customer import Customer
from app.models.sale import Sale
from app.schemas.sale import SaleCreate, SaleUpdate, SalesAnalyticsResponse, TopCustomerMetric


def _generate_order_number() -> str:
    return f"ORD-{uuid.uuid4().hex[:8].upper()}"


async def list_sales(
    db: AsyncSession,
    *,
    customer_id: UUID | None = None,
    status: str | None = None,
    category: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Sale]:
    stmt = select(Sale).order_by(Sale.sale_date.desc()).limit(limit).offset(offset)
    if customer_id:
        stmt = stmt.where(Sale.customer_id == customer_id)
    if status:
        stmt = stmt.where(Sale.status == status)
    if category:
        stmt = stmt.where(Sale.category == category)

    return list((await db.execute(stmt)).scalars().all())


async def get_sale(db: AsyncSession, sale_id: UUID) -> Sale | None:
    result = await db.execute(select(Sale).where(Sale.id == sale_id))
    return result.scalar_one_or_none()


async def create_sale(db: AsyncSession, payload: SaleCreate) -> Sale:
    total_amount = (Decimal(payload.quantity) * payload.unit_price).quantize(Decimal("0.01"))
    sale = Sale(
        customer_id=payload.customer_id,
        order_number=_generate_order_number(),
        product_name=payload.product_name,
        category=payload.category,
        quantity=payload.quantity,
        unit_price=payload.unit_price,
        total_amount=total_amount,
        currency=payload.currency.upper(),
        status=payload.status,
        sale_date=payload.sale_date or datetime.now(timezone.utc),
        notes=payload.notes,
    )
    db.add(sale)
    await db.commit()
    await db.refresh(sale)
    return sale


async def update_sale(db: AsyncSession, sale: Sale, payload: SaleUpdate) -> Sale:
    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        setattr(sale, field, value)

    if "quantity" in data or "unit_price" in data:
        sale.total_amount = (Decimal(sale.quantity) * Decimal(sale.unit_price)).quantize(Decimal("0.01"))

    await db.commit()
    await db.refresh(sale)
    return sale


async def delete_sale(db: AsyncSession, sale: Sale) -> None:
    await db.delete(sale)
    await db.commit()


async def get_sales_analytics(db: AsyncSession) -> SalesAnalyticsResponse:
    """Compute overall revenue, order counts, breakdowns, and top customers."""
    all_sales = list((await db.execute(select(Sale))).scalars().all())

    total_orders = len(all_sales)
    completed_sales = [s for s in all_sales if s.status == "completed"]
    pending_orders = sum(1 for s in all_sales if s.status == "pending")
    refunded_orders = sum(1 for s in all_sales if s.status == "refunded")

    total_revenue = sum((Decimal(s.total_amount) for s in completed_sales), Decimal("0.00"))
    avg_order_value = (
        (total_revenue / len(completed_sales)).quantize(Decimal("0.01"))
        if completed_sales
        else Decimal("0.00")
    )

    revenue_by_category: dict[str, Decimal] = {}
    for sale in completed_sales:
        revenue_by_category[sale.category] = (
            revenue_by_category.get(sale.category, Decimal("0.00")) + Decimal(sale.total_amount)
        )

    orders_by_status: dict[str, int] = {}
    for sale in all_sales:
        orders_by_status[sale.status] = orders_by_status.get(sale.status, 0) + 1

    top_rows = (
        await db.execute(
            select(
                Customer.id,
                Customer.name,
                Customer.company,
                Customer.email,
                func.count(Sale.id).label("order_count"),
                func.coalesce(func.sum(Sale.total_amount), 0).label("total_spent"),
            )
            .join(Sale, Sale.customer_id == Customer.id)
            .where(Sale.status == "completed")
            .group_by(Customer.id)
            .order_by(func.sum(Sale.total_amount).desc())
            .limit(5)
        )
    ).all()

    top_customers = [
        TopCustomerMetric(
            customer_id=row.id,
            name=row.name,
            company=row.company,
            email=row.email,
            order_count=int(row.order_count),
            total_spent=Decimal(str(row.total_spent)),
        )
        for row in top_rows
    ]

    return SalesAnalyticsResponse(
        total_revenue=total_revenue,
        total_orders=total_orders,
        completed_orders=len(completed_sales),
        pending_orders=pending_orders,
        refunded_orders=refunded_orders,
        average_order_value=avg_order_value,
        revenue_by_category=revenue_by_category,
        orders_by_status=orders_by_status,
        top_customers=top_customers,
    )
