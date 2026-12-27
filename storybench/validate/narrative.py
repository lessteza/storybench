"""E74. Freeze unlabelled semantic and lexical predictions before using either answer key."""

import argparse
import hashlib
import json
import random
from statistics import fmean

import numpy as np

from storybench.config import DATA
from storybench.validate import passages
from storybench.validate.closeness import overlap
from storybench.validate.trajectory_report import interval
from storybench.validate.turns import digest, frozen

ROOT = DATA / "validation" / "narrative"
TRACKS = {
    "a": "93a180820ecff5b2ed93a3e25b3e41f0704780d76c16d0db78c0184134e77f99",
    "b": "bb5319cf2e85762e151a8b4a247d22d07d3e044b36711af2ee2dd49c2f45f5dd",
}
TEXTS = ("anchor_text", "text_a", "text_b")
METHODS = ("ordered", "reverse", "average", "nearest", "words")


def column(track, names):
    path = DATA / "external" / "narrative" / f"test_track_{track}_labels.jsonl"
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != TRACKS[track]:
        raise ValueError("Changed narrative task file")
    rows = []
    for line in data.splitlines():
        obj = json.loads(line)
        rows.append(tuple(obj[k] for k in names))
    if len(rows) != 400:
        raise ValueError("Expected 400 triples in each track")
    return rows


def disjoint(triples):
    order = list(range(len(triples)))
    random.Random(0).shuffle(order)
    used, ids = set(), []
    for i in order:
        if used.isdisjoint(triples[i]):
            used.update(triples[i])
            ids.append(i)
    return ids


def alignment(scores):
    """Best increasing matching. The empty prefix has score zero."""
    n, m = scores.shape
    if not n or not m:
        raise ValueError("Need at least one sentence per side")
    previous = [0.] * (m+1)
    for row in scores:
        level = [0.]
        for j, c in enumerate(row):
            level.append(max(level[-1], previous[j+1], previous[j]+float(c)-.20))
        previous = level
    return 2*previous[-1]/(n+m)


def similarities(a, b, vectors):
    x, y = vectors[a], vectors[b]
    mat = x @ y.T
    return {"ordered": alignment(mat), "reverse": alignment(mat[:, ::-1]),
            "average": float(passages.unit(x.mean(axis=0)) @ passages.unit(y.mean(axis=0))),
            "nearest": float((mat.max(axis=0).mean()+mat.max(axis=1).mean())/2),
            "words": overlap(a, b)}


def preference(gap):
    return 1. if gap > 0 else 0. if gap < 0 else .5


def predict(triples, vectors):
    out = []
    for anchor, a, b in triples:
        left, right = (similarities(anchor, x, vectors) for x in (a, b))
        out.append({"gaps": {k: left[k]-right[k] for k in METHODS},
                    "forward": [preference(v["ordered"]-v["reverse"]) for v in (left, right)]})
    return out


def evaluate(predictions, labels, *, resample=False):
    if len(predictions) != len(labels) or any(type(y) is not bool for y in labels):
        raise ValueError("Missing or non-boolean narrative labels")
    results, correct = {}, {}
    for name in METHODS:
        choices = [preference(p["gaps"][name]) for p in predictions]
        swapped = [preference(-p["gaps"][name]) for p in predictions]
        correct[name] = [z if y else 1-z for z, y in zip(choices, labels, strict=True)]
        results[name] = {"accuracy": fmean(correct[name]), "prefer_a": fmean(choices),
                         "ties": choices.count(.5),
                         "swapped": fmean(1-z if y else z for z, y in zip(swapped, labels, strict=True))}
    gains = {}
    for name in ("average", "reverse"):
        pairs = [a-b for a, b in zip(correct["ordered"], correct[name], strict=True)]
        gains[name] = interval(pairs) if resample else {"mean": fmean(pairs)}
    return {"methods": results, "gain": gains, "n": len(labels), "a_closer": fmean(labels),
            "intact": fmean(v for p in predictions for v in p["forward"])}


def score(predictions, labels, ids):
    tracks = {k: evaluate(predictions[k], labels[k]) for k in TRACKS}
    all_p = sum((predictions[k] for k in TRACKS), [])
    all_y = sum((labels[k] for k in TRACKS), [])
    subset = evaluate([all_p[i] for i in ids], [all_y[i] for i in ids], resample=True)
    passed = (all(r["methods"]["ordered"]["accuracy"] >= .60 and r["intact"] >= .75
                  and all(x["mean"] >= .03 for x in r["gain"].values()) for r in tracks.values())
              and all(x["ci90"][0] > 0 for x in subset["gain"].values()))
    return {"pass": passed, "tracks": tracks, "disjoint": subset}


def run(phase):
    triples = {k: column(k, TEXTS) for k in TRACKS}
    merged = sum(triples.values(), [])
    if any(len(set(t)) != 3 or not all(t) for t in merged):
        raise ValueError("Expected three distinct nonempty summaries")
    vectors = {t: m.astype(float) for t, m in passages.vectors(t for row in merged for t in row)}
    predictions = {k: predict(rows, vectors) for k, rows in triples.items()}
    ids = disjoint(merged)
    lock = {"tracks": TRACKS, "encoder": passages.FILES, "selection": digest(ids),
            "predictions": digest(predictions), "n": len(ids)}
    frozen(ROOT / "before.json", lock, create=phase == "predict")
    if phase == "predict":
        print(json.dumps(lock))
        return
    labels = {k: [y for y, in column(k, ("text_a_is_closer",))] for k in TRACKS}
    result = {**score(predictions, labels, ids), "predictions": lock["predictions"]}
    frozen(ROOT / "results.json", result, create=True)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("predict", "report"))
    run(parser.parse_args().phase)
