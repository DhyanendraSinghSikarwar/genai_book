"""One row per model-backed request. Text is masked before it is stored."""
import os
import sqlite3
import time
from contextlib import closing

SCHEMA = """
CREATE TABLE IF NOT EXISTS requests(ts REAL, request_id TEXT PRIMARY KEY, trace_id TEXT, route TEXT,
  release TEXT, tenant TEXT, user_hash TEXT, model TEXT, input_tokens INT, output_tokens INT,
  cost_usd REAL, latency_ms REAL, outcome TEXT, question TEXT, answer TEXT);
CREATE TABLE IF NOT EXISTS feedback(ts REAL, request_id TEXT, rating INT, reason TEXT);
"""


def connect():
    db = sqlite3.connect(os.getenv("LEDGER", "ledger.db"), timeout=10)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db


def record(**row):
    row.setdefault("ts", time.time())
    names = ",".join(row)
    with closing(connect()) as db, db:
        db.execute(f"INSERT OR REPLACE INTO requests({names}) VALUES({','.join('?' * len(row))})",
                   list(row.values()))


def add_feedback(request_id, rating, reason):
    with closing(connect()) as db, db:
        found = db.execute("SELECT release FROM requests WHERE request_id=?", (request_id,)).fetchone()
        if not found:
            return None
        db.execute("INSERT INTO feedback VALUES(?,?,?,?)", (time.time(), request_id, rating, reason))
        return found["release"]


def rows(sql, args=()):
    with closing(connect()) as db:
        return [dict(r) for r in db.execute(sql, args)]
