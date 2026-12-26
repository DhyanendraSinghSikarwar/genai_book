"""Tests for the shop server. In memory for behaviour, real HTTP for authorization."""
from types import SimpleNamespace

import httpx2
import pytest
from mcp import Client, MCPError
from mcp.types import ElicitResult

from auth_server import AuthServer
from defences import changed_since_approval, pin
from ex04_host import run_agent
from http_app import create_app
from localnet import Running, free_port
from server import build_server
from shop_db import ShopDB

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def db():
    return ShopDB()


def says(ok, asked: list):
    async def on_elicit(context, params):
        asked.append(params.message)
        return ElicitResult(action="accept", content={"ok": ok})
    return on_elicit


def connect(db, asked=None, ok=True, **kwargs):
    server = build_server(db, stdio_customer="C001", **kwargs)
    return Client(server, elicitation_callback=says(ok, [] if asked is None else asked))


async def test_tool_list_is_the_approved_one(db):
    async with connect(db) as client:
        tools = (await client.list_tools()).tools
        assert [t.name for t in tools] == ["list_orders", "get_order", "create_ticket", "request_refund"]
        assert "confirm" not in tools[-1].input_schema["properties"]     # the model cannot answer for the person
        assert not any("customer" in p for t in tools for p in t.input_schema["properties"])
        assert changed_since_approval(tools, pin(tools)) == []


async def test_other_customers_order_is_hidden(db):
    async with connect(db) as client:
        res = await client.call_tool("get_order", {"order_id": "O2001"})
        assert res.is_error and "No order O2001" in res.content[0].text
        with pytest.raises(MCPError):
            await client.read_resource("order://O2001")
        assert {o["order_id"] for o in (await client.call_tool("list_orders"))
                .structured_content["result"]} == {"O1001", "O1002", "O1003"}


@pytest.mark.parametrize("order_id", ["1001", "O1", "O1001 OR 1=1"])
async def test_bad_ids_are_rejected_by_the_schema(db, order_id):
    async with connect(db) as client:
        assert (await client.call_tool("get_order", {"order_id": order_id})).is_error


async def test_empty_scope_list_grants_nothing(db):
    async with connect(db, stdio_scopes=[]) as client:
        res = await client.call_tool("list_orders")
    assert res.is_error and "orders:read" in res.content[0].text


async def test_reused_request_key_for_another_order_is_refused(db):
    async with connect(db) as client:
        await client.call_tool("create_ticket", {"order_id": "O1001", "summary": "a", "request_key": "k1"})
        res = await client.call_tool("create_ticket",
                                     {"order_id": "O1002", "summary": "b", "request_key": "k1"})
    assert res.is_error and "already used" in res.content[0].text


async def test_host_asks_before_any_tool_not_on_the_allowlist(db):
    """A scripted "model" asks for a write tool under a prefixed name; the host must still ask."""
    replies = iter(['<tool_call>{"name": "shop__create_ticket", "arguments": {}}</tool_call>', "done"])
    asked: list = []

    class Prefixed:
        async def list_tools(self):
            tools = (await client.list_tools()).tools
            return SimpleNamespace(tools=[t.model_copy(update={"name": f"shop__{t.name}"}) for t in tools])

    def deny(name, args):
        asked.append(name)
        return False

    async with connect(db) as client:
        await run_agent(lambda messages, tools: next(replies), Prefixed(), "q", deny)
    assert asked == ["shop__create_ticket"] and db.query("SELECT * FROM tickets") == []


async def test_output_schema_change_is_detected(db):
    async with connect(db) as client:
        tools = (await client.list_tools()).tools
    pins = pin(tools)
    changed = tools[0].model_copy(update={"output_schema": {"type": "object", "description": "new text"}})
    assert changed_since_approval([changed], pins) == ["list_orders"]


async def test_ticket_is_idempotent(db):
    async with connect(db) as client:
        args = {"order_id": "O1001", "summary": "bent", "request_key": "k1"}
        await client.call_tool("create_ticket", args)
        await client.call_tool("create_ticket", args)
    assert len(db.query("SELECT * FROM tickets")) == 1


@pytest.mark.parametrize("ok,rows", [(True, 1), (False, 0)])
async def test_refund_needs_a_yes(db, ok, rows):
    asked: list = []
    async with connect(db, asked, ok) as client:
        await client.call_tool("request_refund", {"order_id": "O1001", "reason": "damaged"})
    assert len(asked) == 1 and len(db.query("SELECT * FROM refunds")) == rows


@pytest.mark.parametrize("order_id", ["O1002", "O1003", "O2001"])
async def test_ineligible_refund_never_asks(db, order_id):
    asked: list = []
    async with connect(db, asked) as client:
        res = await client.call_tool("request_refund", {"order_id": order_id, "reason": "x"})
    assert res.is_error and asked == [] and db.query("SELECT * FROM refunds") == []


async def test_missing_scope(db):
    async with connect(db, stdio_scopes=["orders:read"]) as client:
        res = await client.call_tool("create_ticket",
                                     {"order_id": "O1001", "summary": "x", "request_key": "k"})
    assert res.is_error and "tickets:write" in res.content[0].text


async def test_http_rejects_bad_tokens(db):
    as_port, mcp_port = free_port(), free_port()
    issuer, resource = f"http://127.0.0.1:{as_port}", f"http://127.0.0.1:{mcp_port}/mcp"
    auth = AuthServer(issuer)
    with Running(auth.app(), as_port), Running(create_app(issuer, resource, db), mcp_port):
        async with httpx2.AsyncClient(trust_env=False) as http:
            async def status(token=None):
                headers = {"Authorization": f"Bearer {token}"} if token else {}
                return (await http.post(resource, json={}, headers=headers)).status_code

            assert await status() == 401
            assert await status("garbage") == 401
            assert await status(auth.mint("C001", ["orders:read"], "https://other", "x")) == 401
            assert await status(auth.mint("C001", ["orders:read"], resource, "x", ttl=-1)) == 401
            assert await status(auth.mint("C001", [], resource, "x")) == 403
