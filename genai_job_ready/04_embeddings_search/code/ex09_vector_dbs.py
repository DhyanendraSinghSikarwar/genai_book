"""The same four operations (add, filtered search, delete, count) in several embedded engines.

Run in a separate environment: pip install -r requirements-db.txt. No server or torch needed:
it reads the vectors cached by ex02 (set CH04_CACHE to the same folder).
"""
import tempfile
import time

import numpy as np

from data import cached, corpus, queries


def load():
    def missing():
        raise SystemExit("run ex02_dense_hybrid.py first")

    unit = lambda v: (v / np.linalg.norm(v, axis=1, keepdims=True)).astype("float32")
    D = unit(cached("scifact_bge_docs_raw", missing))
    Q = unit(cached("scifact_bge_q_test_raw", missing))
    ids, docs = corpus()
    year = [2020 + i % 5 for i in range(len(ids))]           # made-up metadata to filter on
    return ids, docs, D, Q, year


def check(name, search, delete, count, truth, Q):
    start = time.perf_counter()
    found = [search(q) for q in Q]
    ms = (time.perf_counter() - start) * 1000 / len(Q)
    recall = np.mean([len(set(f) & t) / 10 for f, t in zip(found, truth)])
    delete(found[0][0])
    gone = found[0][0] not in search(Q[0])
    print(f"{name:12} filtered recall@10 {recall:.3f}  {ms:6.1f} ms/query  deleted id gone: {gone}  count {count()}")


def main():
    ids, docs, D, Q, year = load()
    Q = Q[:100]
    keep = np.array([y == 2024 for y in year])                # 20% of rows pass the filter
    truth = [set(np.argsort(-np.where(keep, D @ q, -np.inf))[:10].tolist()) for q in Q]
    n = len(ids)

    from qdrant_client import QdrantClient, models as qm
    qd = QdrantClient(":memory:")     # local mode is exact search; a Qdrant server uses HNSW
    qd.create_collection("c", vectors_config=qm.VectorParams(size=384, distance=qm.Distance.COSINE))
    qd.upload_points("c", [qm.PointStruct(id=i, vector=D[i].tolist(), payload={"year": year[i]}) for i in range(n)])
    flt = qm.Filter(must=[qm.FieldCondition(key="year", match=qm.MatchValue(value=2024))])
    check("Qdrant", lambda q: [p.id for p in qd.query_points("c", query=q.tolist(), query_filter=flt, limit=10).points],
          lambda i: qd.delete("c", points_selector=[i]), lambda: qd.count("c").count, truth, Q)

    import chromadb
    col = chromadb.EphemeralClient().create_collection("claims", metadata={"hnsw:space": "cosine"})
    for s in range(0, n, 2000):
        col.add(ids=[str(i) for i in range(s, min(s + 2000, n))], embeddings=D[s:s + 2000],
                metadatas=[{"year": y} for y in year[s:s + 2000]])
    check("Chroma", lambda q: [int(i) for i in col.query(query_embeddings=[q], n_results=10, where={"year": 2024})["ids"][0]],
          lambda i: col.delete(ids=[str(i)]), col.count, truth, Q)

    import lancedb
    db = lancedb.connect(tempfile.mkdtemp())
    table = db.create_table("c", [{"id": i, "vector": D[i], "year": year[i], "text": docs[i]} for i in range(n)])
    check("LanceDB", lambda q: [r["id"] for r in table.search(q).distance_type("cosine")
                                .where("year = 2024", prefilter=True).limit(10).to_list()],
          lambda i: table.delete(f"id = {i}"), table.count_rows, truth, Q)

    from pymilvus import MilvusClient
    mv = MilvusClient(tempfile.mkdtemp() + "/milvus.db")       # Milvus Lite, a local file
    mv.create_collection("c", dimension=384, metric_type="COSINE")
    for s in range(0, n, 1000):
        mv.insert("c", [{"id": i, "vector": D[i].tolist(), "year": year[i]} for i in range(s, min(s + 1000, n))])
    check("Milvus Lite", lambda q: [h["id"] for h in mv.search("c", data=[q.tolist()], filter="year == 2024", limit=10)[0]],
          lambda i: mv.delete("c", ids=[i]), lambda: mv.query("c", output_fields=["count(*)"])[0]["count(*)"], truth, Q)

    import hnswlib
    hn = hnswlib.Index(space="cosine", dim=384)
    hn.init_index(max_elements=n, M=16, ef_construction=200)
    hn.add_items(D, np.arange(n))
    hn.set_ef(100)
    check("hnswlib", lambda q: hn.knn_query(q, k=10, filter=lambda i: year[i] == 2024)[0][0].tolist(),
          hn.mark_deleted, hn.get_current_count, truth, Q)     # count still includes marked rows

    import bm25s
    import Stemmer
    stem = Stemmer.Stemmer("english")
    bm = bm25s.BM25()
    bm.index(bm25s.tokenize(docs, stopwords="en", stemmer=stem, show_progress=False), show_progress=False)
    _, qtexts, qrels = queries("test")
    qids = list(qrels)
    res, _ = bm.retrieve(bm25s.tokenize(qtexts, stopwords="en", stemmer=stem, show_progress=False), k=10, show_progress=False)
    rec = np.mean([len({ids[i] for i in row} & qrels[q]) / len(qrels[q]) for q, row in zip(qids, res)])
    print(f"bm25s library: recall@10 on all test queries {rec:.3f}")


if __name__ == "__main__":
    main()
