"""Claude with MCP: (A) convert tools locally (runs), (B) your loop, (C) Anthropic's MCP connector.

B and C need ANTHROPIC_API_KEY and were NOT RUN for the book.
"""
import asyncio
import os

from anthropic import AsyncAnthropic
from anthropic.lib.tools.mcp import async_mcp_tool
from mcp import Client

from server import build_server
from shop_db import ShopDB

MODEL = "claude-opus-5-6"
QUESTION = "What is the status of order O1001?"
READ_ONLY = ["list_orders", "get_order"]


async def your_loop(client, tools):
    """You hold the MCP connection (stdio or private server); the SDK runs the tool loop."""
    runner = AsyncAnthropic().beta.messages.tool_runner(
        model=MODEL, max_tokens=16000, output_config={"effort": "low"},
        tools=tools, messages=[{"role": "user", "content": QUESTION}])
    async for message in runner:
        print(message.stop_reason, [b.text for b in message.content if b.type == "text"])


def connector_request(url: str, token: str) -> dict:
    """Anthropic's servers connect to a PUBLIC HTTPS MCP server for you (tools only)."""
    return dict(
        model=MODEL, max_tokens=16000, betas=["mcp-client-2026-11-21"],
        messages=[{"role": "user", "content": QUESTION}],
        mcp_servers=[{"type": "url", "url": url, "name": "shop", "authorization_token": token}],
        tools=[{"type": "mcp_toolset", "mcp_server_name": "shop",
                "default_config": {"enabled": False},                  # allowlist
                "configs": {name: {"enabled": True} for name in READ_ONLY}}])


async def main():
    async with Client(build_server(ShopDB(), stdio_customer="C001")) as client:
        listed = (await client.list_tools()).tools
        tools = [async_mcp_tool(t, client.session) for t in listed if t.name in READ_ONLY]
        print("converted:", [t.to_dict()["name"] for t in tools])
        get_order = next(t for t in tools if t.to_dict()["name"] == "get_order")
        out = await get_order.call({"order_id": "O1001"})
        print("called through the wrapper:", str(out)[:100])
        if os.getenv("ANTHROPIC_API_KEY"):
            await your_loop(client, tools)
            url, token = os.getenv("SHOP_PUBLIC_URL"), os.getenv("SHOP_TOKEN")
            if url and token:
                print(await AsyncAnthropic().beta.messages.create(**connector_request(url, token)))
        else:
            print("no API key: model calls NOT RUN")
            print("connector toolset:", connector_request("https://mcp.example.com/mcp", "TOKEN")["tools"][0])


if __name__ == "__main__":
    asyncio.run(main())
