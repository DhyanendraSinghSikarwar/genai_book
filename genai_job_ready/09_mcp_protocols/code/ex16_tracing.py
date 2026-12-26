"""The SDK already creates OpenTelemetry spans. Add an exporter and you can see every call.

Also measures what a tool list costs in the prompt (size in characters).
"""
import asyncio
import json

from mcp import Client
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from server import build_server
from shop_db import ShopDB

exporter = InMemorySpanExporter()                     # production: an OTLP exporter
provider = TracerProvider()
provider.add_span_processor(SimpleSpanProcessor(exporter))
trace.set_tracer_provider(provider)


async def main():
    async with Client(build_server(ShopDB(), stdio_customer="C001")) as client:
        tools = (await client.list_tools()).tools
        await client.call_tool("get_order", {"order_id": "O1001"})
        await client.call_tool("get_order", {"order_id": "O2001"})
    for span in exporter.get_finished_spans():
        ms = (span.end_time - span.start_time) / 1e6
        print(f"{span.kind.name:7} {span.name:22} {ms:6.1f} ms  status={span.status.status_code.name}")
    sent = [{"name": t.name, "description": t.description, "parameters": t.input_schema} for t in tools]
    print("tool definitions sent to the model:", len(json.dumps(sent)), "characters")


if __name__ == "__main__":
    asyncio.run(main())
