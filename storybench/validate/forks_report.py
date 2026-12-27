"""Frozen E57 and E58 calculations. One bootstrap unit per opening or family."""

from collections import Counter
from statistics import fmean

from storybench.validate.forks import ARMS, CUTS, PAIRS, VARIANTS, contrasts
from storybench.validate.forks_writer import assignment
from storybench.validate.routes_report import require
from storybench.validate.third_report import agree
from storybench.validate.trajectory_report import interval, rate


def checked(rows, keys, n):
    if any(set(row) != keys for row in require(rows, n)):
        raise ValueError("Missing or unexpected condition")


def comparison(cases, decisions, a, b, pairs=PAIRS, seed="e57", *, writers=None):
    if writers is None:
        writers = assignment()
    by_reader, repeats, position, order = {}, {}, {}, {}
    for reader, picks in decisions.items():
        _, key = contrasts(cases, reader, pairs, seed)
        by_reader[reader], repeats[reader], position[reader], order[reader] = [], [], [], []
        for i in sorted(cases):
            pair = [picks[i][a, b, j] for j in range(2)]
            if any(v not in (a, b, "pass") for v in pair):
                raise ValueError("Invalid preference")
            points = [agree(v, a) for v in pair]
            by_reader[reader].append(fmean(points))
            repeats[reader].append(agree(*pair))
            if key[i][a, b, 0]["A"] != a:
                points.reverse()
            position[reader].append(points)
            order[reader].append(pair)
    pooled = [fmean(row) for row in zip(*by_reader.values(), strict=True)]
    stability = [fmean(row) for row in zip(*repeats.values(), strict=True)]
    left, right = ([fmean(v[i][j] for v in position.values()) for i in sorted(cases)] for j in range(2))
    return {
        **interval(pooled),
        "openings": {"majority": sum(p > .5 for p in pooled), "split": pooled.count(.5),
                     "minority": sum(p < .5 for p in pooled)},
        "readers": {k: {**interval(v), "consistency": fmean(repeats[k]),
                        "pass_count": sum(p == "pass" for pair in order[k] for p in pair)}
                    for k, v in by_reader.items()},
        "writers": {w: interval(p for i, p in enumerate(pooled) if writers[i] == w)
                    for w in sorted(set(writers.values()))},
        "consistency": interval(stability), "when_A": fmean(left), "when_B": fmean(right),
        "position_gap": interval(x-y for x, y in zip(left, right, strict=True)),
    }


def preference_gate(primary):
    return (primary["mean"] >= .60 and primary["ci90"][0] > .50
            and all(v["mean"] > .50 for g in ("readers", "writers") for v in primary[g].values())
            and primary["consistency"]["mean"] >= .75)


def score57(cases, checks, decisions):
    if set(decisions) not in ({"codex", "opus"}, {"codex", "opus", "helium"}):
        raise ValueError("Wrong E57 readers")
    checked(cases, {*ARMS, "opening"}, 32)
    checked(checks, set(ARMS), 32)
    for picks in decisions.values():
        checked(picks, {(a, b, j) for a, b in PAIRS for j in range(2)}, 32)
    expected = {"route": 1, "question": 2, "detail": 2}
    lengths = [{k: len(row[k].split()) for k in ARMS} for row in require(cases, 32)]
    inspection = {
        "routes": rate(all(r[k]["routes_left"] == v for k, v in expected.items()) for r in require(checks, 32)),
        "length": rate(max(row.values()) * 4 <= min(row.values()) * 5 for row in lengths),
        "arms": {k: {"routes_correct": sum(r[k]["routes_left"] == expected[k] for r in checks.values()),
                     "new_question": sum(r[k]["new_question"] for r in checks.values()),
                     "mean_words": fmean(r[k] for r in lengths)} for k in ARMS},
    }
    scores = {a + "_" + b: comparison(cases, decisions, a, b) for a, b in PAIRS}
    primary = scores["route_detail"]
    diagnostic = (inspection["routes"]["count"] >= 24 and inspection["length"]["count"] >= 24
                  and preference_gate(primary))
    return {**scores, "checks": inspection, "observed_thresholds": diagnostic,
            "pass": diagnostic if "helium" in decisions else None}


def target(k, cut):
    if k == "motive":
        return "D"
    if cut == "hidden":
        return "U"
    return "M" if k == "match" else "D"


def evidence(rows):
    keys = {(k, cut) for k in VARIANTS for cut in CUTS}
    checked(rows, keys, 16)
    families = require(rows, 16)
    if any(v not in {"M", "U", "D"} for r in families for v in r.values()):
        raise ValueError("Invalid comparison")
    complete = rate(all(row[k] == target(*k) for k in keys) for row in families)
    summary = {cut: {k: dict(Counter(r[k, cut] for r in families)) for k in VARIANTS}
               for cut in CUTS}
    unknown = [k for k in VARIANTS if target(k, "hidden") == "U"]
    missing = Counter(row[k, "hidden"] for row in families for k in unknown)
    matched = rate(r["match", "full"] == "M" for r in families)
    early = rate(r["motive", "hidden"] == "D" for r in families)
    passed = (complete["count"] >= 12 and matched["count"] >= 13 and early["count"] >= 13
              and missing["D"] <= 2)
    return {"pass": passed, "complete": complete, "matched": matched, "early": early,
            "inconclusive": dict(missing), "counts": summary,
            "correct": {cut: rate(all(row[k, cut] == target(k, cut) for k in VARIANTS)
                                  for row in families) for cut in CUTS}}


def score58(calls):
    if set(calls) not in ({"codex"}, {"codex", "helium"}):
        raise ValueError("Wrong E58 readers")
    results = {k: evidence(rows) for k, rows in calls.items()}
    return {**results, "pass": all(r["pass"] for r in results.values()) if "helium" in calls else None}
