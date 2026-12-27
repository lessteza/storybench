"""E73. Bound first-accepted retrieval without assigning labels to unseen pairs."""

import argparse
import asyncio
import json
from collections import Counter

import numpy as np

from storybench.validate import library
from storybench.validate.routes_report import judged
from storybench.validate.trajectory_report import matches, rate
from storybench.validate.turns import digest, frozen

ROOT = library.ROOT.parent / "verify_library"
DEPTHS = (1, 3, 5, 10, 20, 352)


def decisions(calls, later):
    labels = []
    for i in range(16):
        keys = {"match": 3*i, "foil": 3*i+1, "independent": 3*i+2,
                "other": 3*((i+1) % 16)+2}
        labels.append({keys[k]: matches(calls[i][k]) for k in keys})
    for i, r in enumerate(judged(*later, n=16), 16):
        labels.append({3*i+j: r[k] for j, k in enumerate(("retelling", "later", "bearer"))})
    return labels


def classify(values, key, known, k):
    """Order of non-target items cannot affect whether the designated target is first."""
    if known.get(key) is None:
        raise ValueError("Expected a prior decision for the planted item")
    ahead = [int(i) for i in np.flatnonzero(values >= values[key]) if i != key]
    if len(ahead) >= k:
        return "outside", 0
    if not known[key]:
        return "rejected", 0
    if any(known.get(i) is True for i in ahead):
        return "blocked", 0
    missing = sum(known.get(i) is None for i in ahead)
    return ("unresolved", missing) if missing else ("returned", 0)


def bounds(results):
    labels = Counter(label for label, _ in results)
    return {"counts": dict(labels), "unknown_ahead": sum(n for _, n in results),
            "lower": rate(label == "returned" for label, _ in results),
            "upper": rate(label in ("returned", "unresolved") for label, _ in results)}


def check(scores, labels):
    out = {}
    for k in DEPTHS:
        rows = [classify(values, 3*i, known, k)
                for i, (values, known) in enumerate(zip(scores, labels, strict=True))]
        out[str(k)] = {"all": bounds(rows), "E51": bounds(rows[:16]), "E54": bounds(rows[16:])}
    return out


async def run():
    stories, _, signature, (calls, old, new) = await library.inputs()
    prior = json.loads((library.ROOT / "results.json").read_text())
    scores = library.card_scores(stories)
    if prior["inputs"] != signature or prior["cards"] != library.evaluate(scores):
        raise ValueError("E72 replay changed")
    expanded = check(scores, decisions(calls, new))
    simple = check(scores, decisions(calls, old))
    n = {k: v["lower"]["count"] for k, v in expanded["10"].items()}
    result = {"pass": n["all"] >= 20 and min(n["E51"], n["E54"]) >= 8,
              "expanded": expanded, "simple": simple, "E72": digest(prior)}
    frozen(ROOT / "results.json", result, create=True)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("report",))
    parser.parse_args()
    asyncio.run(run())
