"""The shop MCP server: tools, resources, a prompt, permissions and confirmation.

Local (stdio):   SHOP_CUSTOMER=C001 python server.py
Remote (HTTP):   see http_app.py, which adds OAuth token checks.

Who is calling is never a tool argument. It comes from the access token (HTTP)
or from the environment of the process (stdio). The model cannot choose it.
"""
import os
import sys
from typing import Annotated

from mcp.server import MCPServer
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.mcpserver import (AcceptedElicitation, Elicit, ElicitationResult, RequestStateSecurity,
                                  Resolve)
from mcp.server.mcpserver.exceptions import ResourceNotFoundError, ToolError
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

from shop_db import POLICY, ShopDB, refund_block_reason

SCOPES = ["orders:read", "tickets:write", "refunds:write"]
OrderId = Annotated[str, Field(pattern=r"^O\d{4}$", description="Order id such as O1001")]


class Order(BaseModel):
    order_id: str
    item: str
    amount: int
    status: str
    delivered_on: str | None


class Confirm(BaseModel):
    ok: bool = Field(description="Issue the refund?")


def build_server(db: ShopDB, name: str = "shop", *, stdio_customer: str | None = None,
                 stdio_scopes: list[str] | None = None, auth=None, token_verifier=None,
                 state_keys: list[str] | None = None) -> MCPServer:
    mcp = MCPServer(
        name, version="1.0.0", auth=auth, token_verifier=token_verifier,
        instructions="Orders and refunds for the signed-in customer. Read the order before acting.",
        request_state_security=RequestStateSecurity(keys=state_keys) if state_keys else None,
    )

    def caller(scope: str) -> str:
        """Return the customer id, or refuse. Called inside every tool."""
        token = get_access_token()
        if token is not None:
            customer, scopes = token.subject, token.scopes
        elif auth is None:
            customer, scopes = stdio_customer, SCOPES if stdio_scopes is None else stdio_scopes
        else:
            customer, scopes = None, []          # auth is on but no token: refuse
        if not customer:
            raise ToolError("No signed-in customer.")
        if scope not in scopes:
            raise ToolError(f"This needs the {scope} permission.")
        return customer

    def owned(customer: str, order_id: str) -> dict:
        order = db.order_for(customer, order_id)
        if order is None:                        # same message for "missing" and "not yours"
            raise ToolError(f"No order {order_id} for this customer.")
        return order

    @mcp.tool(annotations=ToolAnnotations(read_only_hint=True))
    def list_orders() -> list[Order]:
        """List the signed-in customer's orders."""
        cid = caller("orders:read")
        rows = db.query("SELECT * FROM orders WHERE customer_id=? ORDER BY order_id", (cid,))
        db.audit(cid, "list_orders", "")
        return [Order(**r) for r in rows]

    @mcp.tool(annotations=ToolAnnotations(read_only_hint=True))
    def get_order(order_id: OrderId) -> Order:
        """Get one order: item, amount, status and delivery date."""
        cid = caller("orders:read")
        db.audit(cid, "get_order", order_id)
        return Order(**owned(cid, order_id))

    @mcp.tool(annotations=ToolAnnotations(idempotent_hint=True, destructive_hint=False))
    def create_ticket(order_id: OrderId, summary: Annotated[str, Field(max_length=200)],
                      request_key: Annotated[str, Field(description="Same key = same ticket")]) -> str:
        """Open a support ticket about an order. Repeating a request_key does not create a second one."""
        cid = caller("tickets:write")
        owned(cid, order_id)
        created = db.write("INSERT OR IGNORE INTO tickets(customer_id, order_id, summary, request_key) "
                           "VALUES (?,?,?,?)", (cid, order_id, summary, request_key))
        row = db.query("SELECT ticket_id, order_id FROM tickets WHERE customer_id=? AND request_key=?",
                       (cid, request_key))[0]
        if row["order_id"] != order_id:          # a reused key must not look like success
            raise ToolError("This request_key was already used for another order. Use a new key.")
        db.audit(cid, "create_ticket", f"{order_id} new={bool(created)}")
        return f"ticket T{row['ticket_id']} ({'created' if created else 'already existed'})"

    def confirm_refund(order_id: str) -> Elicit[Confirm]:
        """Check the rules first, then ask the person. Runs before the tool body."""
        cid = caller("refunds:write")
        order = owned(cid, order_id)
        if reason := refund_block_reason(db, order):
            raise ToolError(f"Refund not allowed: {reason}.")
        return Elicit(f"Refund Rs {order['amount']} for {order['item']} ({order_id})?", Confirm)

    @mcp.tool(annotations=ToolAnnotations(destructive_hint=True))
    def request_refund(order_id: OrderId, reason: Annotated[str, Field(max_length=200)],
                       confirm: Annotated[ElicitationResult[Confirm], Resolve(confirm_refund)]) -> str:
        """Refund a delivered order. A person is asked to confirm before money moves."""
        cid = caller("refunds:write")
        if not (isinstance(confirm, AcceptedElicitation) and confirm.data.ok):
            db.audit(cid, "refund_declined", order_id)
            return "Refund not issued: the person did not confirm."
        order = owned(cid, order_id)
        done = db.write("INSERT OR IGNORE INTO refunds VALUES (?,?,?,?)",
                        (order_id, order["amount"], reason, cid))
        db.audit(cid, "refund", f"{order_id} new={bool(done)}")
        return f"Refund of Rs {order['amount']} recorded." if done else "Already refunded."

    @mcp.resource("policy://returns", mime_type="text/plain")
    def returns_policy() -> str:
        """The returns policy."""
        return POLICY

    @mcp.resource("order://{order_id}", mime_type="application/json")
    def order_record(order_id: str) -> str:
        """One order of the signed-in customer."""
        cid = caller("orders:read")
        order = db.order_for(cid, order_id)
        if order is None:
            raise ResourceNotFoundError(f"No order {order_id} for this customer.")
        return Order(**order).model_dump_json()

    @mcp.prompt()
    def reply_to_customer(order_id: str) -> str:
        """Draft a reply about one order."""
        return (f"Write a short, polite reply about order {order_id}. "
                "Use only facts from the order record and the returns policy. Do not promise a refund.")

    return mcp


if __name__ == "__main__":
    # stdout carries the protocol on stdio, so logs must go to stderr.
    print("shop MCP server on stdio", file=sys.stderr)
    build_server(ShopDB(os.getenv("SHOP_DB", ":memory:")),
                 stdio_customer=os.getenv("SHOP_CUSTOMER", "C001")).run()
