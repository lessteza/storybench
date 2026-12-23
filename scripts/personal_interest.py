"""Does a topic matter to a reader? Free, no model calls (plan-2026-12-23d.md, E26).

    python scripts/personal_interest.py HANNA_CSV PSYCHDEPTH_CSV

If it does, a reader who liked one story on a premise more than the other readers did should also like another story on that premise
more. Each rating is reduced by the reader's own mean and by the mean of the story's other readers; what is left is correlated between
two stories of one reader, on the same premise and on different ones. Do not use scores that rank a premise's stories against each other
(the endings data): they sum to a constant, which forces a negative correlation.
"""

import csv
import itertools
import random
import statistics as st
import sys
from collections import defaultdict

SETS = [("HANNA, engagement", 1, ["Prompt"], ["Story ID"], "Worker ID", "Engagement"),
        ("Psychological depth, engagement", 2, ["premise_id"], ["study_id"], "participant_id", "engagement_score"),
        ("Psychological depth, authenticity", 2, ["premise_id"], ["study_id"], "participant_id", "authenticity_score")]


def leftovers(rows):
    """(reader, premise, story, rating) -> {(reader, premise): [(story, what is left)]}"""
    own = defaultdict(list)
    for u, _, _, v in rows:
        own[u].append(v)
    rows = [(u, p, s, v - st.mean(own[u])) for u, p, s, v in rows if len(own[u]) > 2]
    story = defaultdict(dict)
    for u, _, s, v in rows:
        story[s][u] = v
    out = defaultdict(list)
    for u, p, s, v in rows:
        rest = [x for w, x in story[s].items() if w != u]
        if rest:
            out[u, p].append((s, v - st.mean(rest)))
    return out


def r(pairs):
    sx = sum(a * a for a, _ in pairs) * sum(b * b for _, b in pairs)
    return sum(a * b for a, b in pairs) / sx ** 0.5 if sx else float("nan")


def interval(groups, n=400):
    rng = random.Random(0)
    v = sorted(r([p for g in rng.choices(groups, k=len(groups)) for p in g]) for _ in range(n))
    return v[int(0.05 * n)], v[int(0.95 * n) - 1]


if __name__ == "__main__":
    csv.field_size_limit(10**9)
    for name, arg, premise, story, reader, score in SETS:
        rows, seen = [], set()
        for x in csv.DictReader(open(sys.argv[arg], encoding="utf-8-sig", newline="")):
            key = (x[reader], *(x[k] for k in story))
            if key in seen:
                continue
            seen.add(key)
            rows.append((x[reader], tuple(x[k] for k in premise), key[1:], float(x[score])))
        left = leftovers(rows)
        same = defaultdict(list)
        for (u, p), v in left.items():
            for (_, a), (_, b) in itertools.combinations(v, 2):
                same[p] += [(a, b), (b, a)]
        by_reader = defaultdict(list)
        for (u, p), v in left.items():
            by_reader[u].append([a for _, a in v])
        rng = random.Random(1)
        different = defaultdict(list)
        for u, premises in by_reader.items():
            for _ in range(min(400, 20 * len(premises)) if len(premises) > 1 else 0):
                x, y = rng.sample(premises, 2)
                a, b = rng.choice(x), rng.choice(y)
                different[u] += [(a, b), (b, a)]
        print(f"\n{name}: {len(rows)} ratings, {len({x[0] for x in rows})} readers")
        for label, g in (("same premise", same), ("different premises", different)):
            groups = [v for v in g.values() if v]
            lo, hi = interval(groups)
            print(f"  {label:19} r {r([p for v in groups for p in v]):+.2f} ({lo:+.2f} to {hi:+.2f}), {sum(map(len, groups)) // 2} story pairs")
