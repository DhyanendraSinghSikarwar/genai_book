"""Is the difference real? Intervals, paired tests, sample size, and A/B checks."""
import math
import random
from statistics import NormalDist

Z = NormalDist()


def bootstrap_ci(scores, n=10_000, seed=0, level=0.95):
    rng = random.Random(seed)
    means = sorted(sum(rng.choices(scores, k=len(scores))) / len(scores) for _ in range(n))
    return means[int((1 - level) / 2 * n)], means[int((1 + level) / 2 * n) - 1]


def paired_diff_ci(old, new, **kw):
    """Same cases for both systems, so resample the per-case differences."""
    return bootstrap_ci([b - a for a, b in zip(old, new)], **kw)


def mcnemar_exact(old, new):
    """Two-sided exact test on the cases where the two systems disagree (pass/fail data)."""
    worse = sum(a and not b for a, b in zip(old, new))
    better = sum(b and not a for a, b in zip(old, new))
    n = worse + better
    if n == 0:
        return better, worse, 1.0
    tail = sum(math.comb(n, i) for i in range(min(worse, better) + 1)) / 2**n
    return better, worse, min(1.0, 2 * tail)


def sample_size(p_old, p_new, alpha=0.05, power=0.8):
    """Users needed PER GROUP to detect p_old -> p_new (two-sided test)."""
    za, zb = Z.inv_cdf(1 - alpha / 2), Z.inv_cdf(power)
    p = (p_old + p_new) / 2
    top = za * math.sqrt(2 * p * (1 - p)) + zb * math.sqrt(p_old * (1 - p_old) + p_new * (1 - p_new))
    return math.ceil((top / (p_new - p_old)) ** 2)


def two_proportion(success_a, n_a, success_b, n_b):
    p = (success_a + success_b) / (n_a + n_b)
    se = math.sqrt(p * (1 - p) * (1 / n_a + 1 / n_b))
    z = (success_b / n_b - success_a / n_a) / se
    return z, 2 * (1 - Z.cdf(abs(z)))


def srm_p_value(n_a, n_b, expected_share_a=0.5):
    """Sample ratio mismatch: did the traffic split come out as planned? (chi-square, 1 df)"""
    total = n_a + n_b
    ea, eb = total * expected_share_a, total * (1 - expected_share_a)
    chi2 = (n_a - ea) ** 2 / ea + (n_b - eb) ** 2 / eb
    return math.erfc(math.sqrt(chi2 / 2))


if __name__ == "__main__":
    from scipy import stats
    old = [1] * 40 + [0] * 10                                  # 80% on 50 cases
    new = [1] * 38 + [0] * 2 + [1] * 6 + [0] * 4               # 88%: fixes 6, breaks 2
    print("old", sum(old) / 50, bootstrap_ci(old), "new", sum(new) / 50, bootstrap_ci(new))
    print("paired difference CI", tuple(round(x, 3) for x in paired_diff_ci(old, new)))
    better, worse, p = mcnemar_exact(old, new)
    print("fixed", better, "broke", worse, "McNemar p", round(p, 3))
    assert abs(p - stats.binomtest(min(better, worse), better + worse).pvalue) < 1e-9
    print("users per group to see 0.80 -> 0.85:", sample_size(0.80, 0.85))
    print("users per group to see 0.80 -> 0.82:", sample_size(0.80, 0.82))
    print("A/B z, p:", tuple(round(x, 4) for x in two_proportion(800, 1000, 840, 1000)))
    p_srm = srm_p_value(5200, 4800)
    assert abs(p_srm - stats.chisquare([5200, 4800]).pvalue) < 1e-12
    print("SRM p for 5200 vs 4800:", f"{p_srm:.1e}")
