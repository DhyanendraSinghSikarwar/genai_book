"""FastMCP, the separate framework (package `fastmcp`), for comparison. Needs requirements-fastmcp.txt."""
import asyncio
from importlib.metadata import version

from fastmcp import Client, FastMCP

mcp = FastMCP("shop-mini")


@mcp.tool
def get_status(order_id: str) -> str:
    """Status of one order."""
    return {"O1001": "delivered"}.get(order_id, "not found")


async def main():
    async with Client(mcp) as client:
        print("fastmcp", version("fastmcp"), "| tools:", [t.name for t in await client.list_tools()])
        print("result:", (await client.call_tool("get_status", {"order_id": "O1001"})).data)


if __name__ == "__main__":
    asyncio.run(main())
