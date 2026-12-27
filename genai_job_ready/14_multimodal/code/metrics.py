"""Metrics used across the chapter. Run this file to test them."""
import math
import re


def edit_distance(a, b):
    """Levenshtein distance between two sequences."""
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (x != y))
    return row[-1]


def normalise(text):
    """Lower case, drop punctuation except inside numbers, squeeze spaces."""
    text = text.lower()
    text = re.sub(r"(?<=\d),(?=\d)", "", text)          # 1,200 -> 1200
    text = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", text)     # keep 12.50
    text = re.sub(r"[^a-z0-9.\s]", " ", text)
    return " ".join(text.split())


def cer(reference, hypothesis):
    """Character error rate. Can be above 1 when the output has extra text."""
    r, h = " ".join(reference.split()), " ".join(hypothesis.split())
    return edit_distance(r, h) / max(1, len(r))


def wer(reference, hypothesis):
    """Word error rate after normalising both sides."""
    r, h = normalise(reference).split(), normalise(hypothesis).split()
    return edit_distance(r, h) / max(1, len(r))


def field_scores(truth, predicted):
    """Field-level precision, recall and F1. A missing field costs recall,
    a wrong value costs both."""
    given = {k: v for k, v in predicted.items() if v not in (None, "")}
    right = sum(normalise(str(truth.get(k, ""))) == normalise(str(v)) for k, v in given.items())
    precision = right / len(given) if given else 0.0
    recall = right / len(truth) if truth else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def cell_accuracy(truth_rows, predicted_rows):
    """Share of true table cells found at the same row and column."""
    total = right = 0
    for r, row in enumerate(truth_rows):
        for c, value in enumerate(row):
            total += 1
            if r < len(predicted_rows) and c < len(predicted_rows[r]):
                right += normalise(str(predicted_rows[r][c])) == normalise(str(value))
    return right / max(1, total)


def iou(a, b):
    """Overlap of two boxes (x0, y0, x1, y1): intersection over union."""
    w = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    h = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = w * h
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union else 0.0


def recall_at_k(ranked, relevant, k):
    return len(set(ranked[:k]) & set(relevant)) / len(relevant)


def reciprocal_rank(ranked, relevant):
    return next((1 / i for i, x in enumerate(ranked, 1) if x in relevant), 0.0)


def percentile(values, p):
    """Nearest-rank percentile."""
    ordered = sorted(values)
    return ordered[max(0, math.ceil(p / 100 * len(ordered)) - 1)]


if __name__ == "__main__":
    assert edit_distance("kitten", "sitting") == 3
    assert wer("Pay 1,200.50 now.", "pay 1200.50 now") == 0.0
    assert wer("the cat sat", "the cat") == 1 / 3
    p, r, f1 = field_scores({"a": "1", "b": "2"}, {"a": "1", "b": ""})
    assert (p, r) == (1.0, 0.5)
    assert cell_accuracy([["a", "1"]], [["a", "2"]]) == 0.5
    assert iou((0, 0, 2, 2), (1, 0, 3, 2)) == 1 / 3
    assert reciprocal_rank([3, 1, 2], {1}) == 0.5 and recall_at_k([3, 1, 2], {1, 2}, 2) == 0.5
    assert percentile([5, 1, 9, 3], 50) == 3 and percentile([5, 1, 9, 3], 95) == 9
    print("metrics ok")
