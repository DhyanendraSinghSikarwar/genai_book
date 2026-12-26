"""Naive (dense), BM25, hybrid with Reciprocal Rank Fusion, reranking, and retrieval metrics."""
import math
import re
from functools import lru_cache

from rank_bm25 import BM25Okapi

from corpus import GOLDEN, visible
from ex01_chunking import build_chunks
from models import embed_docs, embed_query, reranker

CHUNKS = build_chunks()


def tokens(text):
    return re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", text.lower())


def indexable(c):
    return f"{c['title']}. {c['text']}"


@lru_cache
def vectors():
    return dict(zip([c["id"] for c in CHUNKS], embed_docs([indexable(c) for c in CHUNKS])))


def bm25_search(query, chunks, k=10):
    if not chunks:
        return []
    bm25 = BM25Okapi([tokens(indexable(c)) for c in chunks])
    scores = bm25.get_scores(tokens(query))
    ranked = sorted(zip(chunks, scores), key=lambda p: -p[1])
    return [c for c, s in ranked[:k] if s > 0]


def dense_search(query, chunks, k=10):
    q = embed_query(query)
    return sorted(chunks, key=lambda c: -float(vectors()[c["id"]] @ q))[:k]


def rrf(*rankings, k=60):
    """Reciprocal Rank Fusion: uses ranks only, so score scales do not matter."""
    scores, items = {}, {}
    for ranking in rankings:
        for rank, c in enumerate(ranking, start=1):
            scores[c["id"]] = scores.get(c["id"], 0.0) + 1.0 / (k + rank)
            items[c["id"]] = c
    return [items[i] for i in sorted(scores, key=lambda i: -scores[i])]


def rerank(query, candidates, k=3):
    if not candidates:
        return []
    scores = reranker().predict([(query, indexable(c)) for c in candidates])
    return [c for c, _ in sorted(zip(candidates, scores), key=lambda p: -p[1])[:k]]


def search(query, groups=(), mode="hybrid_rerank", k=3):
    chunks = visible(CHUNKS, groups)          # filter first, then rank
    if mode == "bm25":
        return bm25_search(query, chunks, k)
    if mode == "dense":
        return dense_search(query, chunks, k)
    fused = rrf(bm25_search(query, chunks), dense_search(query, chunks))
    return fused[:k] if mode == "hybrid" else rerank(query, fused[:10], k)


def doc_metrics(ranked_chunks, relevant_docs, k=3):
    """recall@k, reciprocal rank and nDCG@k at document level (binary relevance)."""
    docs = list(dict.fromkeys(c["doc_id"] for c in ranked_chunks))[:k]
    hits = [1 if d in relevant_docs else 0 for d in docs]
    recall = sum(hits) / len(relevant_docs)
    rr = next((1 / (i + 1) for i, h in enumerate(hits) if h), 0.0)
    dcg = sum(h / math.log2(i + 2) for i, h in enumerate(hits))
    ideal = sum(1 / math.log2(i + 2) for i in range(min(k, len(relevant_docs))))
    return recall, rr, dcg / ideal


def evaluate(mode, k=3):
    rows = [doc_metrics(search(q, mode=mode, k=k), rel, k) for q, rel, _ in GOLDEN]
    return [round(sum(col) / len(col), 3) for col in zip(*rows)]


if __name__ == "__main__":
    for mode in ["bm25", "dense", "hybrid", "hybrid_rerank"]:
        print(f"{mode:14} recall@1, mrr@1, ndcg@1 = {evaluate(mode, k=1)}   @3 = {evaluate(mode, k=3)}")
    q = "When do I need a doctor's note for being ill?"
    for mode in ["bm25", "dense", "hybrid_rerank"]:
        print(mode, "->", [c["id"] for c in search(q, mode=mode)])
    q = "What are the L5 salary bands?"
    print("employee:", [c["id"] for c in search(q)])
    print("hr      :", [c["id"] for c in search(q, groups=["hr"])])
    assert all(c["doc_id"] != "payroll" for c in search(q)), "permission leak"
