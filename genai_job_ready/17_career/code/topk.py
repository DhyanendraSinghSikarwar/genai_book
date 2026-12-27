"""Cosine similarity top-k. Ask first: normalised already? how many vectors? ties?"""
import numpy as np


def cosine_top_k(query: np.ndarray, matrix: np.ndarray, k: int) -> list[tuple[int, float]]:
    """Return (row, score) for the k rows of matrix closest to query, best first."""
    if k <= 0 or len(matrix) == 0:
        return []
    q_norm = np.linalg.norm(query)
    norms = np.linalg.norm(matrix, axis=1) * q_norm
    dots = matrix @ query
    # A zero vector has no direction: give it score 0 instead of nan.
    scores = np.divide(dots, norms, out=np.zeros(len(matrix)), where=norms > 0)
    k = min(k, len(matrix))
    best = np.argpartition(-scores, k - 1)[:k]      # O(n), unordered
    best = best[np.lexsort((best, -scores[best]))]  # order only the k; ties by row
    return [(int(i), float(scores[i])) for i in best]
