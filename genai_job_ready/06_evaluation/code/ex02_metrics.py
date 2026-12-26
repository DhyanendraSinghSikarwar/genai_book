"""Ranking metrics from scratch, with graded relevance, checked against scikit-learn."""
import math


def precision_at_k(ranked, rel, k):
    return sum(rel.get(d, 0) > 0 for d in ranked[:k]) / k


def recall_at_k(ranked, rel, k):
    total = sum(g > 0 for g in rel.values())
    if total == 0:
        raise ValueError("no relevant documents: score refusal instead")
    return sum(rel.get(d, 0) > 0 for d in ranked[:k]) / total


def reciprocal_rank(ranked, rel):
    return next((1 / i for i, d in enumerate(ranked, 1) if rel.get(d, 0) > 0), 0.0)


def average_precision(ranked, rel):
    hits, total = 0, 0.0
    for i, d in enumerate(ranked, 1):
        if rel.get(d, 0) > 0:
            hits += 1
            total += hits / i
    n = sum(g > 0 for g in rel.values())
    return total / n if n else 0.0


def ndcg_at_k(ranked, rel, k):
    """Linear gain (the grade itself). Some tools use 2**grade - 1, so state which you use."""
    dcg = sum(rel.get(d, 0) / math.log2(i + 2) for i, d in enumerate(ranked[:k]))
    ideal = sum(g / math.log2(i + 2) for i, g in enumerate(sorted(rel.values(), reverse=True)[:k]))
    return dcg / ideal if ideal else 0.0


if __name__ == "__main__":
    from sklearn.metrics import ndcg_score
    ranked = ["d3", "d1", "d7", "d2", "d9"]
    rel = {"d1": 3, "d2": 2, "d5": 1}
    print("P@3", round(precision_at_k(ranked, rel, 3), 3), "R@3", round(recall_at_k(ranked, rel, 3), 3))
    print("RR", reciprocal_rank(ranked, rel), "AP", round(average_precision(ranked, rel), 3))
    mine = ndcg_at_k(ranked, rel, 5)
    ids = ["d3", "d1", "d7", "d2", "d9", "d5"]
    scores = [6, 5, 4, 3, 2, 1]                      # same order as `ranked`, d5 last
    theirs = ndcg_score([[rel.get(d, 0) for d in ids]], [scores], k=5)
    print("nDCG@5", round(mine, 4), "sklearn", round(float(theirs), 4))
    assert abs(mine - theirs) < 1e-9
