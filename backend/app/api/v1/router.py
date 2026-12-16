
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.auth import router as auth_router
from app.api.v1.customers import router as customers_router
from app.api.v1.mcp_info import router as mcp_info_router
from app.api.v1.sales import router as sales_router
from app.db.dependencies import get_db
from app.services.seed_service import seed_demo_data

router = APIRouter()

router.include_router(auth_router)
router.include_router(customers_router)
router.include_router(sales_router)
router.include_router(mcp_info_router)


@router.get("/health")
async def health_check():
    return {
        "status": "success",
        "message": "MCP Platform API is running",
    }


@router.get("/database-health")
async def database_health(
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(text("SELECT 1"))

    return {
        "status": "success",
        "database": "connected",
        "result": result.scalar(),
    }


@router.post("/seed-demo-data")
async def seed_demo(db: AsyncSession = Depends(get_db)):
    return await seed_demo_data(db)
