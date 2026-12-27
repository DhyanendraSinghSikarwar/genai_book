"""The bge-small dense retriever, shared by several examples."""
import numpy as np
from sentence_transformers import SentenceTransformer

from data import cached, corpus, queries

MODEL = "BAAI/bge-small-en-v1.5"
PREFIX = "Represent this sentence for searching relevant passages: "


def model():
    return SentenceTransformer(MODEL, device="cpu")


def doc_vectors(normalize=False, max_tokens=None):
    """max_tokens=None keeps the model's own limit (512). Set it to compare with shorter-input models."""
    def encode():
        m = model()
        if max_tokens:
            m.max_seq_length = max_tokens
        return m.encode(corpus()[1], batch_size=32)

    v = cached(f"scifact_bge_docs{max_tokens or ''}_raw", encode)
    return v / np.linalg.norm(v, axis=1, keepdims=True) if normalize else v


def query_vectors(split, normalize=False):
    v = cached(f"scifact_bge_q_{split}_raw",
               lambda: model().encode([PREFIX + t for t in queries(split)[1]], batch_size=32))
    return v / np.linalg.norm(v, axis=1, keepdims=True) if normalize else v


def rank(scores, qids, ids, k=100):
    """scores: queries x documents, higher is better."""
    top = np.argsort(-scores, axis=1, kind="stable")[:, :k]
    return {q: [ids[i] for i in row] for q, row in zip(qids, top)}
