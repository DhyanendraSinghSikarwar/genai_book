"""Similarity measures, dense vs BM25, RRF hybrid, and a cross-encoder rerank."""
import time

import numpy as np
from sentence_transformers import CrossEncoder

from data import corpus, queries
from dense import doc_vectors, model, query_vectors, rank, PREFIX
from ex01_bm25 import BM25, tokenize, run as bm25_run
from metrics import bootstrap_diff, evaluate, show


def rrf(runs, k=60, top=100):
    out = {}
    for q in runs[0]:
        score = {}
        for r in runs:
            for pos, d in enumerate(r[q], 1):
                score[d] = score.get(d, 0.0) + 1 / (k + pos)
        out[q] = sorted(score, key=lambda d: (-score[d], d))[:top]
    return out


def main():
    ids, docs = corpus()
    qids, qtexts, qrels = queries("test")
    D, Q = doc_vectors(), query_vectors("test")
    Dn, Qn = doc_vectors(True), query_vectors("test", True)
    norms = np.linalg.norm(D, axis=1)
    print(f"raw vector lengths: min {norms.min():.2f} max {norms.max():.2f}")

    cos = rank(Qn @ Dn.T, qids, ids)
    dot_raw = rank(Q @ D.T, qids, ids)
    l2_raw = rank(-((Q ** 2).sum(1)[:, None] + (D ** 2).sum(1)[None, :] - 2 * Q @ D.T), qids, ids)
    l2_norm = rank(-((Qn ** 2).sum(1)[:, None] + (Dn ** 2).sum(1)[None, :] - 2 * Qn @ Dn.T), qids, ids)
    same = lambda a, b: sum(a[q][:10] == b[q][:10] for q in qids)
    print(f"same top-10 order as cosine, of {len(qids)} queries: "
          f"L2 on unit vectors {same(cos, l2_norm)}, dot on raw {same(cos, dot_raw)}, L2 on raw {same(cos, l2_raw)}")

    bm = bm25_run(BM25([tokenize(d) for d in docs], 1.2, 0.75), qids, qtexts, ids)
    hybrid = rrf([bm, cos])

    encoder = model()
    encoder.encode([PREFIX + qtexts[0]])                  # warm up
    times = []
    for t in qtexts[:100]:
        start = time.perf_counter()
        v = encoder.encode([PREFIX + t], normalize_embeddings=True)[0]
        np.argsort(-(Dn @ v))[:10]
        times.append((time.perf_counter() - start) * 1000)
    print(f"dense query (embed + exact search over {len(ids)}): p50 {np.percentile(times, 50):.1f} ms, "
          f"p95 {np.percentile(times, 95):.1f} ms")

    ce = CrossEncoder("cross-encoder/ms-marco-MiniLM-L6-v2", device="cpu")
    text = dict(zip(ids, docs))
    start = time.perf_counter()
    reranked = {}
    for q, t in zip(qids, qtexts):
        cand = hybrid[q][:50]
        s = ce.predict([(t, text[d]) for d in cand], batch_size=16, show_progress_bar=False)
        reranked[q] = [cand[i] for i in np.argsort(-s)] + hybrid[q][50:]
    print(f"rerank 50 candidates: {(time.perf_counter() - start) / len(qids) * 1000:.0f} ms per query")

    show([("BM25 (k1=1.2, b=0.75)", evaluate(bm, qrels)), ("dense bge-small, cosine", evaluate(cos, qrels)),
          ("hybrid RRF", evaluate(hybrid, qrels)), ("hybrid + rerank top 50", evaluate(reranked, qrels))])
    for name, a, b in [("dense - BM25", bm, cos), ("hybrid - dense", cos, hybrid), ("rerank - hybrid", hybrid, reranked)]:
        for m in ("ndcg@10", "recall@10"):
            print(f"{name:18} {m:10} (mean, low, high): {bootstrap_diff(a, b, qrels, m)}")
    only_bm = sum(bool(set(bm[q][:10]) & qrels[q]) and not set(cos[q][:10]) & qrels[q] for q in qids)
    only_dense = sum(bool(set(cos[q][:10]) & qrels[q]) and not set(bm[q][:10]) & qrels[q] for q in qids)
    print(f"queries with a hit in top 10 only for BM25: {only_bm}; only for dense: {only_dense}")


if __name__ == "__main__":
    main()
