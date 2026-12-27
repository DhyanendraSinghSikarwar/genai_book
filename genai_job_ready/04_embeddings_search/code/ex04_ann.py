"""Recall against latency for FAISS indexes on real embeddings of Quora questions."""
import sys
import time

import faiss
import numpy as np
import pyarrow.parquet as pq
from huggingface_hub import hf_hub_download

from data import cached
from dense import model

N_DOCS, N_QUERIES, K = 100_000, 1000, 10


def vectors():
    def read(name, n):
        path = hf_hub_download("BeIR/quora", name, repo_type="dataset")
        return pq.read_table(path).column("text").to_pylist()[:n]

    enc = lambda t: model().encode(t, batch_size=128, normalize_embeddings=True)
    X = cached(f"quora_{N_DOCS}", lambda: enc(read("corpus/corpus-00000-of-00001.parquet", N_DOCS)))
    Q = cached("quora_q", lambda: enc(read("queries/queries-00000-of-00001.parquet", N_QUERIES)))
    return X.astype("float32"), Q.astype("float32")


def measure(search, Q, truth, label, build, mb):
    faiss.omp_set_num_threads(1)                      # one query at a time, one core, like a busy server
    search(Q[:50])                                    # warm up
    times, hits = [], 0
    for i in range(len(Q)):
        start = time.perf_counter()
        found = search(Q[i:i + 1])
        times.append((time.perf_counter() - start) * 1000)
        hits += len(set(found[0]) & set(truth[i]))
    faiss.omp_set_num_threads(4)
    print(f"{label:34}{hits / truth.size:>10.3f}{np.percentile(times, 50):>9.3f}{np.percentile(times, 95):>9.3f}"
          f"{build:>9.1f}{mb:>8.0f}", flush=True)


def main():
    X, Q = vectors()
    d = X.shape[1]
    flat = faiss.IndexFlatIP(d)
    flat.add(X)
    truth = flat.search(Q, K)[1]
    print(f"{len(X)} vectors, {d} dims, {len(Q)} queries, recall@{K} against exact search")
    print(f'{"index":34}{"recall":>10}{"p50 ms":>9}{"p95 ms":>9}{"build s":>9}{"MB":>8}')
    size = lambda ix: len(faiss.serialize_index(ix)) / 1e6
    plain = lambda ix: (lambda q: ix.search(q, K)[1])
    measure(plain(flat), Q, truth, "flat (exact)", 0, size(flat))

    def build(factory):
        start = time.perf_counter()
        ix = faiss.index_factory(d, factory, faiss.METRIC_INNER_PRODUCT)
        ix.train(X)
        ix.add(X)
        return ix, time.perf_counter() - start

    for m in (8, 32):
        ix, secs = build(f"HNSW{m},Flat")             # efConstruction stays at the FAISS default, 40
        for ef in (10, 40, 160):
            ix.hnsw.efSearch = ef
            measure(plain(ix), Q, truth, f"HNSW M={m} efSearch={ef}", secs, size(ix))
    ix, secs = build("IVF1024,Flat")
    for probe in (1, 8, 32, 128):
        ix.nprobe = probe
        measure(plain(ix), Q, truth, f"IVF1024 nprobe={probe}", secs, size(ix))
    ix, secs = build("SQ8")
    measure(plain(ix), Q, truth, "SQ8 (int8, scans all)", secs, size(ix))
    ix, secs = build("PQ48x8")
    measure(plain(ix), Q, truth, "PQ 48 bytes (scans all)", secs, size(ix))
    ix, secs = build("IVF1024,PQ48x8")
    ix.nprobe = 32
    measure(plain(ix), Q, truth, "IVF-PQ48 nprobe=32", secs, size(ix))

    def rescored(q, n=100):
        cand = ix.search(q, n)[1]
        out = []
        for row, v in zip(cand, q):
            row = row[row >= 0]
            out.append(row[np.argsort(-(X[row] @ v))[:K]])
        return out

    measure(rescored, Q, truth, "IVF-PQ48 nprobe=32 + rescore 100", secs, size(ix))


if __name__ == "__main__":
    main()
