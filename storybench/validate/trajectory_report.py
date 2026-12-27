"""Frozen scoring rules for E51–53. All resampling units are whole families or prompts."""

from __future__ import annotations

import json
from statistics import fmean, median

from storybench.metrics.stats import mean_ci
from storybench.validate import trajectory_votes as votes
from storybench.validate.turns import digest, frozen

ELEMENTS = ("choice", "motive", "consequence")


def interval(xs):
    mean, lo, hi = mean_ci(list(xs))
    return {"mean": mean, "ci90": [lo, hi]}


def rate(xs):
    xs = list(xs)
    out = {"count": sum(xs), "n": len(xs), **interval(xs)}
    if out["mean"] in (0, 1):
        # Also report the exact binomial bound when the bootstrap collapses.
        bound = .05 ** (1 / len(xs))
        out["exact90"] = [bound, 1.] if out["mean"] else [0., 1 - bound]
    return out


def matches(record):
    return all(record[k] for k in ELEMENTS)


def plot_score(plots, cards, pairs):
    rows = list(sorted(plots))
    if rows != list(range(16)):
        raise ValueError("Expected all 16 families")
    errors = {i: {k: abs(story["pivot"] - cards[i][k]["pivot"]) if cards[i][k]["pivot"] else 99
                  for k, story in plots[i].items()} for i in rows}
    lengths = [len(" ".join(s["paragraphs"]).split()) for group in plots.values() for s in group.values()]
    complete = rate(matches(pairs[i]["match"]) and not matches(pairs[i]["foil"]) for i in rows)
    rates = {k: rate(matches(pairs[i][k]) for i in rows) for k in ("match", "foil", "independent", "other")}
    return {
        "pass": complete["count"] >= 12 and rates["foil"]["count"] <= 2 and rates["other"]["count"] <= 1,
        "complete": complete, "accepted": rates,
        "foil_motive": rate(matches(pairs[i]["foil"]) for i in rows[::2]),
        "foil_consequence": rate(matches(pairs[i]["foil"]) for i in rows[1::2]),
        "retained": {k: rate(pairs[i]["match"][k] for i in rows) for k in ELEMENTS},
        "words": [min(lengths), median(lengths), max(lengths)],
        "no_choice": sum(x == 99 for d in errors.values() for x in d.values()),
        "pivots": {str(t): interval(fmean(x <= t for x in d.values()) for d in errors.values())
                   for t in (0, 1)},
        "exact": {k: sum(d[k] == 0 for d in errors.values()) for k in plots[0]},
    }


def transition(desire, before, after, *, raw=False):
    """Integer units so equal scores tie exactly. Raw /100, weighted /10**8."""
    p, q = before["p_goal"], after["p_goal"]
    weight = desire * 4 * p * (100-p) if after["cause"] else 0
    return abs(q-p) * (1 if raw else weight)


def movement(initial, path, *, raw=False):
    return sum(transition(initial["desire"], a, b, raw=raw)
               for a, b in zip([initial, *path[:-1]], path, strict=True))


def arc(row, key):
    return [row[f"{key}{i}"] for i in range(2, 6)]


def path_score(initial, readings, aligned):
    if sorted(readings) != list(range(16)):
        raise ValueError("Expected all 16 families")
    rows = []
    for i, row in sorted(readings.items()):
        start = initial[i]["s"]
        hit, miss = row["s4"], row["failure"]
        tests = {
            "goal": aligned[i]["s"]["goal"],
            "hurdle": aligned[i]["s"]["hurdle"],
            "both": all(aligned[i]["s"].values()),
            "progress": hit["hurdle_state"] == "Y" and hit["goal_state"] == "O",
            "setback": miss["hurdle_state"] == "N" and miss["goal_state"] == "O",
            "direction": hit["p_goal"] > miss["p_goal"],
            "ending": row["s5"]["goal_state"] == ("Y" if i % 2 == 0 else "N"),
        }
        tests["states"] = all(tests[k] for k in ("progress", "setback", "direction", "ending"))
        tests["joint"] = tests["both"] and tests["states"]
        for raw in (False, True):
            prefix = "raw_" if raw else ""
            tests[prefix + "order"] = (movement(start, arc(row, "s"), raw=raw) >
                                       movement(start, arc(row, "r"), raw=raw))
            for k in ("surprise", "luck"):
                tests[prefix + k] = (transition(start["desire"], row["s3"], hit, raw=raw) >
                                     transition(start["desire"], row["s3"], row[k], raw=raw))
        rows.append(tests)
    criteria = {k: rate(row[k] for row in rows) for k in rows[0]}
    events = {}
    for key in ("s4", "failure", "surprise", "luck"):
        events[key] = {
            "cited": sum(bool(row[key]["cause"]) for row in readings.values()),
            "change": fmean(row[key]["p_goal"]-row["s3"]["p_goal"] for row in readings.values()),
            "hurdle": fmean(row[key]["p_hurdle"]-row["s3"]["p_hurdle"] for row in readings.values()),
        }
    return {"pass": all(criteria[k]["count"] >= 12 for k in ("joint", "order", "surprise", "luck")),
            "criteria": criteria, "beat4": events,
            "desire_range": [min(z["s"]["desire"] for z in initial.values()),
                             max(z["s"]["desire"] for z in initial.values())],
            "opening_desire": fmean(z["s"]["desire"] for z in initial.values())}


def predict(panel, cards, pairs, initial, readings):
    predictions = {}
    for i, case in panel.items():
        scores = {}
        for k in "ab":
            refs = [pairs[i][k + j] for j in "cd"]
            start, path = initial[i][k], arc(readings[i], k)
            scores[k] = {"strict": -sum(map(matches, refs)),
                         "elements": -sum(sum(r.values()) for r in refs),
                         "movement": movement(start, path),
                         "raw": movement(start, path, raw=True),
                         "length": len(case["texts"][k].split())}
        pred = {key: scores["a"][key] - scores["b"][key] for key in scores["a"]}
        # A missing choice must never win on apparent originality.
        if any(not c["pivot"] for c in cards[i].values()):
            pred["strict"] = pred["elements"] = 0
        predictions[str(i)] = pred
    return predictions


def credit(value):
    return 1.0 if value > 0 else 0.0 if value < 0 else .5


def reader_score(predictions, outcomes):
    if sorted(outcomes) != list(range(64)) or len(predictions) != 64:
        raise ValueError("Expected all 64 prompts")
    credits = {}
    for i, outcome in sorted(outcomes.items()):
        row = {**predictions[str(i)], "earlier": outcome["earlier"]}
        for k, diff in row.items():
            credits.setdefault(k, []).append(credit(diff * outcome["votes"]))
    result = {}
    for k, values in credits.items():
        result[k] = {"wins": values.count(1.), "ties": values.count(.5),
                     "losses": values.count(0.), **interval(values)}
    for k in ("movement", "strict"):
        target = result[k]
        for control in ("length", "earlier"):
            target["vs_" + control] = interval(a-b for a, b in zip(credits[k], credits[control], strict=True))
        target["pass"] = (target["ties"] <= 16 and target["mean"] >= .6 and target["ci90"][0] > .5
                          and target["vs_length"]["mean"] > 0 and target["vs_earlier"]["mean"] > 0)
    return result


def report(study, data, public, panel):
    plots, cards, pairs, initial, readings, aligned = data
    predictions = predict(panel, *public)
    frozen(study.root / "predictions.json", predictions, create=True)
    outcomes = votes.outcomes(panel)
    result = {
        "e51": plot_score(plots, cards, pairs),
        "e52": path_score(initial, readings, aligned),
        "e53": reader_score(predictions, outcomes),
        "public_diagnostics": {
            "missing_choices": sum(not c["pivot"] for row in public[0].values() for c in row.values()),
            "strict_matches": sum(matches(pair) for row in public[1].values() for pair in row.values()),
            "tied_votes": sum(r["votes"] == 0 for r in outcomes.values()),
            "time_gap_median_s": median(abs(r["earlier"]) for r in outcomes.values()),
        },
        "digests": {"packets": digest(study.manifest), "sample": digest(panel),
                    "predictions": digest(predictions), "targets": digest(outcomes)},
    }
    frozen(study.root / "results.json", result, create=True)
    print(json.dumps(result, indent=2))
