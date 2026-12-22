"""Bradley-Terry ratings from pairwise outcomes, with a bootstrap over prompts, samples and judges."""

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


def hierarchical(rows: list[dict], n: int = 300, seed: int = 0) -> dict:
    """Bootstrap over every source of noise: prompts, then samples within a prompt, then judges.

    rows: judgments with prompt_id, judge, story_a, story_b, writer_a, writer_b, winner_writer.
    Returns {"ci": {writer: (lo, hi)}, "rank": {writer: (best, worst)}, "beats": {(a, b): share}}
    with 90% intervals. beats[(a, b)] is the share of resamples in which a is rated above b.
    """
    rng = random.Random(seed)
    tree: dict[str, dict[str, dict[str, list]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for r in rows:
        if r.get("winner_writer"):
            loser = r["writer_b"] if r["winner_writer"] == r["writer_a"] else r["writer_a"]
            sample = r["story_a"].rsplit("__s", 1)[-1]  # pairs are matched on sample index
            tree[r["prompt_id"]][sample][r["judge"]].append((r["winner_writer"], loser))
    if not tree:
        return {"ci": {}, "rank": {}, "beats": {}}
    judges = sorted({j for p in tree.values() for s in p.values() for j in s})
    players = sorted({w for p in tree.values() for s in p.values() for j in s.values() for o in j for w in o})
    prompts = sorted(tree)
    scores: dict[str, list[float]] = defaultdict(list)
    ranks: dict[str, list[int]] = defaultdict(list)
    beats: dict[tuple[str, str], int] = defaultdict(int)
    done = 0
    for _ in range(n):
        panel = rng.choices(judges, k=len(judges))
        drawn = []
        for p in rng.choices(prompts, k=len(prompts)):
            samples = sorted(tree[p])
            for s in rng.choices(samples, k=len(samples)):
                for j in panel:
                    drawn += tree[p][s].get(j, [])
        if not drawn:
            continue
        done += 1
        fitted = fit(drawn, iters=100)
        order = sorted(fitted, key=fitted.get, reverse=True)
        for i, w in enumerate(order, start=1):
            scores[w].append(fitted[w])
            ranks[w].append(i)
        for i, a in enumerate(order):
            for b in order[i + 1:]:
                beats[(a, b)] += 1

    def span(v):
        v = sorted(v)
        return v[int(0.05 * len(v))], v[max(0, int(0.95 * len(v)) - 1)]

    return {"ci": {w: span(scores[w]) for w in players if scores[w]},
            "rank": {w: span(ranks[w]) for w in players if ranks[w]},
            "beats": {(a, b): beats[(a, b)] / done for a in players for b in players if a != b}}
