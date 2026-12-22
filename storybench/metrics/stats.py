"""Intervals that respect how the data are grouped.

Judging one pair in both orders gives two judgments but not two independent facts: with an order
consistency near 0.9 the second adds little. Intervals here resample whole groups (pairs, stories
or prompts) instead of single judgments.
"""

from __future__ import annotations

import random
from collections import defaultdict
from collections.abc import Hashable, Iterable


def group_means(items: Iterable[tuple[Hashable, float]]) -> dict[Hashable, float]:
    groups: dict[Hashable, list[float]] = defaultdict(list)
    for g, v in items:
        groups[g].append(float(v))
    return {g: sum(v) / len(v) for g, v in groups.items()}


def mean_ci(values: list[float], *, n: int = 4000, seed: int = 0, level: float = 0.90) -> tuple[float, float, float]:
    """Mean and percentile-bootstrap interval. Pass one value per independent group."""
    if not values:
        return (float("nan"),) * 3
    rng = random.Random(seed)
    k = len(values)
    means = sorted(sum(rng.choices(values, k=k)) / k for _ in range(n))
    tail = (1 - level) / 2
    return sum(values) / k, means[int(tail * n)], means[min(n - 1, int((1 - tail) * n))]


def clustered_ci(items: Iterable[tuple[Hashable, float]], **kw) -> tuple[float, float, float]:
    """Interval for a mean of judgments, resampling the groups they belong to."""
    return mean_ci(list(group_means(items).values()), **kw)


def paired_diff_ci(a: dict[Hashable, float], b: dict[Hashable, float], **kw) -> tuple[float, float, float, int]:
    """Mean of a - b over the groups both have, with its interval and the number of groups."""
    diffs = [a[g] - b[g] for g in a if g in b]
    return (*mean_ci(diffs, **kw), len(diffs))
