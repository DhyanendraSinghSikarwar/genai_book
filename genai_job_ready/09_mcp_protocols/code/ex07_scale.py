"""Two instances behind a load balancer, and a small load test over HTTP."""
import asyncio
import logging
import os
import secrets
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx2
from mcp import Client, MCPError
from mcp.types import ElicitResult

from localnet import Running, free_port
from server import build_server
from shop_db import ShopDB

logging.disable(logging.WARNING)
ARGS = {"order_id": "O1001", "reason": "damaged"}


def plain_app():
    """No auth: for this local load test only."""
    return build_server(ShopDB(), stdio_customer="C001").streamable_http_app()


async def two_instances(label: str, keys_a, keys_b, names=("shop", "shop")):
    """Round 1 (the question) hits instance A; round 2 (the answer) hits instance B."""
    path = str(Path(tempfile.mkdtemp()) / "shop.db")          # shared database, as in production
    apps = [build_server(ShopDB(path), name, stdio_customer="C001", state_keys=keys).streamable_http_app()
            for name, keys in zip(names, (keys_a, keys_b))]
    ports = [free_port(), free_port()]
    urls = [f"http://127.0.0.1:{p}/mcp" for p in ports]

    async def yes(context, params):
        return ElicitResult(action="accept", content={"ok": True})

    with Running(apps[0], ports[0]), Running(apps[1], ports[1]):
        async with Client(urls[0], elicitation_callback=yes) as a, Client(urls[1], elicitation_callback=yes) as b:
            first = await a.session.call_tool("request_refund", ARGS, allow_input_required=True)
            key = next(iter(first.input_requests))
            reply = {key: ElicitResult(action="accept", content={"ok": True})}
            try:
                res = await b.session.call_tool("request_refund", ARGS, input_responses=reply,
                                                request_state=first.request_state, allow_input_required=True)
                print(f"{label:32}: {res.content[0].text}")
            except MCPError as e:
                print(f"{label:32}: {e.code} {e.message}")


async def load(url: str, concurrency: int, calls: int = 300):
    times: list[float] = []

    async def worker(n):
        async with Client(url) as client:
            for _ in range(n):
                start = time.perf_counter()
                res = await client.call_tool("get_order", {"order_id": "O1001"})
                assert not res.is_error
                times.append((time.perf_counter() - start) * 1000)

    start = time.perf_counter()
    await asyncio.gather(*(worker(calls // concurrency) for _ in range(concurrency)))
    wall = time.perf_counter() - start
    times.sort()
    print(f"concurrency {concurrency:>2}: {len(times)} calls, {len(times) / wall:6.0f} calls/s, "
          f"p50 {statistics.median(times):6.1f} ms, p95 {times[int(len(times) * 0.95) - 1]:6.1f} ms")


async def main():
    key, other = secrets.token_hex(32), secrets.token_hex(32)
    await two_instances("default keys (one per process)", None, None)
    await two_instances("different configured keys", [key], [other])
    await two_instances("shared key, different names", [key], [key], names=("shop-1", "shop-2"))
    await two_instances("shared key, same name", [key], [key])

    port = free_port()
    server = subprocess.Popen([sys.executable, "-B", "-m", "uvicorn", "ex07_scale:plain_app", "--factory",
                               "--port", str(port), "--log-level", "critical"],
                              cwd=Path(__file__).parent, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    try:
        for _ in range(100):
            try:
                httpx2.get(f"http://127.0.0.1:{port}/mcp", trust_env=False)
                break
            except httpx2.TransportError:
                time.sleep(0.1)
        print("load test: one server process, client on the same machine")
        for concurrency in (1, 10, 50):
            await load(f"http://127.0.0.1:{port}/mcp", concurrency)
    finally:
        server.terminate()
        server.wait(timeout=10)


if __name__ == "__main__":
    asyncio.run(main())
