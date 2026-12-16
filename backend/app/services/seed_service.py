from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.action_log import CustomerActionLog
from app.models.customer import Customer
from app.models.sale import Sale


async def seed_demo_data(db: AsyncSession) -> dict[str, int]:
    """Populate realistic sample customers, sales, and action logs if empty."""
    existing_count = (await db.execute(select(func.count(Customer.id)))).scalar_one()
    if existing_count > 0:
        return {"customers_created": 0, "sales_created": 0, "actions_created": 0}

    now = datetime.now(timezone.utc)

    customers = [
        Customer(
            name="Aarav Mehta",
            email="aarav@novatech.io",
            phone="+1-415-555-0101",
            company="NovaTech Labs",
            segment="enterprise",
            status="active",
            notes="Annual enterprise platform subscriber.",
        ),
        Customer(
            name="Elena Rostova",
            email="elena@cloudscale.ai",
            phone="+1-212-555-0148",
            company="CloudScale AI",
            segment="mid_market",
            status="at_risk",
            notes="Requested pricing review before renewal.",
        ),
        Customer(
            name="Marcus Vance",
            email="marcus@retailpulse.com",
            phone="+1-312-555-0192",
            company="RetailPulse",
            segment="smb",
            status="active",
            notes="Expanding team seats next quarter.",
        ),
        Customer(
            name="Sofia Chen",
            email="sofia@finbridge.co",
            phone="+1-650-555-0177",
            company="FinBridge",
            segment="enterprise",
            status="active",
            notes="High-touch onboarding completed.",
        ),
    ]
    db.add_all(customers)
    await db.flush()

    sales = [
        Sale(
            customer_id=customers[0].id,
            order_number="ORD-1001",
            product_name="MCP Enterprise Suite",
            category="subscription",
            quantity=1,
            unit_price=Decimal("4800.00"),
            total_amount=Decimal("4800.00"),
            currency="USD",
            status="completed",
            sale_date=now - timedelta(days=12),
        ),
        Sale(
            customer_id=customers[1].id,
            order_number="ORD-1002",
            product_name="AI Connector Pack",
            category="software",
            quantity=3,
            unit_price=Decimal("450.00"),
            total_amount=Decimal("1350.00"),
            currency="USD",
            status="refunded",
            sale_date=now - timedelta(days=8),
            notes="Refunded duplicate seat order.",
        ),
        Sale(
            customer_id=customers[2].id,
            order_number="ORD-1003",
            product_name="Starter Automation Plan",
            category="subscription",
            quantity=2,
            unit_price=Decimal("299.00"),
            total_amount=Decimal("598.00"),
            currency="USD",
            status="pending",
            sale_date=now - timedelta(days=2),
            notes="Awaiting invoice approval.",
        ),
        Sale(
            customer_id=customers[3].id,
            order_number="ORD-1004",
            product_name="Dedicated MCP Onboarding",
            category="services",
            quantity=1,
            unit_price=Decimal("2500.00"),
            total_amount=Decimal("2500.00"),
            currency="USD",
            status="completed",
            sale_date=now - timedelta(days=5),
        ),
    ]
    db.add_all(sales)
    await db.flush()

    actions = [
        CustomerActionLog(
            customer_id=customers[1].id,
            sale_id=sales[1].id,
            action_type="refund_review",
            summary="Flagged CloudScale AI for retention outreach after duplicate order refund.",
            performed_by="mcp-server",
        )
    ]
    db.add_all(actions)
    await db.commit()

    return {
        "customers_created": len(customers),
        "sales_created": len(sales),
        "actions_created": len(actions),
    }
