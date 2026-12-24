"""Free looks after E35 (exploration): the usual judges on model ranking, and the judge against single voters.

    python scripts/arena_models.py [JUDGE]
"""

import json
import math
import random
import sys

import numpy as np

from storybench.config import DATA
from storybench.metrics.stats import clustered_ci, group_means, paired_diff_ci
from storybench.validate import arena

show = lambda t: f"{t[0]:+.2f} ({t[1]:+.2f} to {t[2]:+.2f})"  # noqa: E731


def load(year, measure, judge):
    rows = [json.loads(x) for x in open(DATA / "validation" / "arena" / f"arena{year}_{measure}_{judge}.jsonl")]
    rows = [r for r in rows if r["right"] is not None]
    return {r["id"]: r for r in rows}, group_means((r["id"], r["right"]) for r in rows)


if __name__ == "__main__":
    judge = sys.argv[1] if len(sys.argv) > 1 else "claude-sonnet-5.5-cli"
    pooled = []
    for year in ("2024", ""):
        score = arena.board(DATA / "external" / "arena-board", arena.BOARDS[year])
        rated = lambda m: score.get(arena.ALIAS.get(m, m))  # noqa: E731,B023
        info, ours = load(year, "judge", judge)
        picks = {"judge": ours, "single vote": {i: 1.0 for i in ours}, "longer story": {i: info[i]["longer"] for i in info}}
        if not year:
            picks |= {m: load(year, m, judge)[1] for m in arena.OTHERS}
        ids = [i for i in info if all(i in p for p in picks.values())]
        judged = [i for i in ids if None not in (rated(info[i]["good_model"]), rated(info[i]["bad_model"])) and rated(info[i]["good_model"]) != rated(info[i]["bad_model"])]
        up = lambda i, v: v if rated(info[i]["good_model"]) > rated(info[i]["bad_model"]) else 1 - v  # noqa: E731,B023
        print(year or "2025", len(judged), "pairs with two scored models")
        for near in (False, True):
            use = [i for i in judged if not near or abs(info[i]["log_length"]) <= math.log(1.25)]
            means = {n: group_means((info[i]["group"], up(i, p[i])) for i in use) for n, p in picks.items()}
            for n in means:
                print(f"  {'similar length' if near else 'all'}: {n} {clustered_ci((info[i]['group'], up(i, picks[n][i])) for i in use)[0]:.2f}; judge minus it {show(paired_diff_ci(means['judge'], means[n]))}")
            if near is False:
                pooled += [((year, info[i]["group"]), up(i, ours[i]), up(i, 1.0)) for i in use]
        count = {}
        for i in ids:
            for m in (info[i]["good_model"], info[i]["bad_model"]):
                count[m] = count.get(m, 0) + 1
        models = [m for m in count if count[m] >= arena.MIN_PAIRS and rated(m) is not None]
        by = {}
        for i in ids:
            by.setdefault(info[i]["group"], []).append(i)

        def r_of(sample, pick):
            w = arena.strengths([(info[i]["bad_model"], info[i]["good_model"], -info[i]["log_length"], 1 - pick[i]) if k % 2 else
                                 (info[i]["good_model"], info[i]["bad_model"], info[i]["log_length"], pick[i]) for k, i in enumerate(sample)])
            here = [m for m in models if m in w]
            return np.corrcoef([w[m] for m in here], [rated(m) for m in here])[0, 1]
        rng, gs = random.Random(0), sorted(by)
        draws = [sorted(i for g in rng.choices(gs, k=len(gs)) for i in by[g]) for _ in range(300)]
        for n in picks:
            if n in ("judge", "longer story"):
                continue
            d = sorted(r_of(s, picks["judge"]) - r_of(s, picks[n]) for s in draws)
            print(f"  r with people's scores: judge {r_of(sorted(ids), picks['judge']):.2f}, {n} {r_of(sorted(ids), picks[n]):.2f}, difference {d[15]:+.2f} to {d[-15]:+.2f}")
    a, b = (group_means((g, r[k]) for g, *r in pooled) for k in (0, 1))
    print("both sets, judge minus single vote, all pairs", show(paired_diff_ci(a, b)), len(pooled))
