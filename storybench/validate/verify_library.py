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


def omission(values, key, known, k):
    """Remove one target and include all candidates tied at the cutoff."""
    values = np.asarray(values)
    if (values.ndim != 1 or not np.isfinite(values).all()
            or key not in range(len(values)) or k not in range(1, len(values))):
        raise ValueError("Expected finite scores and room for k other candidates")
    remaining = np.delete(np.arange(len(values)), key)
    cutoff = np.partition(values[remaining], -k)[-k]
    shortlist = remaining[values[remaining] >= cutoff]
    decisions = [known.get(int(i)) for i in shortlist]
    unknown = decisions.count(None)
    if True in decisions:
        outcome = "some_return"
    elif unknown:
        outcome = "undecided"
    else:
        outcome = "no_return"
    return outcome, len(shortlist), unknown


def coverage(scores, labels):
    """Count gaps in the known verdicts. A non-target hit need not be wrong."""
    if scores.shape != (32, 352):
        raise ValueError("Expected the complete E72 index")

    def summarize(rows):
        return {"n": len(rows), "counts": dict(Counter(v for v, _, _ in rows)),
                "pairs": sum(n for _, n, _ in rows),
                "missing": sum(m for _, _, m in rows),
                "missing_to_decide": sum(m for v, _, m in rows if v == "undecided")}
    out = {}
    for k in (1, 3):
        rows = [omission(values, 3*i, known, k)
                for i, (values, known) in enumerate(zip(scores, labels, strict=True))]
        out[str(k)] = {"all": summarize(rows), "E51": summarize(rows[:16]), "E54": summarize(rows[16:])}
    return out


async def run(phase="report"):
    stories, _, signature, (calls, old, new) = await library.inputs()
    prior = json.loads((library.ROOT / "results.json").read_text())
    scores = library.card_scores(stories)
    if prior["inputs"] != signature or prior["cards"] != library.evaluate(scores):
        raise ValueError("E72 replay changed")
    known = decisions(calls, new)
    expanded = check(scores, known)
    simple = check(scores, decisions(calls, old))
    n = {k: v["lower"]["count"] for k, v in expanded["10"].items()}
    result = {"pass": n["all"] >= 20 and min(n["E51"], n["E54"]) >= 8,
              "expanded": expanded, "simple": simple, "E72": digest(prior)}
    frozen(ROOT / "results.json", result, create=phase == "report")
    if phase == "coverage":
        # Keep this later diagnostic separate from the registered recovery results.
        result = coverage(scores, known)
        frozen(ROOT / "coverage.json", result, create=True)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("report", "coverage"))
    asyncio.run(run(parser.parse_args().phase))
