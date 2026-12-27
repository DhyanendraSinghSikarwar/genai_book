"""Ranking metrics with binary relevance, plus a paired bootstrap for comparing two systems."""
import math

import numpy as np


def recall_at_k(ranked, relevant, k):
    return len(set(ranked[:k]) & relevant) / len(relevant)


def precision_at_k(ranked, relevant, k):
    return len(set(ranked[:k]) & relevant) / k


def reciprocal_rank(ranked, relevant, k=10):
    return next((1 / i for i, d in enumerate(ranked[:k], 1) if d in relevant), 0.0)


def ndcg_at_k(ranked, relevant, k):
    dcg = sum(1 / math.log2(i + 1) for i, d in enumerate(ranked[:k], 1) if d in relevant)
    ideal = sum(1 / math.log2(i + 1) for i in range(1, min(k, len(relevant)) + 1))
    return dcg / ideal


def average_precision(ranked, relevant, k=100):
    hits, total = 0, 0.0
    for i, d in enumerate(ranked[:k], 1):
        if d in relevant:
            hits += 1
            total += hits / i
    return total / min(len(relevant), k)


METRICS = {
    "recall@1": lambda r, g: recall_at_k(r, g, 1),
    "recall@5": lambda r, g: recall_at_k(r, g, 5),
    "recall@10": lambda r, g: recall_at_k(r, g, 10),
    "recall@100": lambda r, g: recall_at_k(r, g, 100),
    "mrr@10": reciprocal_rank,
    "ndcg@10": lambda r, g: ndcg_at_k(r, g, 10),
    "map@100": average_precision,
}


def per_query(run, qrels, metric):
    """run: qid -> ranked doc ids."""
    return np.array([METRICS[metric](run[q], qrels[q]) for q in qrels])


def evaluate(run, qrels):
    return {m: round(float(per_query(run, qrels, m).mean()), 3) for m in METRICS}


def bootstrap_diff(run_a, run_b, qrels, metric="ndcg@10", n=5000, seed=0):
    """Mean of (b - a) with a 95% interval. An interval containing 0 means: not shown to differ."""
    d = per_query(run_b, qrels, metric) - per_query(run_a, qrels, metric)
    rng = np.random.default_rng(seed)
    means = d[rng.integers(0, len(d), (n, len(d)))].mean(axis=1)
    return tuple(round(float(x), 3) for x in (d.mean(), *np.percentile(means, [2.5, 97.5])))


def show(rows):
    names = list(METRICS)
    print(f'{"system":32}' + "".join(f"{n:>11}" for n in names))
    for label, scores in rows:
        print(f"{label:32}" + "".join(f"{scores[n]:>11.3f}" for n in names))


if __name__ == "__main__":
    ranked, rel = ["a", "b", "c", "d"], {"b", "d"}
    assert recall_at_k(ranked, rel, 2) == 0.5 and reciprocal_rank(ranked, rel) == 0.5
    expected = (1 / math.log2(3) + 1 / math.log2(5)) / (1 + 1 / math.log2(3))
    assert abs(ndcg_at_k(ranked, rel, 10) - expected) < 1e-12
    assert average_precision(ranked, rel) == (1 / 2 + 2 / 4) / 2
    from sklearn.metrics import ndcg_score   # independent check of the same case
    assert abs(ndcg_score([[0, 1, 0, 1]], [[4, 3, 2, 1]]) - expected) < 1e-12
    print("metric checks passed")
