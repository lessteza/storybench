"""E70. Report split distributions for the same 26 transitions in a fixed book."""

import argparse
import json

import numpy as np

from storybench.config import DATA
from storybench.validate.chapters import FIELDS, SHA256, panel
from storybench.validate.turns import frozen

ROOT = DATA / "validation" / "panels"


def direction(x, y):
    """Mean agreement across steps. A tie on either panel contributes half."""
    if x.shape != y.shape or x.ndim != 2 or not (np.isfinite(x).all() and np.isfinite(y).all()):
        raise ValueError("Expected aligned finite split x step matrices")
    return (.5 + .5*np.sign(x)*np.sign(y)).mean(axis=1)


def distribution(x):
    q = np.quantile(x, [.05, .50, .95])
    return {"median": float(q[1]), "range90": [float(q[0]), float(q[2])]}


def compare(cue, interest):
    interior = interest[:, 1:-1]
    early = direction(cue[:, :-2], interior)
    aligned = direction(cue[:, 1:-1], interior)
    late = direction(cue[:, 2:], interior)
    return {key: distribution(values) for key, values in {
        "all": direction(cue, interest), "earlier": early, "aligned": aligned, "later": late,
        "over_earlier": aligned-early, "over_later": aligned-late,
    }.items()}


def split(a, order, size):
    if size < 1 or 2*size > len(a) or not np.all(np.sort(order, axis=1) == np.arange(len(a))):
        raise ValueError("Expected disjoint panels from permutations of the readers")
    # Equal group sizes and integer sums avoid fractional rounding for ties.
    x = np.diff(a[order[:, :size]].sum(axis=1), axis=1)
    y = np.diff(a[order[:, -size:], :, 1].sum(axis=1), axis=1)
    results = {k: compare(x[:, :, i], y) for i, k in enumerate(FIELDS)}
    always_up = direction(np.ones_like(y), y)
    return {**results, "rise": distribution((y > 0).mean(axis=1)),
            "tie": distribution((y == 0).mean(axis=1)),
            "majority": distribution(np.maximum(always_up, 1-always_up))}


def gate(group):
    def reliable(label):
        s = group[label]["all"]
        return s["median"] >= .65 and s["range90"][0] > .5
    return (reliable("curious") and reliable("interesting") and
            all(group["curious"][key]["range90"][0] > 0 for key in ("over_earlier", "over_later")))


def report(a, draws=1000):
    if a.shape != (49, 27, len(FIELDS)):
        raise ValueError("Expected the E66 reader panel")
    rng = np.random.default_rng(0)
    order = np.array([rng.permutation(len(a)) for _ in range(draws)])
    groups = {str(size): split(a, order, size) for size in (6, 24)}
    return {"source": SHA256, "splits": draws, "groups": groups, "pass": gate(groups["24"])}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("report",))
    parser.parse_args()
    result = report(panel())
    frozen(ROOT / "results.json", result, create=True)
    print(json.dumps(result, indent=2))
