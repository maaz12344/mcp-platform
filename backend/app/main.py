
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import router
from app.core.config import settings
from app.db.session import close_database_connection
from app.mcp.server import mcp_server


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with mcp_server.session_manager.run():
        yield
    await close_database_connection()


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="AI-powered MCP Platform API",
    lifespan=lifespan,
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(
    router,
    prefix=settings.API_V1_PREFIX,
)

# Mount the Streamable HTTP MCP server at /mcp
app.mount("/mcp", mcp_server.streamable_http_app(streamable_http_path="/"))


@app.get("/")
async def root():
    return {
        "message": "Welcome to MCP Platform",
        "version": settings.VERSION,
    }
