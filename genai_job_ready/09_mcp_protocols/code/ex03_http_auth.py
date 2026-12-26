"""Streamable HTTP with OAuth: what is refused, what works, and discovery by the SDK client."""
import asyncio
import json
import logging

import httpx2
from mcp import Client
from mcp.client.oauth import ClientCredentialsAuth
from mcp.types import ElicitResult

from auth_server import AuthServer
from http_app import create_app
from localnet import Running, free_port
from shop_db import ShopDB

logging.disable(logging.WARNING)                      # keep the printout readable

VERSION = "2026-07-28"


def rpc(http, url, method, params=None, token=None, name=None, extra=None):
    """One raw Streamable HTTP request: headers mirror the body so gateways can route on them."""
    params = dict(params or {})
    params["_meta"] = {"io.modelcontextprotocol/protocolVersion": VERSION,
                       "io.modelcontextprotocol/clientCapabilities": {}}
    headers = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json",
               "MCP-Protocol-Version": VERSION, "Mcp-Method": method}
    if name:
        headers["Mcp-Name"] = name
    if token:
        headers["Authorization"] = f"Bearer {token}"
    headers.update(extra or {})
    return http.post(url, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
                     headers=headers)


def body(response) -> dict:
    if response.headers.get("content-type", "").startswith("text/event-stream"):
        lines = [ln[5:] for ln in response.text.splitlines() if ln.startswith("data:")]
        return json.loads(lines[-1])
    return response.json()


def main():
    as_port, mcp_port = free_port(), free_port()
    issuer = f"http://127.0.0.1:{as_port}"
    resource = f"http://127.0.0.1:{mcp_port}/mcp"
    auth_server = AuthServer(issuer)
    db = ShopDB()
    with Running(auth_server.app(), as_port), Running(create_app(issuer, resource, db), mcp_port):
        with httpx2.Client(timeout=10, trust_env=False) as http:
            r = rpc(http, resource, "tools/list")
            print("no token          :", r.status_code, r.headers["www-authenticate"])
            meta = http.get(f"http://127.0.0.1:{mcp_port}/.well-known/oauth-protected-resource/mcp").json()
            print("resource metadata :", json.dumps(meta))

            read = ["orders:read"]
            cases = {
                "wrong audience": auth_server.mint("C001", read, "https://billing.example.com", "x"),
                "expired": auth_server.mint("C001", read, resource, "x", ttl=-10),
                "wrong signer": AuthServer(issuer).mint("C001", read, resource, "x"),
                "no base scope": auth_server.mint("C001", ["tickets:write"], resource, "x"),
            }
            for label, token in cases.items():
                r = rpc(http, resource, "tools/list", token=token)
                print(f"{label:18}:", r.status_code, r.json()["error"])

            good = auth_server.mint("C001", read, resource, "x")
            r = rpc(http, resource, "tools/list", token=good)
            print("good token        :", r.status_code, len(body(r)["result"]["tools"]), "tools")

            call = {"name": "create_ticket",
                    "arguments": {"order_id": "O1001", "summary": "bent", "request_key": "k1"}}
            r = rpc(http, resource, "tools/call", call, token=good, name="create_ticket")
            print("read-only token writes:", r.status_code, body(r)["result"]["content"][0]["text"])
            call = {"name": "get_order", "arguments": {"order_id": "O2001"}}
            r = rpc(http, resource, "tools/call", call, token=good, name="get_order")
            print("C001 asks for C002    :", r.status_code, body(r)["result"]["content"][0]["text"])

            r = rpc(http, resource, "tools/list", token=good, extra={"Origin": "https://evil.example"})
            print("foreign Origin    :", r.status_code, r.text[:40])
            r = rpc(http, resource, "tools/list", token=good, extra={"Host": "evil.example"})
            print("foreign Host      :", r.status_code, r.text[:40])
            r = rpc(http, resource, "tools/call", call, token=good, name="list_orders")
            print("header != body    :", r.status_code, body(r)["error"]["code"], body(r)["error"]["message"][:70])
            print("health (no token) :", http.get(f"http://127.0.0.1:{mcp_port}/health").json())

        asyncio.run(sdk_client(issuer, resource, auth_server))
        print("audit:", [(a["who"], a["action"]) for a in db.query("SELECT * FROM audit")])


async def sdk_client(issuer, resource, auth_server):
    print("--- SDK client: reads the metadata and gets its own token (issuer pinned) ---")

    async def approve(context, params):
        print("   [person is asked]", params.message, "-> yes")
        return ElicitResult(action="accept", content={"ok": True})

    for client_id, secret in [("support-agent", "demo-secret-1"), ("refund-agent", "demo-secret-2")]:
        auth = ClientCredentialsAuth(resource, issuer=issuer, client_id=client_id, client_secret=secret,
                                     scopes=["orders:read", "tickets:write", "refunds:write"])
        async with Client(resource, auth=auth, elicitation_callback=approve) as client:
            res = await client.call_tool("request_refund", {"order_id": "O1001", "reason": "damaged"})
            print(f"{client_id:14}:", client.protocol_version, "|", res.content[0].text)
        print("   token issued for", auth_server.issued[-1])


if __name__ == "__main__":
    main()
