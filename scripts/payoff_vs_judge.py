"""Does the payoff question say anything the ordinary judge does not? Free, reads finished answers.

    python scripts/payoff_vs_judge.py PAYOFF_JSONL JUDGE_JSONL
"""

import json
import random
import sys

from storybench.metrics.stats import group_means, mean_ci, paired_diff_ci


def show(name, t):
    print(f"{name:52} {t[0]:+.2f} ({t[1]:+.2f} to {t[2]:+.2f})")


if __name__ == "__main__":
    ours, judge = (group_means((r["group"], r["right"]) for r in map(json.loads, open(f))
                               if r["right"] is not None and r.get("kind", "judge") == "judge") for f in sys.argv[1:3])
    g = sorted(set(ours) & set(judge))
    print(len(g), "pairs")
    show("payoff agrees with readers", mean_ci([ours[k] for k in g]))
    show("ordinary judge agrees with readers", mean_ci([judge[k] for k in g]))
    show("payoff minus judge", paired_diff_ci(ours, judge))
    show("payoff agrees with the judge", mean_ci([1 - abs(ours[k] - judge[k]) for k in g]))
    for name, keep in (("judge wrong", lambda v: v < 0.5), ("judge split", lambda v: v == 0.5), ("judge right", lambda v: v > 0.5)):
        v = [ours[k] for k in g if keep(judge[k])]
        if v:
            show(f"payoff where the {name} ({len(v)} pairs)", mean_ci(v))
    # both together: sum of the two votes; an even sum counts half
    both = {k: (lambda s: 1.0 if s > 1 else 0.5 if s == 1 else 0.0)(ours[k] + judge[k]) for k in g}
    show("both together", mean_ci(list(both.values())))
    show("both together minus judge", paired_diff_ci(both, judge))
    # what a payoff question would score where the judge is wrong if it only copied the judge with random slips
    rng, slip = random.Random(0), 1 - sum(1 - abs(ours[k] - judge[k]) for k in g) / len(g)
    copy = [sum((judge[k] if rng.random() > slip else 1 - judge[k]) for k in g if judge[k] < 0.5) / max(1, sum(judge[k] < 0.5 for k in g)) for _ in range(500)]
    print(f"a noisy copy of the judge would score {sum(copy) / 500:.2f} where the judge is wrong")
