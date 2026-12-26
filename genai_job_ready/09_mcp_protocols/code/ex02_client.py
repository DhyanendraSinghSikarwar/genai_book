"""An MCP client with the official SDK: discovery, the three primitives, confirmation."""
import asyncio
import sys
from pathlib import Path

from mcp import Client, MCPError, StdioServerParameters
from mcp.types import ElicitResult

from server import build_server
from shop_db import ShopDB

HERE = Path(__file__).parent


def answer(ok: bool):
    async def on_elicit(context, params):
        print(f"   [person is asked] {params.message} -> {'yes' if ok else 'no'}")
        return ElicitResult(action="accept", content={"ok": ok})
    return on_elicit


def text(result) -> str:
    return result.content[0].text


async def over_stdio():
    params = StdioServerParameters(command=sys.executable, args=["-B", str(HERE / "server.py")],
                                   env={"SHOP_CUSTOMER": "C001"})
    async with Client(params, elicitation_callback=answer(True)) as client:
        print("connected:", client.protocol_version, "|", client.server_info.name)
        print("tools    :", [t.name for t in (await client.list_tools()).tools])
        print("resources:", [str(r.uri) for r in (await client.list_resources()).resources])
        print("templates:", [t.uri_template for t in (await client.list_resource_templates()).resource_templates])
        print("prompts  :", [p.name for p in (await client.list_prompts()).prompts])
        policy = await client.read_resource("policy://returns")
        print("policy   :", policy.contents[0].text.splitlines()[1])
        prompt = await client.get_prompt("reply_to_customer", {"order_id": "O1001"})
        print("prompt   :", prompt.messages[0].content.text[:60], "...")

        ticket = {"order_id": "O1001", "summary": "Stand is bent", "request_key": "chat-7"}
        print("ticket 1 :", text(await client.call_tool("create_ticket", ticket)))
        print("ticket 2 :", text(await client.call_tool("create_ticket", ticket)))
        for oid in ["O1002", "O1003", "O2001"]:
            res = await client.call_tool("request_refund", {"order_id": oid, "reason": "damaged"})
            print(f"refund {oid}:", text(res))
        res = await client.call_tool("request_refund", {"order_id": "O1001", "reason": "damaged"})
        print("refund O1001:", text(res))
        res = await client.call_tool("request_refund", {"order_id": "O1001", "reason": "again"})
        print("refund twice:", text(res))
        try:
            await client.read_resource("order://O2001")
        except MCPError as e:
            print("read order://O2001 ->", e.code, e.message)


async def in_memory():
    """No subprocess and no port: the fastest way to test a server."""
    db = ShopDB()
    server = build_server(db, stdio_customer="C001")
    async with Client(server, elicitation_callback=answer(False)) as client:
        res = await client.call_tool("request_refund", {"order_id": "O1001", "reason": "x"})
        print("declined :", text(res), "| refunds in DB:", db.query("SELECT * FROM refunds"))

    print("--- what the confirmation looks like on the wire ---")
    async with Client(server, elicitation_callback=answer(True)) as client:
        first = await client.session.call_tool("request_refund", {"order_id": "O1001", "reason": "x"},
                                               allow_input_required=True)
        key, ask = next(iter(first.input_requests.items()))
        print("result_type:", first.result_type, "| method:", ask.method)
        print("requestState:", first.request_state[:32] + "...", f"({len(first.request_state)} chars, sealed)")

        yes = {key: ElicitResult(action="accept", content={"ok": True})}
        tampered = first.request_state[:-4] + ("AAAA" if not first.request_state.endswith("AAAA") else "BBBB")
        for label, state, oid in [("tampered state", tampered, "O1001"),
                                  ("state reused for another order", first.request_state, "O1002")]:
            try:
                res = await client.session.call_tool(
                    "request_refund", {"order_id": oid, "reason": "x"},
                    input_responses=yes, request_state=state, allow_input_required=True)
                print(label, "->", res.result_type)
            except MCPError as e:
                print(label, "->", e.code, e.message)


async def main():
    await over_stdio()
    print("--- in memory ---")
    await in_memory()


if __name__ == "__main__":
    asyncio.run(main())
