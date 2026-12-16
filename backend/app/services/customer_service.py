from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.action_log import CustomerActionLog
from app.models.customer import Customer
from app.models.sale import Sale
from app.schemas.action_log import ActionLogCreate
from app.schemas.customer import CustomerCreate, CustomerSummary, CustomerUpdate


async def list_customers(
    db: AsyncSession,
    *,
    query: str | None = None,
    status: str | None = None,
    segment: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[CustomerSummary]:
    """List customers with aggregated order count and total spend."""
    stmt = (
        select(
            Customer,
            func.count(Sale.id).label("total_orders"),
            func.coalesce(func.sum(Sale.total_amount), 0).label("total_spent"),
            func.max(Sale.sale_date).label("last_sale_date"),
        )
        .outerjoin(Sale, (Sale.customer_id == Customer.id) & (Sale.status == "completed"))
        .group_by(Customer.id)
        .order_by(Customer.created_at.desc())
        .limit(limit)
        .offset(offset)
    )

    if query:
        pattern = f"%{query.strip()}%"
        stmt = stmt.where(
            or_(
                Customer.name.ilike(pattern),
                Customer.email.ilike(pattern),
                Customer.company.ilike(pattern),
            )
        )
    if status:
        stmt = stmt.where(Customer.status == status)
    if segment:
        stmt = stmt.where(Customer.segment == segment)

    rows = (await db.execute(stmt)).all()
    summaries: list[CustomerSummary] = []
    for customer, total_orders, total_spent, last_sale_date in rows:
        summaries.append(
            CustomerSummary(
                id=customer.id,
                name=customer.name,
                email=customer.email,
                phone=customer.phone,
                company=customer.company,
                segment=customer.segment,
                status=customer.status,
                notes=customer.notes,
                created_at=customer.created_at,
                updated_at=customer.updated_at,
                total_orders=int(total_orders or 0),
                total_spent=Decimal(str(total_spent or "0.00")),
                last_sale_date=last_sale_date,
            )
        )
    return summaries


async def get_customer(db: AsyncSession, customer_id: UUID) -> Customer | None:
    result = await db.execute(select(Customer).where(Customer.id == customer_id))
    return result.scalar_one_or_none()


async def get_customer_by_email(db: AsyncSession, email: str) -> Customer | None:
    result = await db.execute(select(Customer).where(Customer.email == email))
    return result.scalar_one_or_none()


async def create_customer(db: AsyncSession, payload: CustomerCreate) -> Customer:
    customer = Customer(**payload.model_dump())
    db.add(customer)
    await db.commit()
    await db.refresh(customer)
    return customer


async def update_customer(
    db: AsyncSession,
    customer: Customer,
    payload: CustomerUpdate,
) -> Customer:
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(customer, field, value)
    await db.commit()
    await db.refresh(customer)
    return customer


async def delete_customer(db: AsyncSession, customer: Customer) -> None:
    await db.delete(customer)
    await db.commit()


async def log_customer_action(
    db: AsyncSession,
    payload: ActionLogCreate,
) -> CustomerActionLog:
    """Persist an action log entry for a customer (and optional sale)."""
    entry = CustomerActionLog(**payload.model_dump())
    db.add(entry)
    await db.commit()
    await db.refresh(entry)
    return entry


async def list_customer_actions(
    db: AsyncSession,
    customer_id: UUID,
    limit: int = 25,
) -> list[CustomerActionLog]:
    stmt = (
        select(CustomerActionLog)
        .where(CustomerActionLog.customer_id == customer_id)
        .order_by(CustomerActionLog.created_at.desc())
        .limit(limit)
    )
    return list((await db.execute(stmt)).scalars().all())


async def find_customers_needing_action(
    db: AsyncSession,
    *,
    min_spend_threshold: Decimal = Decimal("1000.00"),
) -> list[dict[str, Any]]:
    """Identify customers that require follow-up actions (at-risk, pending/refunded orders, or high-value)."""
    customers = await list_customers(db, limit=200)
    pending_or_refunded = (
        await db.execute(
            select(Sale).where(Sale.status.in_(["pending", "refunded"]))
        )
    ).scalars().all()

    sales_by_customer: dict[UUID, list[Sale]] = {}
    for sale in pending_or_refunded:
        sales_by_customer.setdefault(sale.customer_id, []).append(sale)

    findings: list[dict[str, Any]] = []
    for cust in customers:
        reasons: list[str] = []
        recommended_action = "account_review"

        if cust.status == "at_risk":
            reasons.append("Customer is marked at_risk")
            recommended_action = "retention_outreach"

        flagged_sales = sales_by_customer.get(cust.id, [])
        if flagged_sales:
            statuses = sorted({s.status for s in flagged_sales})
            reasons.append(f"Has {len(flagged_sales)} order(s) with status: {', '.join(statuses)}")
            if "refunded" in statuses:
                recommended_action = "refund_review"
            elif "pending" in statuses:
                recommended_action = "follow_up_email"

        if cust.total_spent >= min_spend_threshold and cust.status == "active" and not reasons:
            reasons.append(f"High-value customer (${cust.total_spent:.2f} total spend) eligible for VIP check-in")
            recommended_action = "vip_check_in"

        if reasons:
            findings.append(
                {
                    "customer_id": str(cust.id),
                    "name": cust.name,
                    "email": cust.email,
                    "company": cust.company,
                    "status": cust.status,
                    "segment": cust.segment,
                    "total_orders": cust.total_orders,
                    "total_spent": str(cust.total_spent),
                    "reasons": reasons,
                    "recommended_action": recommended_action,
                }
            )

    return findings
