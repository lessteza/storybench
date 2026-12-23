"""How far readers agree on each story factor, and which factors go with liking the story. Free: no model calls.

    python scripts/reader_agreement.py HANNA_CSV ENDINGS_CSV PSYCHDEPTH_CSV

Each reader's ratings are first centred on that reader's own mean, so a harsh reader does not count as disagreement.
"r" is the correlation between two different readers on the same story. "with liking" is the correlation between one reader's
factor and a DIFFERENT reader's overall score, so a halo in one head cannot create it; it is then divided by the square root of
the two agreements, which estimates the link without rating noise. Intervals: 90%, resampling whole stories.
"""

import collections
import csv
import itertools
import random
import statistics as st
import sys

HANNA = ["Coherence", "Empathy", "Surprise", "Complexity", "Relevance"]
SETS = [("HANNA", 1, ["Story ID"], "Worker ID", HANNA, "Engagement"),
        ("HANNA, within each writer", 1, ["Story ID"], "Worker ID", HANNA, "Engagement", "Model"),
        ("Endings", 2, ["Stem", "Model"], "Annotator",
         ["Initiatory", "Predictable", "PostDictable", "Important", "ImmutViol", "Valence"], "PerformanceScore"),
        ("Psychological depth", 3, ["study_id"], "participant_id",
         ["authenticity_score", "empathy_score", "emotion_provoking_score", "narrative_complexity_score"], "engagement_score")]


def corr(xy):
    sx = sum(x * x for x, _ in xy) * sum(y * y for _, y in xy)
    return sum(x * y for x, y in xy) / sx ** 0.5 if sx else 0.0


def load(path, item, reader, cols, writer=None, sep=","):
    rows, wrote = [], {}
    for r in csv.DictReader(open(path, encoding="utf-8-sig", newline=""), delimiter=sep):
        wrote[tuple(r[k] for k in item)] = r.get(writer)
        try:
            rows.append((tuple(r[k] for k in item), r[reader], [float(r[c]) for c in cols]))
        except ValueError:
            continue
    own = collections.defaultdict(list)
    for _, u, v in rows:
        own[u].append(v)
    mean = {u: [st.mean(c) for c in zip(*vs)] for u, vs in own.items()}
    by = collections.defaultdict(dict)
    for i, u, v in rows:
        by[i][u] = [a - m for a, m in zip(v, mean[u])]
    if writer:  # compare stories by the same writer only: remove each writer's own mean
        got = collections.defaultdict(list)
        for i, v in by.items():
            got[wrote[i]] += v.values()
        avg = {w: [st.mean(c) for c in zip(*vs)] for w, vs in got.items()}
        by = {i: {u: [a - m for a, m in zip(x, avg[wrote[i]])] for u, x in v.items()} for i, v in by.items()}
    return [list(v.values()) for v in by.values() if len(v) > 1], len(own)


def pairs(stories, a, b):
    return [(x[a], y[b]) for s in stories for x, y in itertools.permutations(s, 2)]


def interval(stories, f, n=300):
    rng = random.Random(0)
    v = sorted(f([rng.choice(stories) for _ in stories]) for _ in range(n))
    return v[int(0.05 * n)], v[int(0.95 * n) - 1]


if __name__ == "__main__":
    csv.field_size_limit(10**9)
    for name, arg, item, reader, factors, liking, *writer in SETS:
        cols = [*factors, liking]
        stories, readers = load(sys.argv[arg], item, reader, cols, *writer)
        print(f"\n{name}: {len(stories)} stories, {readers} readers, {st.mean(map(len, stories)):.1f} per story; liking = {liking}")
        last = len(cols) - 1
        r_like = corr(pairs(stories, last, last))
        for k, c in enumerate(cols):
            r = corr(pairs(stories, k, k))
            lo, hi = interval(stories, lambda s: corr(pairs(s, k, k)))
            line = f"  {c:27} r {r:5.2f} ({lo:.2f} to {hi:.2f})"
            if k < last:
                x = corr(pairs(stories, k, last))
                lo, hi = interval(stories, lambda s: corr(pairs(s, k, last)))
                line += f"   with liking {x:5.2f} ({lo:.2f} to {hi:.2f})"
                line += f", without noise {x / (r * r_like) ** 0.5:5.2f}" if min(r, r_like) > 0.1 else ", without noise n/a"
            print(line)
