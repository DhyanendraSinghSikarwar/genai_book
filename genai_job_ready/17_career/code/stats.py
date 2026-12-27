"""Evaluation statistics: interval on a pass rate, and paired comparison of two versions."""
import math
import random


def wilson_interval(passed: int, total: int, z: float = 1.96) -> tuple[float, float]:
    if total <= 0:
        raise ValueError("total must be positive")
    p = passed / total
    denom = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denom
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denom
    return centre - half, centre + half


def mcnemar_exact(old: list[bool], new: list[bool]) -> tuple[int, int, float]:
    """Return (fixed, broken, two-sided p). Only cases that changed carry information."""
    fixed = sum((not a) and b for a, b in zip(old, new, strict=True))
    broken = sum(a and (not b) for a, b in zip(old, new, strict=True))
    n = fixed + broken
    if n == 0:
        return fixed, broken, 1.0
    tail = sum(math.comb(n, i) for i in range(min(fixed, broken) + 1)) / 2 ** n
    return fixed, broken, min(1.0, 2 * tail)


def paired_bootstrap(old: list[bool], new: list[bool], draws: int = 10_000,
                     seed: int = 0) -> tuple[float, float]:
    """95% interval for (new - old) pass rate, resampling whole cases."""
    diffs = [int(b) - int(a) for a, b in zip(old, new, strict=True)]
    rng = random.Random(seed)
    means = sorted(sum(rng.choices(diffs, k=len(diffs))) / len(diffs) for _ in range(draws))
    return means[int(0.025 * draws)], means[int(0.975 * draws) - 1]
