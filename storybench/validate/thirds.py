"""E75. Reader-reported outcome relevance and position in a public plot summary."""

import argparse
import json
import random
from statistics import fmean

from storybench.validate import narrative, passages
from storybench.validate.turns import digest, frozen

ROOT = narrative.ROOT.parent / "thirds"


def positions(m):
    k = (len(m)+2)//3
    if 2*k > len(m):
        raise ValueError("Overlapping summary segments")
    return {k: passages.unit(part.mean(axis=0)) for k, part in
            (("first", m[:k]), ("last", m[-k:]), ("whole", m))}


def predict(texts, bank):
    anchor, a, b = (bank[t] for t in texts)
    values = {k: float(anchor[k] @ a[k] - anchor[k] @ b[k]) for k in anchor}
    values["both"] = (values["first"]+values["last"])/2
    return values


def row(scores, fields):
    y, outcome, action, labels = fields
    if (len(outcome) != len(action) or len(action) != len(labels) or len(labels) not in (2, 3)
            or any(type(b) is not bool for b in [y, *outcome, *action, *labels])):
        raise ValueError("Expected two or three complete votes with aspect flags")
    return {"outcomes": min(2, sum(outcome)), "actions": min(2, sum(action)),
            "readers": len(labels),
            "correct": {k: narrative.preference(g if y else -g) for k, g in scores.items()}}


def difference(r):
    return r["correct"]["last"]-r["correct"]["first"]


def grouped(rows, aspect, resample=False):
    parts = [[r for r in rows if r[aspect] == j] for j in range(3)]
    result = {}
    for key, part in zip(("none", "one", "two_plus"), parts, strict=True):
        if not part:
            result[key] = {"n": 0}
            continue
        result[key] = {"n": len(part), "difference": fmean(map(difference, part)),
                       **{k: fmean(r["correct"][k] for r in part) for k in part[0]["correct"]}}
    result["contrast"] = None
    if parts[0] and parts[2]:
        result["contrast"] = result["two_plus"]["difference"] - result["none"]["difference"]
        if resample:
            rng = random.Random(0)
            a, b = ([difference(r) for r in parts[j]] for j in (2, 0))
            draws = sorted(fmean(rng.choices(a, k=len(a)))-fmean(rng.choices(b, k=len(b)))
                           for _ in range(4000))
            result["ci90"] = [draws[200], draws[3800]]
    return result


def evaluate(rows, ids):
    all_rows = sum(rows.values(), [])
    result = {}
    for aspect in ("outcomes", "actions"):
        result[aspect] = {"tracks": {k: grouped(rs, aspect) for k, rs in rows.items()},
                          "disjoint": grouped([all_rows[i] for i in ids], aspect, resample=True),
                          "voters": {str(n): grouped([r for r in all_rows if r["readers"] == n], aspect)
                                     for n in (2, 3)}}
    main = result["outcomes"]
    result["pass"] = (all(x["contrast"] is not None and x["contrast"] >= .05 and x["two_plus"]["difference"] > 0
                          for x in main["tracks"].values()) and main["disjoint"].get("ci90", [0])[0] > 0)
    return result


def run():
    triples = {k: narrative.column(k, narrative.TEXTS) for k in narrative.TRACKS}
    merged = sum(triples.values(), [])
    ids = narrative.disjoint(merged)
    lock = json.loads((narrative.ROOT / "before.json").read_text())
    if lock["selection"] != digest(ids) or lock["tracks"] != narrative.TRACKS or lock["encoder"] != passages.FILES:
        raise ValueError("E74 sample changed")
    bank = {t: positions(m.astype(float)) for t, m in passages.vectors(t for r in merged for t in r)}
    rows = {}
    for k, items in triples.items():
        labels = narrative.column(k, ("text_a_is_closer", "outcomes", "course_of_actions", "human_labels"))
        rows[k] = [row(predict(t, bank), f) for t, f in zip(items, labels, strict=True)]
    result = {**evaluate(rows, ids), "E74": digest(lock)}
    frozen(ROOT / "results.json", result, create=True)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("report",))
    parser.parse_args()
    run()
