"""TF-IDF with the same defaults as scikit-learn: smoothed IDF, L2 length 1."""
import numpy as np


def tfidf(docs: list[str]) -> tuple[list[str], np.ndarray]:
    tokens = [d.lower().split() for d in docs]
    vocab = sorted({t for doc in tokens for t in doc})
    column = {t: j for j, t in enumerate(vocab)}
    counts = np.zeros((len(docs), len(vocab)))
    for i, doc in enumerate(tokens):
        for t in doc:
            counts[i, column[t]] += 1
    df = (counts > 0).sum(axis=0)
    weighted = counts * (np.log((1 + len(docs)) / (1 + df)) + 1)
    norms = np.linalg.norm(weighted, axis=1, keepdims=True)
    return vocab, weighted / np.where(norms == 0, 1, norms)
