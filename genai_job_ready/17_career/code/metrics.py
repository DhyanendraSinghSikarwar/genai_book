"""Classification and ranking metrics from scratch."""
import math


def precision_recall_f1(truth: list[int], pred: list[int]) -> tuple[float, float, float]:
    tp = sum(t == 1 and p == 1 for t, p in zip(truth, pred, strict=True))
    fp = sum(t == 0 and p == 1 for t, p in zip(truth, pred, strict=True))
    fn = sum(t == 1 and p == 0 for t, p in zip(truth, pred, strict=True))
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def roc_auc(truth: list[int], score: list[float]) -> float:
    """Chance that a random positive scores above a random negative (ties count half)."""
    pos = [s for t, s in zip(truth, score) if t == 1]
    neg = [s for t, s in zip(truth, score) if t == 0]
    if not pos or not neg:
        raise ValueError("need both classes")
    wins = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)  # O(P*N), fine to explain
    return wins / (len(pos) * len(neg))


def recall_at_k(ranked: list, relevant: set, k: int) -> float:
    return len(set(ranked[:k]) & relevant) / len(relevant) if relevant else 0.0


def reciprocal_rank(ranked: list, relevant: set) -> float:
    return next((1 / i for i, d in enumerate(ranked, 1) if d in relevant), 0.0)


def ndcg_at_k(ranked: list, grades: dict, k: int) -> float:
    def dcg(values):
        return sum(g / math.log2(i + 1) for i, g in enumerate(values, 1))
    ideal = dcg(sorted(grades.values(), reverse=True)[:k])
    return dcg([grades.get(d, 0) for d in ranked[:k]]) / ideal if ideal else 0.0
