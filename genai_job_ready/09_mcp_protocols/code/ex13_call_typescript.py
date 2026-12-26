"""One protocol, two languages: the Python client calls the TypeScript server.

First: cd typescript && npm install
"""
import asyncio
from pathlib import Path

from mcp import Client, StdioServerParameters

SERVER = str(Path(__file__).parent / "typescript" / "server.mjs")


async def main():
    async with Client(StdioServerParameters(command="node", args=[SERVER])) as client:
        print("connected:", client.protocol_version, client.server_info.name,
              [t.name for t in (await client.list_tools()).tools])
        print((await client.call_tool("get_status", {"order_id": "O1001"})).content[0].text)


if __name__ == "__main__":
    asyncio.run(main())
