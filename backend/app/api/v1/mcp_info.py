from fastapi import APIRouter

from app.mcp.server import mcp_server

router = APIRouter(prefix="/mcp", tags=["mcp"])


@router.get("/catalog")
async def get_mcp_catalog():
    """Return the live MCP server metadata, tools, resources, and prompts."""
    tools = await mcp_server.list_tools()
    resources = await mcp_server.list_resources()
    prompts = await mcp_server.list_prompts()

    return {
        "server": {
            "name": mcp_server.name,
            "title": mcp_server.title,
            "version": mcp_server.version,
            "description": mcp_server.description,
            "http_endpoint": "/mcp",
            "stdio_command": "python -m app.mcp.server",
        },
        "tools": [
            {
                "name": t.name,
                "description": t.description,
                "inputSchema": t.input_schema,
            }
            for t in tools
        ],
        "resources": [
            {
                "uri": str(r.uri),
                "name": r.name,
                "description": r.description,
                "mimeType": r.mime_type,
            }
            for r in resources
        ],
        "prompts": [
            {
                "name": p.name,
                "description": p.description,
            }
            for p in prompts
        ],
    }
