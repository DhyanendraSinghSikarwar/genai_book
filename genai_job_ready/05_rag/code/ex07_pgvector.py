"""Hybrid search inside Postgres with pgvector, with access control in SQL and row level security."""
import os
import re
import sys

import psycopg
from pgvector.psycopg import register_vector

from ex01_chunking import build_chunks
from models import embed_docs, embed_query

# Admin connection builds the schema. The app connects as rag_app: not owner, not superuser.
# Superusers and BYPASSRLS roles always skip row level security, so never search with them.
ADMIN_DSN = os.getenv("RAG_ADMIN_DSN", "postgresql://postgres:postgres@localhost:5432/rag")
APP_DSN = os.getenv("RAG_APP_DSN", "postgresql://rag_app:rag_app@localhost:5432/rag")   # demo password

SCHEMA = """
CREATE EXTENSION IF NOT EXISTS vector;
DROP TABLE IF EXISTS chunks;
CREATE TABLE chunks(
  id text PRIMARY KEY, doc_id text NOT NULL, title text NOT NULL, body text NOT NULL,
  groups text[] NOT NULL, is_current boolean NOT NULL, embedding vector(384) NOT NULL,
  tsv tsvector GENERATED ALWAYS AS (to_tsvector('english', title || ' ' || body)) STORED);
CREATE INDEX ON chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX ON chunks USING gin (tsv);
ALTER TABLE chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE chunks FORCE ROW LEVEL SECURITY;
CREATE POLICY by_group ON chunks FOR SELECT
  USING (groups && string_to_array(current_setting('app.groups', true), ','));
CREATE POLICY load_rows ON chunks FOR INSERT WITH CHECK (true);
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'rag_app') THEN
    CREATE ROLE rag_app LOGIN PASSWORD 'rag_app';
  END IF;
END $$;
GRANT SELECT ON chunks TO rag_app;
"""

# Full-text rank here is Postgres ts_rank_cd. It is NOT BM25 (no IDF).
# The group condition is in the query AND in row level security: two layers.
# With an HNSW index, WHERE conditions are applied while or after walking the index, not before.
HYBRID = """
WITH near AS MATERIALIZED (
  SELECT id, embedding <=> %(v)s AS dist FROM chunks
  WHERE is_current AND groups && %(g)s ORDER BY embedding <=> %(v)s LIMIT 20),
dense AS (SELECT id, row_number() OVER (ORDER BY dist) AS r FROM near),
lexical AS (
  SELECT id, row_number() OVER (ORDER BY ts_rank_cd(tsv, q) DESC) AS r
  FROM chunks, to_tsquery('english', %(q)s) q
  WHERE is_current AND groups && %(g)s AND tsv @@ q
  ORDER BY ts_rank_cd(tsv, q) DESC LIMIT 20)
SELECT c.id, sum(1.0 / (60 + u.r)) AS score
FROM (SELECT * FROM dense UNION ALL SELECT * FROM lexical) u JOIN chunks c USING (id)
GROUP BY c.id ORDER BY score DESC, c.id LIMIT %(k)s
"""


def or_query(text):
    """Any word may match. Only letters and digits reach to_tsquery, so user text cannot break it."""
    return " | ".join(re.findall(r"[A-Za-z0-9]+", text)) or "nothing"


def load(conn):
    conn.execute(SCHEMA)
    register_vector(conn)
    chunks = build_chunks()
    vecs = embed_docs([f"{c['title']}. {c['text']}" for c in chunks])
    with conn.cursor() as cur:
        cur.executemany("INSERT INTO chunks VALUES (%s,%s,%s,%s,%s,%s,%s)",
                        [(c["id"], c["doc_id"], c["title"], c["text"], sorted(c["groups"]), c["current"], v)
                         for c, v in zip(chunks, vecs)])
    conn.commit()


def search(conn, question, groups=(), k=3):
    allowed = sorted(set(groups) | {"all"})             # groups come from the login system
    with conn.transaction():                            # SET LOCAL ends with the transaction
        conn.execute("SELECT set_config('app.groups', %s, true)", (",".join(allowed),))
        conn.execute("SET LOCAL hnsw.ef_search = 100")
        conn.execute("SET LOCAL hnsw.iterative_scan = relaxed_order")   # keep filling after filtering
        params = {"v": embed_query(question), "q": or_query(question), "g": allowed, "k": k}
        rows = conn.execute(HYBRID, params).fetchall()
    return [r[0] for r in rows]


if __name__ == "__main__":
    with psycopg.connect(ADMIN_DSN) as admin:
        load(admin)
    with psycopg.connect(APP_DSN) as conn:
        register_vector(conn)
        for q in ["What is the hotel cap in metro cities?", "What does SEC-4012 mean?", "what's the fee?? (!&|)"]:
            print(q, "->", search(conn, q))
        q = "What are the L5 salary bands?"
        print("employee:", search(conn, q))
        print("hr      :", search(conn, q, ["hr"]))
        # A query that forgets the permission filter still cannot see restricted rows.
        with conn.transaction():
            conn.execute("SELECT set_config('app.groups', 'all', true)")
            forgot = conn.execute("SELECT count(*) FROM chunks WHERE doc_id = 'payroll'").fetchone()[0]
        print("rows seen by an unfiltered query:", forgot)
        if forgot or any(i.startswith("payroll") for i in search(conn, q, k=20)):
            sys.exit("PERMISSION LEAK")
