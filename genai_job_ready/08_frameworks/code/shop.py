"""The shop: a synthetic orders database and the tools every example shares.

All data is made up. The tools are plain Python functions, so any framework can
wrap them. The safety rules live HERE, not in the prompt and not in a framework:
a refund can never exceed the order total and can never happen twice.
"""
import json
import os
import sqlite3
import tempfile
from pathlib import Path

WORKDIR = Path(os.environ.get("CH08_WORKDIR", tempfile.gettempdir())) / "ch08_run"
WORKDIR.mkdir(parents=True, exist_ok=True)

NEEDS_APPROVAL = {"refund_order"}

SYSTEM = ("You are a support agent for an online shop. Look up the order before "
          "you act. Use refund_order only for damaged items. Be brief.")
TASK = "My order A-1001 arrived damaged. Please refund it."

POLICIES = {
    "damage": "Damaged items get a full refund if reported within 7 days of delivery.",
    "shipping": "Standard shipping takes 3 to 5 working days.",
    "returns": "Unused items can be returned within 30 days for a refund.",
}


def _db() -> sqlite3.Connection:
    con = sqlite3.connect(os.environ.get("SHOP_DB", WORKDIR / "shop.db"), timeout=10)
    con.row_factory = sqlite3.Row
    return con


def reset() -> None:
    """Start again with two orders and no refunds."""
    with _db() as con:
        con.executescript("""
            DROP TABLE IF EXISTS orders; DROP TABLE IF EXISTS refunds;
            CREATE TABLE orders (id TEXT PRIMARY KEY, total REAL, status TEXT, note TEXT);
            CREATE TABLE refunds (order_id TEXT PRIMARY KEY, amount REAL);
            INSERT INTO orders VALUES ('A-1001', 1299, 'delivered', 'reported damaged');
            INSERT INTO orders VALUES ('A-1002', 499, 'shipped', '');
        """)


def refunds() -> list[tuple]:
    with _db() as con:
        return [tuple(r) for r in con.execute("SELECT * FROM refunds")]


def get_order(order_id: str) -> str:
    """Look up one order by its id, for example A-1001.

    Args:
        order_id: The order id.
    """
    with _db() as con:
        row = con.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    return json.dumps(dict(row) if row else {"error": f"no order {order_id}"})


def refund_order(order_id: str, amount: float) -> str:
    """Refund money for an order. A person must approve this first.

    Args:
        order_id: The order id.
        amount: Money to refund.
    """
    with _db() as con:
        row = con.execute("SELECT total FROM orders WHERE id = ?", (order_id,)).fetchone()
        if row is None:
            return json.dumps({"error": f"no order {order_id}"})
        if not 0 < amount <= row["total"]:
            return json.dumps({"error": f"amount must be between 0 and {row['total']}"})
        cur = con.execute("INSERT OR IGNORE INTO refunds VALUES (?, ?)", (order_id, amount))
        if cur.rowcount == 0:
            return json.dumps({"status": "already refunded", "order_id": order_id})
    return json.dumps({"status": "refunded", "order_id": order_id, "amount": amount})


def search_policy(question: str) -> str:
    """Find the shop policy that best matches a question.

    Args:
        question: What the customer wants to know.
    """
    words = set(question.lower().replace("?", " ").split())
    best = max(POLICIES.values(), key=lambda t: len(words & set(t.lower().split())))
    return best


TOOLS = {f.__name__: f for f in (get_order, refund_order, search_policy)}
