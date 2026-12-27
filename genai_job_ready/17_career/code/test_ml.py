import numpy as np
import pytest
from scipy.stats import binomtest
from sklearn import metrics as sk
from sklearn.feature_extraction.text import TfidfVectorizer

import logreg
from metrics import ndcg_at_k, precision_recall_f1, recall_at_k, reciprocal_rank, roc_auc
from stats import mcnemar_exact, paired_bootstrap, wilson_interval
from tfidf import tfidf


def test_metrics_classification_match_sklearn():
    rng = np.random.default_rng(1)
    truth = rng.integers(0, 2, 200).tolist()
    score = rng.random(200).round(1).tolist()  # rounded, so there are ties
    pred = [int(s > 0.5) for s in score]
    expected = sk.precision_recall_fscore_support(truth, pred, average="binary")[:3]
    assert precision_recall_f1(truth, pred) == pytest.approx(expected)
    assert roc_auc(truth, score) == pytest.approx(sk.roc_auc_score(truth, score))


def test_metrics_ranking():
    ranked, grades = ["d3", "d1", "d2", "d4"], {"d1": 3, "d2": 1}
    assert recall_at_k(ranked, {"d1", "d2"}, 2) == 0.5
    assert recall_at_k(ranked, {"d1", "d2"}, 3) == 1.0  # precision@3 would be 0.67
    assert reciprocal_rank(ranked, {"d1"}) == 0.5
    expected = sk.ndcg_score([[0, 3, 1, 0]], [[4, 3, 2, 1]], k=3)
    assert ndcg_at_k(ranked, grades, 3) == pytest.approx(expected)


def test_tfidf_matches_sklearn():
    docs = ["the cat sat", "the dog sat down", "a cat and a dog"]
    vectorizer = TfidfVectorizer(token_pattern=r"\S+")
    expected = vectorizer.fit_transform(docs).toarray()
    vocab, got = tfidf(docs)
    assert vocab == list(vectorizer.get_feature_names_out())
    assert np.allclose(got, expected)


def test_stats():
    old = [False] * 6 + [True] * 2 + [True] * 12
    new = [True] * 6 + [False] * 2 + [True] * 12
    fixed, broken, p = mcnemar_exact(old, new)
    assert (fixed, broken) == (6, 2)
    assert p == pytest.approx(binomtest(2, 8, 0.5).pvalue)
    low, high = wilson_interval(40, 50)
    ci = binomtest(40, 50).proportion_ci(method="wilson")
    assert (low, high) == pytest.approx((ci.low, ci.high), abs=1e-4)
    assert paired_bootstrap(old, old) == (0.0, 0.0)
    # Half the cases fixed, none broken: gain 0.5, interval about 0.40 to 0.60.
    before = [False] * 50 + [True] * 50
    assert paired_bootstrap(before, [True] * 100) == pytest.approx((0.40, 0.60), abs=0.02)


def test_logreg_learns_a_line():
    rng = np.random.default_rng(2)
    x = rng.normal(size=(400, 2))
    y = (x[:, 0] - x[:, 1] > 0).astype(int)
    w, b = logreg.fit(x, y)
    assert (logreg.predict(x, w, b) == y).mean() > 0.95


def test_logreg_needs_the_bias():
    rng = np.random.default_rng(3)
    x = rng.normal(size=(400, 2))
    y = (x[:, 0] > 0.8).astype(int)  # the boundary does not pass through zero
    w, b = logreg.fit(x, y, lr=0.5)
    assert (logreg.predict(x, w, b) == y).mean() > 0.95
