"""E77. Do cliffhangers affect wanting another installment more than enjoyment?"""

import argparse
import csv
import hashlib
import json

import numpy as np

from storybench.config import DATA
from storybench.validate.turns import frozen

ROOT = DATA / "validation" / "installments"
INPUT = DATA / "external" / "cliffhangers"
SHA = {"study1": "f67e91476955f5a17b3259894c75ae1ed8c8f7708498802615b02f1a71481621",
       "study2": "0f2de979017827cce12983e4182c785f1bf61a9d5b58117682d03e82086e5b6e"}
SIZES = {"study1": (72, 70, 60), "study2": (96, 91, 86)}
ARMS = {"1": "protagonist", "2": "antagonist", "3": "cliff"}
FIELDS = ("dffi_2", "dffi_1", "dffi_avg", "enjoy_avg")
MEASURES = ("series", "resolution", "combined", "enjoyment")


def parse(records, sizes):
    arms = {k: [] for k in ARMS.values()}
    empty = 0
    for record in records:
        arm = record["condition"].strip()
        if not arm and not any(record[k].strip() for k in FIELDS):
            empty += 1
            continue
        if arm not in ARMS:
            raise ValueError("Unexpected condition")
        series, resolution, combined, enjoyment = (float(record[k]) for k in FIELDS)
        if (series not in range(1, 6) or resolution not in range(1, 6)
                or combined != (series+resolution)/2 or not 1 <= enjoyment <= 7):
            raise ValueError("Unexpected rating or desire average")
        arms[ARMS[arm]].append((series, resolution, combined, enjoyment))
    if empty != 1 or tuple(map(len, arms.values())) != sizes:
        raise ValueError("Unexpected sample sizes or missing condition")
    return {k: np.array(v) for k, v in arms.items()}


def load(name):
    path = INPUT / (name+"_data.csv")
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA[name]:
        raise ValueError("Requires the original OSF release")
    with path.open(encoding="utf-8-sig", newline="") as source:
        return parse(csv.DictReader(source), SIZES[name])


def counts(n, rng, draws):
    # One weight per reader for every outcome. Row zero is the original sample.
    return np.vstack((np.ones(n, dtype=int), rng.multinomial(n, np.full(n, 1/n), size=draws)))


def stats(values):
    return {"estimate": float(values[0]), "ci90": np.quantile(values[1:], [.05, .95]).tolist()}


def compare(a, b, wa, wb):
    if a.shape[1] != len(FIELDS) or b.shape[1] != len(FIELDS) or len(wa) != len(wb):
        raise ValueError("Expected complete aligned outcomes and resamples")
    result, prob = {}, {}
    for j, name in enumerate(MEASURES):
        x, y = a[:, j], b[:, j]
        score = .5+.5*np.sign(x[:, None]-y)
        # A and B are independent people. Aggregate all pairs by multiplicity.
        prob[name] = ((wa @ score)*wb).sum(axis=1)/(len(x)*len(y))
        diff = wa @ x/len(x)-wb @ y/len(y)
        result[name] = {"probability": stats(prob[name]), "difference": stats(diff),
                        "tie": float((score == .5).mean())}
    gap = stats(prob["series"]-prob["enjoyment"])
    return {**result, "over_enjoyment": gap, "over_resolution": stats(prob["series"]-prob["resolution"])}


def group_summary(x):
    return {"n": len(x), "mean": dict(zip(MEASURES, x.mean(axis=0).tolist(), strict=True)),
            "high": {k: int((x[:, j] >= 4).sum()) for j, k in enumerate(MEASURES[:2])}}


def summarize(arms, draws=4000):
    rng = np.random.default_rng(0)
    weights = {k: counts(len(arms[k]), rng, draws) for k in ARMS.values()}
    result = {"groups": {k: group_summary(x) for k, x in arms.items()}}
    for left, right in (("cliff", "protagonist"), ("cliff", "antagonist"), ("protagonist", "antagonist")):
        result[left+"_"+right] = compare(arms[left], arms[right], weights[left], weights[right])
    main = result["cliff_protagonist"]
    s = main["series"]["probability"]
    d = main["over_enjoyment"]
    result["pass"] = s["estimate"] >= .55 and s["ci90"][0] > .5 and d["estimate"] > 0 and d["ci90"][0] > 0
    return result


def report():
    studies = {name: summarize(load(name)) for name in SHA}
    return {"pass": all(s["pass"] for s in studies.values()), "studies": studies, "sources": SHA}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("report",))
    parser.parse_args()
    result = report()
    frozen(ROOT / "results.json", result, create=True)
    print(json.dumps(result, indent=2))
