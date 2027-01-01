"""Client for Razorpay's hosted MCP server."""

import asyncio
import base64

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from app.config import get_env, require_env

DEFAULT_RAZORPAY_MCP_URL = "https://mcp.razorpay.com/mcp"


def get_auth_header() -> dict:
    """HTTP Basic auth header. Raises ConfigurationError if a key is missing."""
    credentials = (
        f"{require_env('RAZORPAY_KEY_ID')}:{require_env('RAZORPAY_KEY_SECRET')}"
    )
    encoded = base64.b64encode(credentials.encode("utf-8")).decode("utf-8")
    return {"Authorization": f"Basic {encoded}"}


async def _with_session(operation):
    url = get_env("RAZORPAY_MCP_URL", DEFAULT_RAZORPAY_MCP_URL)
    async with httpx.AsyncClient(
        headers=get_auth_header(), timeout=60.0
    ) as http_client:
        async with streamable_http_client(url, http_client=http_client) as streams:
            async with ClientSession(streams[0], streams[1]) as session:
                await session.initialize()
                return await operation(session)


def _run(operation):
    try:
        return asyncio.run(_with_session(operation))
    except BaseExceptionGroup as group:
        # anyio wraps the real cause ("401 Unauthorized") in task groups.
        error: BaseException = group
        while isinstance(error, BaseExceptionGroup):
            error = error.exceptions[0]
        raise error from None


def call_razorpay_tool(tool_name: str, arguments: dict | None = None):
    print(f"[RAZORPAY MCP] Calling tool: {tool_name}")
    return _run(lambda session: session.call_tool(tool_name, arguments or {}))


def list_razorpay_tools():
    return _run(lambda session: session.list_tools())


if __name__ == "__main__":
    for tool in list_razorpay_tools().tools:
        print(f"{tool.name}: {tool.description or ''}")
