"""LangChain's MCP adapter (needs its own environment: it pins mcp < 2).

Run it from the second environment, and point it at the first one for the server:
    SHOP_SERVER_PYTHON=/path/to/main/venv/bin/python /path/to/langchain/venv/bin/python ex11_langchain.py

It also proves that an older client still works
with our 2026-07-28 server: the server answers the old `initialize` handshake.
"""
import asyncio
import os
from importlib.metadata import version
from pathlib import Path

from langchain_mcp_adapters.client import MultiServerMCPClient

SERVER = str(Path(__file__).with_name("server.py"))
SERVER_PYTHON = os.environ["SHOP_SERVER_PYTHON"]          # the environment with mcp 2.x


async def main():
    print("mcp", version("mcp"), "| langchain-mcp-adapters", version("langchain-mcp-adapters"))
    client = MultiServerMCPClient({"shop": {
        "transport": "stdio", "command": SERVER_PYTHON, "args": ["-B", SERVER],
        "env": {"SHOP_CUSTOMER": "C001"}}})
    tools = await client.get_tools()
    print("LangChain tools:", [t.name for t in tools])
    get_order = next(t for t in tools if t.name == "get_order")
    print("result:", str(await get_order.ainvoke({"order_id": "O1001"}))[:100])


if __name__ == "__main__":
    asyncio.run(main())
