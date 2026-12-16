import json
from contextlib import asynccontextmanager
from decimal import Decimal
from typing import Any, AsyncIterator
from uuid import UUID

from mcp.server.mcpserver import MCPServer
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.session import AsyncSessionLocal
from app.schemas.action_log import ActionLogCreate
from app.schemas.customer import CustomerCreate, CustomerSegment, CustomerStatus, CustomerUpdate
from app.schemas.sale import SaleCreate, SaleStatus, SaleUpdate
from app.services import customer_service, sales_service

_session_factory: async_sessionmaker[AsyncSession] = AsyncSessionLocal


def set_session_factory(factory: async_sessionmaker[AsyncSession]) -> None:
    """Override the async SQLAlchemy session factory (useful for testing)."""
    global _session_factory
    _session_factory = factory


@asynccontextmanager
async def get_mcp_session() -> AsyncIterator[AsyncSession]:
    async with _session_factory() as session:
        yield session


mcp_server = MCPServer(
    name="mcp-platform-crm",
    title="MCP Platform Customer & Sales Server",
    description=(
        "Complete MCP server for checking customers, inspecting sales & revenue analytics, "
        "identifying accounts needing attention, and executing follow-up actions."
    ),
    version="1.0.0",
    instructions=(
        "Use list_customers, get_customer_details, list_sales, and get_sales_analytics to "
        "inspect customer and sales data. Use find_customers_needing_action to proactively "
        "detect at-risk accounts, pending/refunded orders, or VIP customers, then use "
        "perform_customer_action, update_customer_status, or update_sale_status to execute "
        "and log follow-up actions."
    ),
)


def _serialize_customer(cust: Any) -> dict[str, Any]:
    return {
        "id": str(cust.id),
        "name": cust.name,
        "email": cust.email,
        "phone": cust.phone,
        "company": cust.company,
        "segment": cust.segment,
        "status": cust.status,
        "notes": cust.notes,
        "created_at": cust.created_at.isoformat(),
        "updated_at": cust.updated_at.isoformat(),
    }


def _serialize_sale(sale: Any) -> dict[str, Any]:
    return {
        "id": str(sale.id),
        "customer_id": str(sale.customer_id),
        "order_number": sale.order_number,
        "product_name": sale.product_name,
        "category": sale.category,
        "quantity": sale.quantity,
        "unit_price": str(sale.unit_price),
        "total_amount": str(sale.total_amount),
        "currency": sale.currency,
        "status": sale.status,
        "sale_date": sale.sale_date.isoformat(),
        "notes": sale.notes,
    }


def _serialize_action(action: Any) -> dict[str, Any]:
    return {
        "id": str(action.id),
        "customer_id": str(action.customer_id),
        "sale_id": str(action.sale_id) if action.sale_id else None,
        "action_type": action.action_type,
        "summary": action.summary,
        "performed_by": action.performed_by,
        "metadata_json": action.metadata_json,
        "created_at": action.created_at.isoformat(),
    }


@mcp_server.tool()
async def list_customers(
    query: str | None = None,
    status: CustomerStatus | None = None,
    segment: CustomerSegment | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Search and list customers with their total order count and total spend."""
    async with get_mcp_session() as db:
        summaries = await customer_service.list_customers(
            db,
            query=query,
            status=status,
            segment=segment,
            limit=limit,
        )
        return [
            {
                **s.model_dump(mode="json"),
                "total_spent": str(s.total_spent),
            }
            for s in summaries
        ]


@mcp_server.tool()
async def get_customer_details(customer_id: str) -> dict[str, Any]:
    """Get full profile, sales history, total spend, and recent action logs for a customer."""
    cid = UUID(customer_id)
    async with get_mcp_session() as db:
        customer = await customer_service.get_customer(db, cid)
        if customer is None:
            raise ValueError(f"Customer '{customer_id}' not found.")

        sales = await sales_service.list_sales(db, customer_id=cid, limit=100)
        actions = await customer_service.list_customer_actions(db, cid, limit=25)
        completed_spend = sum(
            (Decimal(s.total_amount) for s in sales if s.status == "completed"),
            Decimal("0.00"),
        )

        return {
            "customer": _serialize_customer(customer),
            "metrics": {
                "total_orders": len(sales),
                "completed_orders": sum(1 for s in sales if s.status == "completed"),
                "total_completed_spend": str(completed_spend),
            },
            "sales": [_serialize_sale(s) for s in sales],
            "recent_actions": [_serialize_action(a) for a in actions],
        }


@mcp_server.tool()
async def create_customer(
    name: str,
    email: str,
    phone: str | None = None,
    company: str | None = None,
    segment: CustomerSegment = "smb",
    status: CustomerStatus = "active",
    notes: str | None = None,
) -> dict[str, Any]:
    """Create a new customer record in the CRM database."""
    async with get_mcp_session() as db:
        existing = await customer_service.get_customer_by_email(db, email)
        if existing is not None:
            raise ValueError(f"Customer with email '{email}' already exists (id={existing.id}).")

        customer = await customer_service.create_customer(
            db,
            CustomerCreate(
                name=name,
                email=email,
                phone=phone,
                company=company,
                segment=segment,
                status=status,
                notes=notes,
            ),
        )
        return _serialize_customer(customer)


@mcp_server.tool()
async def update_customer_status(
    customer_id: str,
    status: CustomerStatus,
    reason: str,
    segment: CustomerSegment | None = None,
) -> dict[str, Any]:
    """Update a customer's status (and optionally segment) and log an audit action."""
    cid = UUID(customer_id)
    async with get_mcp_session() as db:
        customer = await customer_service.get_customer(db, cid)
        if customer is None:
            raise ValueError(f"Customer '{customer_id}' not found.")

        previous_status = customer.status
        updated = await customer_service.update_customer(
            db,
            customer,
            CustomerUpdate(status=status, segment=segment),
        )
        action = await customer_service.log_customer_action(
            db,
            ActionLogCreate(
                customer_id=cid,
                action_type="status_updated",
                summary=f"Changed status from '{previous_status}' to '{status}'. Reason: {reason}",
                performed_by="mcp-server",
                metadata_json={"previous_status": previous_status, "new_status": status},
            ),
        )
        return {
            "customer": _serialize_customer(updated),
            "logged_action": _serialize_action(action),
        }


@mcp_server.tool()
async def list_sales(
    customer_id: str | None = None,
    status: SaleStatus | None = None,
    category: str | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """List sales/orders filtered by customer_id, status, or category."""
    cid = UUID(customer_id) if customer_id else None
    async with get_mcp_session() as db:
        sales = await sales_service.list_sales(
            db,
            customer_id=cid,
            status=status,
            category=category,
            limit=limit,
        )
        return [_serialize_sale(s) for s in sales]


@mcp_server.tool()
async def create_sale(
    customer_id: str,
    product_name: str,
    unit_price: float,
    quantity: int = 1,
    category: str = "software",
    currency: str = "USD",
    status: SaleStatus = "completed",
    notes: str | None = None,
) -> dict[str, Any]:
    """Record a new sale/order for an existing customer."""
    cid = UUID(customer_id)
    async with get_mcp_session() as db:
        customer = await customer_service.get_customer(db, cid)
        if customer is None:
            raise ValueError(f"Customer '{customer_id}' not found.")

        sale = await sales_service.create_sale(
            db,
            SaleCreate(
                customer_id=cid,
                product_name=product_name,
                category=category,
                quantity=quantity,
                unit_price=Decimal(str(unit_price)),
                currency=currency,
                status=status,
                notes=notes,
            ),
        )
        return _serialize_sale(sale)


@mcp_server.tool()
async def update_sale_status(
    sale_id: str,
    status: SaleStatus,
    reason: str,
) -> dict[str, Any]:
    """Update a sale's status (e.g., completed, refunded, cancelled) and log an action."""
    sid = UUID(sale_id)
    async with get_mcp_session() as db:
        sale = await sales_service.get_sale(db, sid)
        if sale is None:
            raise ValueError(f"Sale '{sale_id}' not found.")

        previous_status = sale.status
        updated = await sales_service.update_sale(db, sale, SaleUpdate(status=status))
        action = await customer_service.log_customer_action(
            db,
            ActionLogCreate(
                customer_id=updated.customer_id,
                sale_id=updated.id,
                action_type="sale_status_updated",
                summary=(
                    f"Order {updated.order_number} status changed from '{previous_status}' "
                    f"to '{status}'. Reason: {reason}"
                ),
                performed_by="mcp-server",
                metadata_json={"previous_status": previous_status, "new_status": status},
            ),
        )
        return {
            "sale": _serialize_sale(updated),
            "logged_action": _serialize_action(action),
        }


@mcp_server.tool()
async def get_sales_analytics() -> dict[str, Any]:
    """Get overall sales KPIs: total revenue, order counts, AOV, category breakdown, and top customers."""
    async with get_mcp_session() as db:
        analytics = await sales_service.get_sales_analytics(db)
        return analytics.model_dump(mode="json")


@mcp_server.tool()
async def find_customers_needing_action(
    min_spend_threshold: float = 1000.0,
) -> list[dict[str, Any]]:
    """Inspect customers and sales to identify accounts needing follow-up actions."""
    async with get_mcp_session() as db:
        return await customer_service.find_customers_needing_action(
            db,
            min_spend_threshold=Decimal(str(min_spend_threshold)),
        )


@mcp_server.tool()
async def perform_customer_action(
    customer_id: str,
    action_type: str,
    summary: str,
    sale_id: str | None = None,
    new_customer_status: CustomerStatus | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute and log a follow-up action for a customer (and optionally update their status)."""
    cid = UUID(customer_id)
    sid = UUID(sale_id) if sale_id else None

    async with get_mcp_session() as db:
        customer = await customer_service.get_customer(db, cid)
        if customer is None:
            raise ValueError(f"Customer '{customer_id}' not found.")

        if sid is not None:
            sale = await sales_service.get_sale(db, sid)
            if sale is None:
                raise ValueError(f"Sale '{sale_id}' not found.")

        if new_customer_status is not None and new_customer_status != customer.status:
            customer = await customer_service.update_customer(
                db,
                customer,
                CustomerUpdate(status=new_customer_status),
            )

        action = await customer_service.log_customer_action(
            db,
            ActionLogCreate(
                customer_id=cid,
                sale_id=sid,
                action_type=action_type,
                summary=summary,
                performed_by="mcp-server",
                metadata_json=metadata,
            ),
        )

        return {
            "customer": _serialize_customer(customer),
            "action": _serialize_action(action),
        }


@mcp_server.resource("crm://customers/summary")
async def customers_summary_resource() -> str:
    """Live JSON summary of all customers and their spending metrics."""
    async with get_mcp_session() as db:
        customers = await customer_service.list_customers(db, limit=100)
        return json.dumps([c.model_dump(mode="json") for c in customers], indent=2)


@mcp_server.resource("crm://sales/analytics")
async def sales_analytics_resource() -> str:
    """Live JSON snapshot of sales revenue and top customer analytics."""
    async with get_mcp_session() as db:
        analytics = await sales_service.get_sales_analytics(db)
        return json.dumps(analytics.model_dump(mode="json"), indent=2)


@mcp_server.prompt()
def customer_health_review() -> str:
    """Prompt guiding an AI agent to inspect customers and sales and take follow-up actions."""
    return (
        "1. Call `find_customers_needing_action` and `get_sales_analytics` to inspect the current "
        "customer and sales state.\n"
        "2. For any `at_risk` customer or customer with `pending`/`refunded` orders, call "
        "`get_customer_details` to review their full history.\n"
        "3. Execute appropriate follow-up actions with `perform_customer_action` (e.g., "
        "`retention_outreach`, `follow_up_email`, `refund_review`, `vip_check_in`) and summarize "
        "every action taken."
    )


@mcp_server.prompt()
def sales_performance_brief() -> str:
    """Prompt template for generating an executive sales & customer brief."""
    return (
        "Call `get_sales_analytics` and `list_sales` to gather revenue, order status distribution, "
        "category performance, and top customers. Produce a concise executive summary with "
        "actionable recommendations."
    )


if __name__ == "__main__":
    mcp_server.run(transport="stdio")
