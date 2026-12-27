"""E65. Detect a shared outline with no competing candidate, in disjoint blocks."""

import argparse
import asyncio
import hashlib
import json
import random
from collections import Counter
from itertools import combinations
from statistics import fmean

from storybench.config import DATA
from storybench.validate.closeness import TWICETOLD, overlap
from storybench.validate.consult import UNSAFE
from storybench.validate.forks import COMPARE, Judgment
from storybench.validate.forks_report import checked
from storybench.validate.leads import both, labels
from storybench.validate.leads_writer import MODELS
from storybench.validate.trajectory_packets import Study
from storybench.validate.trajectory_report import interval, rate
from storybench.validate.turns import digest, frozen

ROOT = DATA / "validation" / "rewrites"
FILES = {
    "ai_original": "e8e5c265db028e0268c7db2ae2892c9bab45305b06ed1ddf9111516868f06210",
    "human_rewrite": "64fb01143a8d1687948a54fe5fabf872f741b3d758ae18ac00e26423ef4d2db7",
}
CELLS = ((0, 0), (0, 1), (1, 0), (1, 1))


def load():
    import pyarrow.parquet as pq
    tables = []
    for stem, signature in FILES.items():
        path = TWICETOLD / (stem + ".parquet")
        if hashlib.sha256(path.read_bytes()).hexdigest() != signature:
            raise ValueError(f"Unexpected TwiceTold file {stem}")
        table = {r["story"]: r["text"].strip() for r in pq.read_table(path, columns=["text", "story"]).to_pylist()}
        if len(table) != 50 or any(UNSAFE.search(t) or not t for t in table.values()):
            raise ValueError("Unexpected release size, missing text or possible contact information")
        tables.append(table)
    if tables[0].keys() != tables[1].keys() or len(set(tables[0].values()) | set(tables[1].values())) != 100:
        raise ValueError("Expected 50 distinct original and rewrite pairs")
    return tables


def blocks(a, b):
    if len(a) % 2 or a.keys() != b.keys():
        raise ValueError("Expected two aligned tables of even size")
    def distance(pair):
        i, j = pair
        return -(overlap(a[i], b[j]) + overlap(a[j], b[i])), i, j
    seen, pairs = set(), []
    for i, j in sorted(combinations(sorted(a), 2), key=distance):
        if i not in seen and j not in seen:
            seen.update((i, j))
            pairs.append((i, j))
    return dict(enumerate(pairs))


def comparisons(a, b, groups, name):
    rng = random.Random("rewrites/" + name)
    rows = {}
    for g, ids in groups.items():
        # Exactly one linked and one crossed case with the original on each side.
        orientation = {True: rng.sample(["AB", "BA"], 2), False: rng.sample(["AB", "BA"], 2)}
        rows[g] = {}
        for x, y in CELLS:
            order = orientation[x == y].pop()
            rows[g][x, y] = dict(sorted(zip(order, (a[ids[x]], b[ids[y]]))))
    return rows


def score(data):
    if data.keys() != MODELS.keys():
        raise ValueError("Expected two readers")
    results = {}
    for name, calls in data.items():
        checked(calls, set(CELLS), 25)
        if any(t not in {"M", "D", "U"} for r in calls.values() for t in r.values()):
            raise ValueError("Unexpected comparison label")
        def tally(linked):
            return dict(Counter(row[x, y] for row in calls.values() for x, y in CELLS if (x == y) == linked))
        linked, crossed = tally(True), tally(False)
        passed = (linked.get("M", 0) >= 35 and crossed.get("M", 0) <= 3 and
                  crossed.get("D", 0) >= 40 and linked.get("U", 0) + crossed.get("U", 0) <= 10)
        results[name] = {
            "linked": linked, "crossed": crossed, "pass": passed,
            "sensitivity": interval(fmean(r[x, x] == "M" for x in (0, 1)) for r in calls.values()),
            "rejection": interval(fmean(r[x, 1-x] == "D" for x in (0, 1)) for r in calls.values()),
            "blocks": rate(all(r[x, y] == ("M" if x == y else "D") for x, y in CELLS)
                           for r in calls.values()),
        }
    first, second = data.values()
    return {**results, "pass": all(r["pass"] for r in results.values()),
            "agreement": interval(fmean(r[k] == second[i][k] for k in CELLS) for i, r in first.items()),
            "linked_agreement": interval(fmean(r[x, x] == second[i][x, x] for x in (0, 1))
                                         for i, r in first.items())}


def summary(a, b, groups):
    def sim(linked):
        return fmean(overlap(a[ids[x]], b[ids[y]]) for ids in groups.values()
                     for x, y in CELLS if (x == y) == linked)
    return {"linked_similarity": sim(True), "crossed_similarity": sim(False),
            "original_words": fmean(len(t.split()) for t in a.values()),
            "rewrite_words": fmean(len(t.split()) for t in b.values())}


async def run(phase):
    a, b = load()
    groups = blocks(a, b)
    study = Study(live=phase == "read", root=ROOT)
    try:
        design = {name: comparisons(a, b, groups, name) for name in MODELS}
        frozen(ROOT / "selection.json", {"blocks": digest(groups), "sources": FILES},
               create=phase == "prepare")
        if phase == "prepare":
            print(digest(groups))
            return
        readings = await both(study, "relation", design.__getitem__, COMPARE, Judgment, 5)
        if phase == "report":
            result = {**score(labels(readings, "call")), **summary(a, b, groups),
                      "packets": digest(study.manifest)}
            frozen(ROOT / "results.json", result, create=True)
            print(json.dumps(result, indent=2))
    finally:
        await study.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("prepare", "read", "report"))
    asyncio.run(run(parser.parse_args().phase))
