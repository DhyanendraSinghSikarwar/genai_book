"""Shorter vectors (Matryoshka) and smaller numbers (int8, binary), all with exact search."""
import numpy as np
from sentence_transformers import SentenceTransformer

from data import cached, cached_in_parts, corpus, queries
from dense import doc_vectors, query_vectors, rank
from metrics import evaluate

MRL = "Snowflake/snowflake-arctic-embed-m-v1.5"     # its model card says it was trained for truncation


def unit(v):
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def mrl_vectors():
    m = SentenceTransformer(MRL, device="cpu")
    m.max_seq_length = 256                              # cuts long abstracts; keeps CPU time reasonable
    D = cached_in_parts("scifact_arctic_docs", corpus()[1], lambda t: m.encode(t, batch_size=16))
    Q = cached("scifact_arctic_q_test", lambda: m.encode(queries("test")[1], prompt_name="query", batch_size=16))
    return unit(D), unit(Q)


def int8_quantize(D):
    """One scale per dimension, learned from the documents only."""
    lo, hi = D.min(0), D.max(0)
    step = (hi - lo) / 255
    codes = np.clip(np.round((D - lo) / step), 0, 255).astype(np.uint8)
    return codes, lo, step


def main():
    ids, _ = corpus()
    qids, _, qrels = queries("test")
    score = lambda S: evaluate(rank(S, qids, ids), qrels)

    print(f'{"model / vector":44}{"bytes/doc":>10}{"recall@10":>11}{"ndcg@10":>9}')

    def line(label, size, S):
        r = score(S)
        print(f'{label:44}{size:>10}{r["recall@10"]:>11.3f}{r["ndcg@10"]:>9.3f}')

    arctic = mrl_vectors()
    small = (doc_vectors(True), query_vectors("test", True))
    for name, (D, Q), dims in [("arctic-m-v1.5 (MRL)", arctic, (768, 512, 256, 128, 64)),
                               ("bge-small (not MRL)", small, (384, 256, 128, 64))]:
        for d in dims:
            line(f"{name}, first {d} dims", d * 4, unit(Q[:, :d]) @ unit(D[:, :d]).T)

    D, Q = arctic
    codes, lo, step = int8_quantize(D)
    line("arctic 768, int8 codes", 768, Q @ (codes * step + lo).T)
    line("arctic 768, int8 + half precision rescore", 768, rescore(Q @ (codes * step + lo).T, Q @ D.astype(np.float16).T, 40))

    bits, qbits = np.packbits(D > 0, axis=1), np.packbits(Q > 0, axis=1)
    hamming = np.stack([np.unpackbits(bits ^ q, axis=1).sum(1) for q in qbits]).astype(np.float32)
    line("arctic 768, binary (sign) only", 96, -hamming)
    for n in (40, 200):
        line(f"arctic 768, binary, rescore top {n} with float32", 96, rescore(-hamming, Q @ D.T, n))
    print("rescoring needs the full vectors stored somewhere (usually on disk)")


def rescore(coarse, fine, n):
    """Keep the n best by the cheap score, order those by the exact score."""
    out = np.full(coarse.shape, -np.inf, np.float32)
    top = np.argsort(-coarse, axis=1, kind="stable")[:, :n]
    np.put_along_axis(out, top, np.take_along_axis(fine, top, 1).astype(np.float32), 1)
    return out


if __name__ == "__main__":
    main()
