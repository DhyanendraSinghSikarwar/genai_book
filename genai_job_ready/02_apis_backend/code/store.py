"""Idempotency records in SQLite. Use Postgres or Redis when you run more than one machine."""
import hashlib
import json
import sqlite3
import time


class Idempotency:
    def __init__(self, path=":memory:", lease_s=120.0, clock=time.time):
        self.db = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
        self.db.execute("create table if not exists idem (client text, key text, body text, "
                        "response text, started real, primary key (client, key))")
        self.lease_s, self.clock = lease_s, clock

    def begin(self, client, key, payload):
        """Return (state, response): new, done, busy or mismatch. The insert is the lock."""
        body = hashlib.sha256(payload.encode()).hexdigest()
        cur = self.db.execute("insert or ignore into idem values (?,?,?,null,?)",
                              (client, key, body, self.clock()))
        if cur.rowcount == 1:
            return "new", None
        old_body, response, _ = self.db.execute(
            "select body, response, started from idem where client=? and key=?", (client, key)).fetchone()
        if old_body != body:
            return "mismatch", None
        if response is not None:
            return "done", json.loads(response)
        # The first request never finished. After the lease, one new request may take over.
        cur = self.db.execute("update idem set started=? where client=? and key=? and started<?",
                              (self.clock(), client, key, self.clock() - self.lease_s))
        return ("new", None) if cur.rowcount == 1 else ("busy", None)

    def finish(self, client, key, response):
        self.db.execute("update idem set response=? where client=? and key=?",
                        (json.dumps(response), client, key))

    def abandon(self, client, key):
        self.db.execute("delete from idem where client=? and key=? and response is null", (client, key))
