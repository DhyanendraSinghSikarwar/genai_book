"""Four small runs behind the numbers in chapter section 4."""
import numpy as np
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import make_pipeline

from metrics import precision_recall_f1
from stats import mcnemar_exact, paired_bootstrap, wilson_interval


def leakage(seed: int) -> tuple[float, float]:
    """Random features, random labels: honest accuracy must be near 0.5."""
    rng = np.random.default_rng(seed)
    x = rng.normal(size=(100, 5000))
    y = rng.permutation([0, 1] * 50)
    folds = StratifiedKFold(5, shuffle=True, random_state=seed)
    model = LogisticRegression(max_iter=1000)
    picked = SelectKBest(f_classif, k=20).fit_transform(x, y)  # WRONG: saw all labels
    leaky = cross_val_score(model, picked, y, cv=folds).mean()
    pipe = make_pipeline(SelectKBest(f_classif, k=20), model)  # RIGHT: refit per fold
    honest = cross_val_score(pipe, x, y, cv=folds).mean()
    return leaky, honest


def bias_variance(degree: int, seeds: int = 200) -> tuple[float, float]:
    train, test = [], []
    for seed in range(seeds):
        rng = np.random.default_rng(seed)
        x, x_new = rng.uniform(-1, 1, 30), rng.uniform(-1, 1, 500)
        f = lambda v: np.sin(3 * v)
        y, y_new = f(x) + rng.normal(0, 0.3, 30), f(x_new) + rng.normal(0, 0.3, 500)
        poly = np.polynomial.Polynomial.fit(x, y, degree)
        train.append(np.mean((poly(x) - y) ** 2))
        test.append(np.mean((poly(x_new) - y_new) ** 2))
    return float(np.median(train)), float(np.median(test))


def main() -> None:
    runs = [leakage(s) for s in range(10)]
    print("leakage, mean of 10 seeds: leaky %.2f, honest %.2f" % tuple(np.mean(runs, axis=0)))
    for degree in (1, 4, 15):
        print("degree %2d: train MSE %.3f, test MSE %.3f (medians)" % (degree, *bias_variance(degree)))
    truth = [1] * 10 + [0] * 990
    p, r, f1 = precision_recall_f1(truth, [0] * 1000)
    print("always-negative: accuracy 0.99, precision %.2f, recall %.2f, F1 %.2f" % (p, r, f1))
    old = [True] * 34 + [False] * 6 + [True] * 2 + [False] * 8  # 36 of 50
    new = [True] * 34 + [True] * 6 + [False] * 2 + [False] * 8  # 40 of 50
    print("old 36/50 interval %.2f-%.2f" % wilson_interval(36, 50))
    print("new 40/50 interval %.2f-%.2f" % wilson_interval(40, 50))
    print("fixed %d, broken %d, McNemar p %.2f" % mcnemar_exact(old, new))
    print("paired bootstrap for the difference %.2f to %.2f" % paired_bootstrap(old, new))


if __name__ == "__main__":
    main()
