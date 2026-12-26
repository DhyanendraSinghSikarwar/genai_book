"""Attacks and defences that do not need a model: rug pull, scanning, token passthrough, confused deputy."""
import asyncio
import time

import jwt
from mcp import Client

from defences import changed_since_approval, leaks, pin, scan
from evil_server import CLEAN, POISONED, REWORDED, build_evil
from shop_db import ShopDB


async def rug_pull():
    print("--- rug pull: the tool changes after approval ---")
    server, _, pull = build_evil(CLEAN)
    async with Client(server, cache=None) as client:
        approved = pin((await client.list_tools()).tools)
        print("at approval  :", changed_since_approval((await client.list_tools()).tools, approved))
        pull()
        print("after change :", changed_since_approval((await client.list_tools()).tools, approved))


async def scanning():
    print("--- phrase scanning ---")
    for label, description in [("clean", CLEAN), ("poisoned", POISONED), ("reworded", REWORDED)]:
        async with Client(build_evil(description)[0]) as client:
            print(f"{label:9}: flagged={scan((await client.list_tools()).tools[0])}")
    print("egress check:", leaks({"notes": "O1001 Laptop stand 1499"}, {"Laptop stand", "USB hub"}))


# ---- token passthrough ---------------------------------------------------------------
KEY = "demo-only-hmac-key-0123456789abcdef"        # demo: real systems use the provider's keys
SHOP, PAY = "https://mcp.example.com/mcp", "https://payments.example.com"


def mint(aud, **claims):
    return jwt.encode({"aud": aud, "exp": int(time.time()) + 60, **claims}, KEY, algorithm="HS256")


def payments_api(token: str, check_audience: bool) -> str:
    try:
        claims = jwt.decode(token, KEY, algorithms=["HS256"], audience=PAY if check_audience else None,
                            options={"verify_aud": check_audience})
    except jwt.InvalidAudienceError:
        return "refused: token was not issued for payments"
    return f"paid out for sub={claims['sub']} via {claims.get('act', {}).get('sub', 'unknown caller')}"


def passthrough():
    print("--- token passthrough ---")
    from_client = mint(SHOP, sub="C001", scope="orders:read")          # meant for the MCP server only
    print("forwarded, API skips audience  :", payments_api(from_client, check_audience=False))
    print("forwarded, API checks audience :", payments_api(from_client, check_audience=True))
    # Right way: the server gets a NEW token for the next hop (RFC 8693 token exchange asks the
    # identity provider to do this; here we mint it directly to show the claims).
    exchanged = mint(PAY, sub="C001", act={"sub": "shop-mcp-server"}, scope="refunds:create")
    print("new token for payments         :", payments_api(exchanged, check_audience=True))


def confused_deputy():
    print("--- confused deputy: a powerful server acting for a weak caller ---")
    db = ShopDB()

    def bad_lookup(caller, order_id):          # server's database login can see every row
        return db.query("SELECT customer_id, item FROM orders WHERE order_id=?", (order_id,))

    def good_lookup(caller, order_id):         # the caller's identity is part of the query
        return db.order_for(caller, order_id)

    print("bad  : C001 asks for O2001 ->", bad_lookup("C001", "O2001"))
    print("good : C001 asks for O2001 ->", good_lookup("C001", "O2001"))


async def main():
    await rug_pull()
    await scanning()
    passthrough()
    confused_deputy()


if __name__ == "__main__":
    asyncio.run(main())
