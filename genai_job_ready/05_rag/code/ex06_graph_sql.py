"""GraphRAG (tiny version) and text-to-SQL with guard rails."""
import re
import sqlite3
import sys
import time

import networkx as nx

# Triples are written by hand here. In production an LLM or parser extracts them from documents.
# Each fact keeps the group of the document it came from.
TRIPLES = [("Asha", "manages", "Platform Team", "all"), ("Platform Team", "owns", "VPN Service", "all"),
           ("VPN Service", "raises", "SEC-4012", "all"), ("Ravi", "manages", "Payments Team", "all"),
           ("Payments Team", "owns", "Billing API", "all"), ("Asha", "is in band", "L5", "hr")]


def build_graph(triples=TRIPLES, groups=()):
    """Filter by permission BEFORE traversal, so hidden facts cannot even connect two nodes."""
    allowed = set(groups) | {"all"}
    g = nx.DiGraph()
    for s, rel, o, group in triples:
        if group in allowed:
            g.add_edge(s, o, rel=rel)
    return g


def neighbourhood(g, entity, hops=3):
    """Facts within `hops` of an entity, in either direction. These become the LLM context."""
    near = nx.single_source_shortest_path_length(g.to_undirected(), entity, cutoff=hops)
    return [f"{s} {d['rel']} {o}" for s, o, d in g.edges(data=True) if s in near and o in near]


def make_db():
    db = sqlite3.connect(":memory:")
    db.executescript("""
        CREATE TABLE claims(id INTEGER PRIMARY KEY, employee TEXT, city TEXT, amount INTEGER);
        INSERT INTO claims(employee, city, amount) VALUES
          ('asha','Mumbai',6500), ('ravi','Pune',4200), ('asha','Delhi',7200);
    """)
    return db


def restrict(db, employee):
    """The model sees one view with the logged-in employee's rows only."""
    name = employee.replace("'", "''")
    db.execute("DROP VIEW IF EXISTS my_claims")
    db.execute(f"CREATE TEMP VIEW my_claims AS SELECT city, amount FROM claims WHERE employee = '{name}'")


def authorizer(action, arg1, arg2, _db, via):
    """SQLite calls this for every operation. Deny everything that is not listed."""
    if action == sqlite3.SQLITE_SELECT:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ and (arg1 == "my_claims" or (arg1 == "claims" and via == "my_claims")):
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION and arg2 in {"sum", "count", "avg", "min", "max", "lower"}:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def run_sql(db, sql, limit=50, seconds=1.0):
    """Database permission is the real guard; the text check only gives a clearer error."""
    if not re.match(r"(?is)^\s*(select|with)\b", sql):
        raise ValueError("only SELECT is allowed")
    deadline = time.monotonic() + seconds
    db.set_authorizer(authorizer)
    db.set_progress_handler(lambda: time.monotonic() > deadline, 1000)   # stop slow queries
    try:
        return db.execute(sql).fetchmany(limit)   # execute() refuses a second statement
    finally:
        db.set_authorizer(None)
        db.set_progress_handler(None, 0)


def text_to_sql(question, db, llm):
    schema = "CREATE TABLE my_claims(city TEXT, amount INTEGER)  -- rows of the logged-in employee"
    reply = llm(f"SQLite schema:\n{schema}\nQuestion: {question}\nReturn one SELECT statement only.")
    sql = re.sub(r"^```(sql)?|```$", "", reply.strip(), flags=re.M).strip()
    return sql, run_sql(db, sql)


if __name__ == "__main__":
    from models import llm
    print("GRAPH:", neighbourhood(build_graph(), "SEC-4012"))
    db = make_db()
    restrict(db, "asha")
    print("SQL:", text_to_sql("What is the total amount of my claims?", db, llm))
    for bad in ["DROP TABLE claims", "SELECT 1; DROP TABLE claims", "WITH x AS (SELECT 1) DELETE FROM claims",
                "SELECT * FROM claims", "SELECT sql FROM sqlite_master", "SELECT zeroblob(500000000)",
                "WITH RECURSIVE r(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM r) SELECT count(*) FROM r"]:
        try:
            run_sql(db, bad)
            sys.exit("NOT BLOCKED: " + bad)
        except (ValueError, sqlite3.Error) as e:
            print("BLOCKED:", bad[:45], "|", e)
    print("rows still there:", db.execute("SELECT COUNT(*) FROM claims").fetchone()[0])
