"""Bradley-Terry ratings from pairwise outcomes, with a prompt-level bootstrap."""

from __future__ import annotations

import math
import random
from collections import defaultdict


def fit(outcomes: list[tuple[str, str]], iters: int = 500) -> dict[str, float]:
    """outcomes: (winner, loser) pairs. Returns log-strengths centred at 0.

    A weak prior (one virtual win and loss against a strength-1 reference) keeps
    ratings finite when a player wins or loses everything.
    """
    players = sorted({p for pair in outcomes for p in pair})
    wins: dict[str, float] = defaultdict(float)
    games: dict[tuple[str, str], float] = defaultdict(float)
    for w, l in outcomes:
        wins[w] += 1
        games[(w, l)] += 1
        games[(l, w)] += 1
    p = {x: 1.0 for x in players}
    for _ in range(iters):
        new = {}
        for i in players:
            denom = sum(games[(i, j)] / (p[i] + p[j]) for j in players if j != i) + 2 / (p[i] + 1)
            new[i] = (wins[i] + 1) / denom
        g = math.exp(sum(math.log(v) for v in new.values()) / len(new))
        p = {k: v / g for k, v in new.items()}
    return {k: math.log(v) for k, v in p.items()}


def bootstrap(outcomes_by_prompt: dict[str, list[tuple[str, str]]], n: int = 300,
              seed: int = 0) -> dict[str, tuple[float, float]]:
    """90% interval for each player's rating, resampling prompts with replacement."""
    rng = random.Random(seed)
    prompts = sorted(outcomes_by_prompt)
    samples: dict[str, list[float]] = defaultdict(list)
    for _ in range(n):
        drawn = [o for p in rng.choices(prompts, k=len(prompts)) for o in outcomes_by_prompt[p]]
        for k, v in fit(drawn, iters=200).items():
            samples[k].append(v)
    out = {}
    for k, vals in samples.items():
        vals.sort()
        out[k] = (vals[int(0.05 * len(vals))], vals[int(0.95 * len(vals)) - 1])
    return out
