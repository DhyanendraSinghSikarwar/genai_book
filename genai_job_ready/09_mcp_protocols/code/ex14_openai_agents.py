"""OpenAI Agents SDK as an MCP client. Lists and calls tools without a model. Own environment."""
import asyncio
import os
from pathlib import Path

from agents.mcp import MCPServerStdio, create_static_tool_filter

SERVER = str(Path(__file__).with_name("server.py"))


async def main():
    async with MCPServerStdio(
            name="shop",
            params={"command": os.environ["SHOP_SERVER_PYTHON"], "args": ["-B", SERVER]},
            tool_filter=create_static_tool_filter(allowed_tool_names=["list_orders", "get_order"]),
    ) as server:
        print("listed:", [t.name for t in await server.list_tools()])
        result = await server.call_tool("get_order", {"order_id": "O1001"})
        print("result:", result.content[0].text[:60])
    # To let a model use it (needs OPENAI_API_KEY, NOT RUN):
    #   agent = Agent(name="support", instructions="Help the customer.", mcp_servers=[server])
    #   await Runner.run(agent, "Where is order O1001?")


if __name__ == "__main__":
    asyncio.run(main())
