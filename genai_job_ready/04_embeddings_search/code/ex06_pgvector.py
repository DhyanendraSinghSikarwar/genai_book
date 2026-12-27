"""Filtered HNSW search and compressed indexes in Postgres with pgvector.

Uses its own database (CH04_DSN) and drops the table items. Run ex04_ann.py first for the vectors.
"""
import os
import time

import numpy as np
import psycopg
from pgvector.psycopg import register_vector

from ex04_ann import vectors

DSN = os.getenv("CH04_DSN", "postgresql://postgres:postgres@localhost:5432/ch04")
N_Q, K = 100, 10


def main():
    X, Q = vectors()
    Q = Q[:N_Q]
    bucket = np.random.default_rng(0).integers(0, 100, len(X))   # a made-up column to filter on
    with psycopg.connect(DSN, autocommit=True) as con:
        con.execute("CREATE EXTENSION IF NOT EXISTS vector")
        register_vector(con)
        version = con.execute("SELECT extversion FROM pg_extension WHERE extname='vector'").fetchone()[0]
        con.execute("DROP TABLE IF EXISTS items")
        con.execute("CREATE TABLE items(id int PRIMARY KEY, bucket int, embedding vector(384))")
        with con.cursor().copy("COPY items FROM STDIN WITH (FORMAT BINARY)") as copy:
            copy.set_types(["int4", "int4", "vector"])
            for i, v in enumerate(X):
                copy.write_row((i, int(bucket[i]), v))
        con.execute("SET maintenance_work_mem = '1GB'")

        def build(name, sql):
            start = time.perf_counter()
            con.execute(sql)
            size = con.execute("SELECT pg_relation_size(%s::regclass)", (name,)).fetchone()[0]
            print(f"index {name}: built in {time.perf_counter() - start:.0f}s, {size / 1e6:.0f} MB")

        build("h_full", "CREATE INDEX h_full ON items USING hnsw (embedding vector_cosine_ops)")
        con.execute("ANALYZE items")
        print(f"pgvector {version}, {len(X)} rows, {N_Q} queries, recall@{K} against exact filtered search")

        def truth(limit):
            scores = Q @ X.T
            scores[:, bucket >= limit] = -np.inf
            return np.argsort(-scores, axis=1)[:, :K]

        def measure(label, sql, limit, settings, gold):
            with con.transaction():
                con.execute("SET LOCAL enable_seqscan = off")   # make the planner use the index we test
                for s in settings:
                    con.execute(f"SET LOCAL {s}")
                times, hits, rows = [], 0, 0
                for q, g in zip(Q, gold):
                    start = time.perf_counter()
                    found = [r[0] for r in con.execute(sql, {"q": q, "b": limit}).fetchall()]
                    times.append((time.perf_counter() - start) * 1000)
                    rows += len(found)
                    hits += len(set(found) & set(g.tolist()))
            print(f"{label:44}{rows / len(Q):>6.1f}{hits / gold.size:>8.3f}{np.percentile(times, 50):>9.1f}"
                  f"{np.percentile(times, 95):>9.1f}")

        plain = "SELECT id FROM items WHERE bucket < %(b)s ORDER BY embedding <=> %(q)s LIMIT 10"
        header = f'{"filter and settings":44}{"rows":>6}{"recall":>8}{"p50 ms":>9}{"p95 ms":>9}'
        for limit in (100, 50, 10, 1):
            print(f"\n-- filter keeps about {limit}% of rows\n{header}")
            gold = truth(limit)
            off = "hnsw.iterative_scan = off"
            measure("ef_search=40, iterative off", plain, limit, [off], gold)
            measure("ef_search=200, iterative off", plain, limit, [off, "hnsw.ef_search = 200"], gold)
            # relaxed_order can return rows slightly out of order, so sort again outside
            relaxed = f"SELECT id FROM (SELECT id, embedding <=> %(q)s AS d FROM items WHERE bucket < %(b)s " \
                      f"ORDER BY d LIMIT {K}) t ORDER BY d"
            measure("ef_search=40, iterative strict_order", plain, limit, ["hnsw.iterative_scan = strict_order"], gold)
            measure("ef_search=40, iterative relaxed_order", relaxed, limit, ["hnsw.iterative_scan = relaxed_order"], gold)
        gold = truth(1)
        con.execute("CREATE INDEX b_bucket ON items (bucket)")
        con.execute("ANALYZE items")
        with con.transaction():
            con.execute("SET LOCAL enable_indexscan = off")     # bitmap scan on bucket, then exact sort
            plan = con.execute("EXPLAIN " + plain, {"q": Q[0], "b": 1}).fetchall()
            print("\nplan for the b-tree run:", " | ".join(r[0].strip() for r in plan if "Scan" in r[0]))
            times, hits = [], 0
            for q, g in zip(Q, gold):
                start = time.perf_counter()
                found = [r[0] for r in con.execute(plain, {"q": q, "b": 1}).fetchall()]
                times.append((time.perf_counter() - start) * 1000)
                hits += len(set(found) & set(g.tolist()))
        print(f"{'1% filter, b-tree then exact sort':44}{10:>6.1f}{hits / gold.size:>8.3f}"
              f"{np.percentile(times, 50):>9.1f}{np.percentile(times, 95):>9.1f}")
        con.execute("DROP INDEX b_bucket")

        print("\n-- compressed indexes (the table still holds full vectors); all at ef_search = 100")
        build("h_half", "CREATE INDEX h_half ON items USING hnsw ((embedding::halfvec(384)) halfvec_cosine_ops)")
        build("h_bit", "CREATE INDEX h_bit ON items USING hnsw ((binary_quantize(embedding)::bit(384)) bit_hamming_ops)")
        gold = truth(100)
        print(header)
        half = "SELECT id FROM items WHERE bucket < %(b)s ORDER BY embedding::halfvec(384) <=> %(q)s::halfvec(384) LIMIT 10"
        ef = ["hnsw.ef_search = 100"]                  # same setting for every row, so only the storage differs
        measure("full vector index", plain, 100, ef, gold)
        measure("halfvec index", half, 100, ef, gold)
        for n in (10, 100):
            bit = f"""SELECT id FROM (SELECT id, embedding FROM items WHERE bucket < %(b)s
                ORDER BY binary_quantize(embedding)::bit(384) <~> binary_quantize(%(q)s::vector)::bit(384)
                LIMIT {n}) c ORDER BY embedding <=> %(q)s LIMIT 10"""
            measure(f"binary index, rescore {n}", bit, 100, ef, gold)


if __name__ == "__main__":
    main()
