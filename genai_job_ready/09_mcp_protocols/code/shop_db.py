"""A small synthetic orders database (SQLite). All names and orders are made up."""
import sqlite3
import threading
from datetime import date, timedelta

TODAY = date(2026, 12, 26)          # fixed, so results repeat
RETURN_DAYS = 30

POLICY = (
    "Returns policy (made up).\n"
    "1. A delivered order can be refunded within 30 days of delivery.\n"
    "2. One refund per order.\n"
    "3. A person must confirm every refund.\n"
)

CUSTOMERS = [("C001", "Asha Rao"), ("C002", "Ben Ortiz")]
ORDERS = [  # order_id, customer_id, item, amount, status, delivered days ago
    ("O1001", "C001", "Laptop stand", 1499, "delivered", 9),
    ("O1002", "C001", "USB hub", 899, "delivered", 45),
    ("O1003", "C001", "Webcam", 2999, "shipped", None),
    ("O2001", "C002", "Monitor", 15999, "delivered", 3),
]


class ShopDB:
    def __init__(self, path: str = ":memory:"):
        self.con = sqlite3.connect(path, check_same_thread=False)
        self.con.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        with self.lock, self.con:
            self.con.executescript("""
              CREATE TABLE IF NOT EXISTS customers(customer_id TEXT PRIMARY KEY, name TEXT);
              CREATE TABLE IF NOT EXISTS orders(order_id TEXT PRIMARY KEY, customer_id TEXT,
                item TEXT, amount INTEGER, status TEXT, delivered_on TEXT);
              CREATE TABLE IF NOT EXISTS tickets(ticket_id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_id TEXT, order_id TEXT, summary TEXT, request_key TEXT,
                UNIQUE(customer_id, request_key));
              CREATE TABLE IF NOT EXISTS refunds(order_id TEXT PRIMARY KEY, amount INTEGER,
                reason TEXT, approved_by TEXT);
              CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY AUTOINCREMENT,
                who TEXT, action TEXT, detail TEXT);
            """)
            self.con.executemany("INSERT OR IGNORE INTO customers VALUES (?,?)", CUSTOMERS)
            for oid, cid, item, amount, status, ago in ORDERS:
                delivered = str(TODAY - timedelta(days=ago)) if ago is not None else None
                self.con.execute("INSERT OR IGNORE INTO orders VALUES (?,?,?,?,?,?)",
                                 (oid, cid, item, amount, status, delivered))

    def query(self, sql: str, params: tuple = ()) -> list[dict]:
        with self.lock:
            return [dict(r) for r in self.con.execute(sql, params).fetchall()]

    def write(self, sql: str, params: tuple = ()) -> int:
        """Run one write and return the number of rows changed."""
        with self.lock, self.con:
            return self.con.execute(sql, params).rowcount

    def order_for(self, customer_id: str, order_id: str) -> dict | None:
        """Ownership is part of the query, so another customer's order looks missing."""
        rows = self.query("SELECT * FROM orders WHERE order_id=? AND customer_id=?",
                          (order_id, customer_id))
        return rows[0] if rows else None

    def audit(self, who: str, action: str, detail: str) -> None:
        self.write("INSERT INTO audit(who, action, detail) VALUES (?,?,?)", (who, action, detail))


def refund_block_reason(db: ShopDB, order: dict) -> str | None:
    """Business rules live in code, not in the prompt."""
    if order["status"] != "delivered":
        return f"order status is {order['status']}, not delivered"
    age = (TODAY - date.fromisoformat(order["delivered_on"])).days
    if age > RETURN_DAYS:
        return f"delivered {age} days ago; the limit is {RETURN_DAYS}"
    if db.query("SELECT 1 FROM refunds WHERE order_id=?", (order["order_id"],)):
        return "this order is already refunded"
    return None
