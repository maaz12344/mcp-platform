import json
from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.dependencies import get_db
from app.main import app
from app.mcp.server import mcp_server, set_session_factory


class _SyncAsAsyncSession:
    """Thin async-compatible wrapper over a synchronous SQLAlchemy Session for sandboxed tests."""

    def __init__(self, sync_session: Session) -> None:
        self._s = sync_session

    def add(self, instance) -> None:
        self._s.add(instance)

    def add_all(self, instances) -> None:
        self._s.add_all(instances)

    async def execute(self, statement, *args, **kwargs):
        return self._s.execute(statement, *args, **kwargs)

    async def flush(self) -> None:
        self._s.flush()

    async def commit(self) -> None:
        self._s.commit()

    async def refresh(self, instance) -> None:
        self._s.refresh(instance)

    async def delete(self, instance) -> None:
        self._s.delete(instance)

    async def __aenter__(self) -> "_SyncAsAsyncSession":
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        self._s.close()


@pytest_asyncio.fixture()
async def db_session_factory() -> AsyncIterator[object]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    sync_factory = sessionmaker(bind=engine, expire_on_commit=False)

    def async_factory() -> _SyncAsAsyncSession:
        return _SyncAsAsyncSession(sync_factory())

    set_session_factory(async_factory)  # type: ignore[arg-type]

    async def override_get_db() -> AsyncIterator[_SyncAsAsyncSession]:
        async with async_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield async_factory
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


@pytest.mark.asyncio
async def test_rest_api_end_to_end(db_session_factory):
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        health = await client.get("/api/v1/health")
        assert health.status_code == 200

        catalog = await client.get("/api/v1/mcp/catalog")
        assert catalog.status_code == 200
        tool_names = {t["name"] for t in catalog.json()["tools"]}
        assert "list_customers" in tool_names
        assert "perform_customer_action" in tool_names

        reg = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "admin@example.com",
                "username": "adminuser",
                "password": "StrongPassword123!",
            },
        )
        assert reg.status_code == 201

        login = await client.post(
            "/api/v1/auth/login",
            json={"email": "admin@example.com", "password": "StrongPassword123!"},
        )
        assert login.status_code == 200
        token = login.json()["access_token"]

        me = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert me.status_code == 200
        assert me.json()["email"] == "admin@example.com"

        seed = await client.post("/api/v1/seed-demo-data")
        assert seed.status_code == 200
        assert seed.json()["customers_created"] == 4
        assert seed.json()["sales_created"] == 4

        customers = await client.get("/api/v1/customers")
        assert customers.status_code == 200
        assert len(customers.json()) == 4

        analytics = await client.get("/api/v1/sales/analytics")
        assert analytics.status_code == 200
        assert float(analytics.json()["total_revenue"]) == 7300.00
        assert analytics.json()["completed_orders"] == 2

        needing = await client.get("/api/v1/customers/needing-action")
        assert needing.status_code == 200
        assert len(needing.json()) >= 3


@pytest.mark.asyncio
async def test_mcp_server_tools_resources_and_prompts(db_session_factory):
    tools = await mcp_server.list_tools()
    assert len(tools) == 10

    resources = await mcp_server.list_resources()
    assert len(resources) == 2

    prompts = await mcp_server.list_prompts()
    assert len(prompts) == 2

    created_cust_res = await mcp_server.call_tool(
        "create_customer",
        {
            "name": "Priya Sharma",
            "email": "priya@acme.io",
            "company": "Acme Corp",
            "segment": "enterprise",
            "status": "active",
        },
    )
    created_cust = created_cust_res.structured_content
    customer_id = created_cust["id"]
    assert created_cust["email"] == "priya@acme.io"

    created_sale_res = await mcp_server.call_tool(
        "create_sale",
        {
            "customer_id": customer_id,
            "product_name": "Enterprise AI Seat",
            "unit_price": 1500.0,
            "quantity": 2,
            "category": "subscription",
            "status": "pending",
        },
    )
    created_sale = created_sale_res.structured_content
    sale_id = created_sale["id"]
    assert created_sale["total_amount"] == "3000.00"

    findings_res = await mcp_server.call_tool(
        "find_customers_needing_action",
        {"min_spend_threshold": 1000.0},
    )
    findings = findings_res.structured_content["result"]
    assert len(findings) == 1
    assert findings[0]["customer_id"] == customer_id
    assert findings[0]["recommended_action"] == "follow_up_email"

    updated_sale_res = await mcp_server.call_tool(
        "update_sale_status",
        {
            "sale_id": sale_id,
            "status": "completed",
            "reason": "Invoice paid via wire transfer",
        },
    )
    updated_sale = updated_sale_res.structured_content
    assert updated_sale["sale"]["status"] == "completed"

    action_res = await mcp_server.call_tool(
        "perform_customer_action",
        {
            "customer_id": customer_id,
            "sale_id": sale_id,
            "action_type": "vip_onboarding_scheduled",
            "summary": "Scheduled kickoff call after $3,000 order completion.",
        },
    )
    action_result = action_res.structured_content
    assert action_result["action"]["action_type"] == "vip_onboarding_scheduled"

    details_res = await mcp_server.call_tool(
        "get_customer_details",
        {"customer_id": customer_id},
    )
    details = details_res.structured_content
    assert details["metrics"]["total_completed_spend"] == "3000.00"
    assert len(details["recent_actions"]) == 2

    analytics_res = await mcp_server.call_tool("get_sales_analytics", {})
    analytics = analytics_res.structured_content
    assert analytics["total_revenue"] == "3000.00"

    resource_contents = await mcp_server.read_resource("crm://customers/summary")
    summary_data = json.loads(resource_contents[0].content)
    assert len(summary_data) == 1

    prompt_result = await mcp_server.get_prompt("customer_health_review", {})
    assert len(prompt_result.messages) >= 1
