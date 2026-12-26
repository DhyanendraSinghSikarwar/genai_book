"""MCP Apps: a tool that comes with its own small web UI. Server and client in one process.

A host that supports the extension shows the HTML in a sandboxed iframe.
Other hosts ignore the UI and use the tool's text. No host renders it here.
"""
import asyncio

from mcp import Client
from mcp.client import advertise
from mcp.server import MCPServer
from mcp.server.apps import APP_MIME_TYPE, EXTENSION_ID, Apps

UI = "ui://shop/order.html"
HTML = "<!doctype html><title>Order</title><p id='s'>Waiting for the tool result</p>"


def build() -> MCPServer:
    apps = Apps()

    @apps.tool(resource_uri=UI, description="Show the status of one order.")
    def show_order(order_id: str) -> str:
        return f"{order_id}: delivered"            # text for hosts without a UI

    apps.add_html_resource(UI, HTML)
    return MCPServer("shop-ui", extensions=[apps])


async def main():
    client_supports_apps = advertise(EXTENSION_ID, {"mimeTypes": [APP_MIME_TYPE]})
    async with Client(build(), extensions=[client_supports_apps]) as client:
        tool = (await client.list_tools()).tools[0]
        print("tool  :", tool.name, "| _meta:", tool.meta)
        page = (await client.read_resource(UI)).contents[0]
        print("page  :", page.mime_type, "|", len(page.text), "characters")
        result = await client.call_tool("show_order", {"order_id": "O1001"})
        print("result:", result.content[0].text)


if __name__ == "__main__":
    asyncio.run(main())
