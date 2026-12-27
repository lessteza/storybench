"""E72. Find a planted plot among 352 candidates, entirely offline."""

import argparse
import asyncio
import json

import numpy as np

from storybench.config import DATA
from storybench.validate import passages, routes, routes_writer, trajectory
from storybench.validate.closeness import overlap
from storybench.validate.trajectory_packets import Study
from storybench.validate.trajectory_report import interval, rate
from storybench.validate.turns import digest, frozen

ROOT = DATA / "validation" / "library"
SHORT = ("choice", "motive", "consequence")
LONG = ("choice", "motive", "immediate", "lasting", "bearer")
K = (1, 3, 5, 10, 20)


async def inputs():
    earlier = Study(live=False)
    later = Study(root=routes_writer.ROOT, live=False)
    plots, cards, calls, *_ = await trajectory.synthetic(earlier)
    panel = trajectory.votes.sample()
    public = await trajectory.public_readings(earlier, panel)
    frozen(earlier.root / "blind.json", {"sample": digest(panel), "readings": digest(public)}, create=False)
    texts = await routes_writer.stories(later)
    old, new = await routes.consequences(later)
    queries, index, expanded = [], [], []
    for i in range(16):
        for k in ("source", "match", "foil", "independent"):
            record = ("\n\n".join(plots[i][k]["paragraphs"]), cards[i][k])
            (queries if k == "source" else index).append(record)
    for i in range(16):
        for k in ("source", "retelling", "later", "bearer"):
            (queries if k == "source" else index).append(("\n\n".join(texts[i][k]), old[0][i][k]))
            expanded.append(new[0][i][k])
    for i in range(64):
        index.extend((panel[i]["texts"][k], public[0][i][k]) for k in "abcd")
    records = queries + index
    if len(set(t for t, _ in records)) != 384:
        raise ValueError("Check duplicates or missing texts")
    return records, expanded, digest([earlier.manifest, later.manifest]), (calls, old, new)


def missing(card, field):
    return not card["pivot"] or card[field].strip().casefold().rstrip(".") == "unknown"


def encode(cards, fields, bank):
    return np.array([[np.zeros(passages.WIDTH) if missing(c, f) else bank[c[f]] for f in fields]
                     for c in cards])


def similarities(matrix, split):
    """One (query, candidate) matrix for each field."""
    return np.einsum("qfd,cfd->fqc", matrix[:split], matrix[split:])


def card_scores(records):
    cards = [c for _, c in records]
    pieces = [c[f] for c in cards for f in SHORT if not missing(c, f)]
    bank = {t: passages.unit(m.astype(float).mean(axis=0)) for t, m in passages.vectors(pieces)}
    return similarities(encode(cards, SHORT, bank), 32).mean(axis=0)


def ranks(scores, key):
    """Last position of a tied group, including the target."""
    if scores.ndim != 2 or len(key) != len(scores) or not np.isfinite(scores).all():
        raise ValueError("Expected finite scores for every query")
    return (scores >= scores[np.arange(len(key)), key, None]).sum(axis=1)


def metrics(positions):
    return {"median": float(np.median(positions)), "reciprocal": interval((1/positions).tolist()),
            "top": {str(k): rate((positions <= k).tolist()) for k in K}}


def placebo(by_field, key, draws=1000):
    rng = np.random.default_rng(0)
    hits = []
    for _ in range(draws):
        shuffled = np.mean([x[:, rng.permutation(x.shape[1])] for x in by_field], axis=0)
        hits.append(int((ranks(shuffled, key) <= 10).sum()))
    return {"median": float(np.median(hits)), "p95": float(np.quantile(hits, .95)),
            "draws": draws, "max": max(hits)}


def local_scores(related):
    if related.shape != (32, 3):
        raise ValueError("Expected 32 intended matches each followed by two alternatives")
    wins = related[:, 0, None] > related[:, 1:]
    precise = np.r_[wins[:16, 0], wins[16:].all(axis=1)]
    return {"exact": rate(precise.tolist()), "E51": rate(precise[:16].tolist()),
            "E54": rate(precise[16:].tolist()), "independent": rate(wins[:16, 1].tolist()),
            "later": rate(wins[16:, 0].tolist()), "bearer": rate(wins[16:, 1].tolist())}


def evaluate(scores):
    if scores.shape != (32, 352):
        raise ValueError("Expected 32 queries and 352 candidates")
    key = 3*np.arange(32)
    pos = ranks(scores, key)
    small = ranks(scores[:, :96], key)
    related = scores[np.arange(32)[:, None], key[:, None]+np.arange(3)]
    return {"all": metrics(pos), "E51": metrics(pos[:16]), "E54": metrics(pos[16:]),
            "synthetic_ten": rate((small <= 10).tolist()), "within": local_scores(related)}


def score(fields, full, words, expanded):
    cards = fields.mean(axis=0)
    key = 3*np.arange(32)
    results = {k: evaluate(s) for k, s in (("cards", cards), ("full", full), ("words", words))}
    control = placebo(fields, key)
    gain = interval(((ranks(cards, key) <= 10).astype(int)-(ranks(full, key) <= 10)).tolist())
    def hits(k):
        return results["cards"][k]["top"]["10"]["count"]
    local = results["cards"]["within"]
    return {**results, "shuffle": control, "difference": gain,
            "retrieval_pass": (hits("all") >= 27 and min(hits("E51"), hits("E54")) >= 12
                               and gain["mean"] >= .25 and gain["ci90"][0] > 0
                               and hits("all") > control["p95"]),
            "precision_pass": (local["exact"]["count"] >= 24
                               and min(local["E51"]["count"], local["E54"]["count"]) >= 11),
            "expanded_E54": rate((expanded[:, :1] > expanded[:, 1:]).all(axis=1).tolist())}


def report(records, extended):
    texts, cards = zip(*records, strict=True)
    pieces = [c[f] for data, names in ((cards, SHORT), (extended, LONG))
              for c in data for f in names if not missing(c, f)]
    bank = {t: passages.unit(m.astype(float).mean(axis=0)) for t, m in passages.vectors([*texts, *pieces])}
    fields = similarities(encode(cards, SHORT, bank), 32)
    full = similarities(np.array([bank[t] for t in texts])[:, None], 32)[0]
    words = np.array([[overlap(a, b) for b in texts[32:]] for a in texts[:32]])
    detail = encode(extended, LONG, bank).reshape(16, 4, 5, -1)
    expanded = np.einsum("qfd,qcfd->qcf", detail[:, 0], detail[:, 1:]).mean(axis=2)
    def coverage(rows, names):
        return {"n": len(rows), "no_decision": sum(not c["pivot"] for c in rows),
                "missing": {k: sum(missing(c, k) for c in rows) for k in names}}
    return {**score(fields, full, words, expanded),
            "coverage": {"queries": coverage(cards[:32], SHORT), "variants": coverage(cards[32:128], SHORT),
                         "background": coverage(cards[128:], SHORT), "expanded": coverage(extended, LONG)}}


async def run():
    rows, detail, signature, _ = await inputs()
    result = {**report(rows, detail), "inputs": signature, "encoder": passages.FILES}
    frozen(ROOT / "results.json", result, create=True)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("report",))
    parser.parse_args()
    asyncio.run(run())
