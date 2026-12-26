"""Google Agent Development Kit (ADK) as an MCP client. Lists tools without a model. Own environment."""
import asyncio
import os
from pathlib import Path

from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from google.adk.tools.mcp_tool.mcp_toolset import McpToolset
from mcp import StdioServerParameters

SERVER = str(Path(__file__).with_name("server.py"))


async def main():
    toolset = McpToolset(
        connection_params=StdioConnectionParams(server_params=StdioServerParameters(
            command=os.environ["SHOP_SERVER_PYTHON"], args=["-B", SERVER])),
        tool_filter=["list_orders", "get_order"])
    try:
        print("ADK tools:", [t.name for t in await toolset.get_tools()])
    finally:
        await toolset.close()
    # To let a model use it (needs a Gemini key, NOT RUN):
    #   LlmAgent(model="<gemini model>", name="support", instruction="Help.", tools=[toolset])


if __name__ == "__main__":
    asyncio.run(main())
