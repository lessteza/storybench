"""E54–56. No post-hoc exclusions. Resample families or prompts, never stops or pairs."""

from __future__ import annotations

import json
from collections import Counter
from statistics import fmean

from storybench.validate.trajectory_report import interval, rate
from storybench.validate.turns import digest, frozen

LIVE = ("retry", "confirmed", "speculative")
BLOCKED = ("exhausted", "late_confirmed", "late_speculative")
STOPS = (1, 2, 3, 4)
FOILS = ("later", "bearer")


def require(group, count):
    if sorted(group) != list(range(count)):
        raise ValueError(f"Expected exactly {count} units")
    return [group[i] for i in range(count)]


def route_score(data):
    rows = require(data, 16)
    states, order, false_routes = [], [], []
    for row in rows:
        states.append(all(row[k]["attempt"] == "failed" and row[k]["viable"] == (k in LIVE)
                          and row[k]["goal"] == ("open" if k in LIVE else "lost")
                          for k in LIVE + BLOCKED))
        order.append(min(row[k]["chance"] for k in LIVE[:2]) > row["speculative"]["chance"]
                     > max(row[k]["chance"] for k in BLOCKED))
        false_routes.append(any(row[k]["viable"] for k in BLOCKED))
    arms = {}
    for k in LIVE + BLOCKED:
        arms[k] = {"failed": sum(r[k]["attempt"] == "failed" for r in rows),
                   "viable": sum(r[k]["viable"] for r in rows),
                   "goal": dict(Counter(r[k]["goal"] for r in rows)),
                   "chance": fmean(r[k]["chance"] for r in rows)}
    return {"pass": sum(states) >= 12 and sum(order) >= 12 and sum(false_routes) <= 2,
            "states": rate(states), "order": rate(order), "false_routes": rate(false_routes),
            "joint": rate(a and b for a, b in zip(states, order, strict=True)), "arms": arms}


def judged(cards, answers, *, n):
    """Missing decisions are unscorable. Missing effects cannot support a match."""
    result = []
    for family, pairs in zip(require(cards, n), require(answers, n), strict=True):
        row = {}
        for k, codes in pairs.items():
            parts = (family["source"], family[k])
            if not all(card["pivot"] for card in parts):
                row[k] = None
            else:
                row[k] = all(code and all(card[field].casefold() != "unknown" for card in parts)
                             for field, code in codes.items())
        result.append(row)
    return result


def plot_score(single, expanded):
    summary = {}
    errors = {}
    for name, data in (("single", single), ("expanded", expanded)):
        rows = judged(*data, n=16)
        errors[name] = [sum(row[k] is True for k in FOILS) / 2 for row in rows]
        summary[name] = {
            "accepted": {k: rate(row[k] is True for row in rows) for k in (*FOILS, "retelling")},
            "complete": rate(row["retelling"] is True and all(row[k] is False for k in FOILS) for row in rows),
            "unscorable": sum(v is None for r in rows for v in r.values()),
            "false_rate": interval(errors[name]),
        }
    paired = interval(a-b for a, b in zip(errors["single"], errors["expanded"], strict=True))
    summary["reduction"] = paired
    new = summary["expanded"]
    retained = new["accepted"]["retelling"]["count"]
    summary["pass"] = (new["complete"]["count"] >= 12 and retained >= 13 and
                       retained >= summary["single"]["accepted"]["retelling"]["count"] - 1 and
                       paired["ci90"][0] > 0)
    return summary


def pool_score(cards, pairs):
    rows = judged(cards, pairs, n=32)
    out = {}
    for count in (2, 9):
        subset = [[r[str(n)] for n in range(1, count+1)] for r in rows]
        out[str(count)] = {
            "any": rate(any(v is True for v in vs) for vs in subset),
            "complete_coverage": sum(None not in vs for vs in subset),
            "valid": sum(v is not None for vs in subset for v in vs),
            "matches": sum(v is True for vs in subset for v in vs),
        }
    out["elements"] = dict(Counter(k for i, r in enumerate(rows) for j, v in r.items() if v is not None
                                   for k, hit in pairs[i][j].items() if hit))
    out["absent"] = dict(Counter(k for row in cards.values() for card in row.values()
                                 for k, text in card.items() if k != "pivot" and text.casefold() == "unknown"))
    return out


def signals(opening, steps, text, side, stop):
    """Scale by fixed integer factors to compare without rounding or breaking ties."""
    def beat(j):
        return opening if j == 1 else steps[side + str(j)]
    current = beat(stop)
    p, d = current["p_goal"], opening["desire"]
    u = 4*p*(100-p)
    m = abs(p-beat(stop-1)["p_goal"]) if stop > 1 and current["cause"] else 0
    return {"combined": d*u*(100+m), "desire": d, "uncertainty": u, "change": m,
            "length": sum(len(s.split()) for s in text[:stop])}


def predict(pairs, first, steps):
    predictions = {}
    for i, pair in pairs.items():
        predictions[i] = {}
        for j in STOPS:
            a, b = (signals(first[i][k], steps[i], pair[k], k, j) for k in "ab")
            predictions[i][j] = {key: "a" if a[key] > b[key] else "b" if a[key] < b[key] else "tie"
                                 for key in a}
    return predictions


def points(choice, prediction):
    if choice == "pass" or prediction == "tie":
        return .5
    return float(choice == prediction)


def decision_score(predictions, picks):
    rows = require(predictions, 32)
    decisions = require(picks, 32)
    out = {"passes": sum(v == "pass" for r in decisions for v in r.values())}
    per_prompt = {}
    for k in rows[0][1]:
        cells = [[points(d[j], r[j][k]) for j in STOPS] for r, d in zip(rows, decisions, strict=True)]
        flat = [v for row in cells for v in row]
        per_prompt[k] = [fmean(v) for v in cells]
        out[k] = {**interval(per_prompt[k]), "by_stop": [fmean(col) for col in zip(*cells)],
                  "wins": flat.count(1), "ties": flat.count(.5), "losses": flat.count(0)}
    main = out["combined"]
    for k in ("length", "desire"):
        out["vs_" + k] = interval(x-y for x, y in zip(per_prompt["combined"], per_prompt[k], strict=True))
    out["pass"] = (main["ties"] <= 32 and main["mean"] >= .60 and main["ci90"][0] > .50 and
                   out["vs_length"]["mean"] > 0 and out["vs_desire"]["mean"] > 0)
    return out


def concordance(opus, codex):
    # A pass by either reader gives half credit, as in the prediction check.
    rows = [[.5 if "pass" in (o[j], c[j]) else float(o[j] == c[j]) for j in STOPS]
            for o, c in zip(require(opus, 32), require(codex, 32), strict=True)]
    return {**interval(fmean(r) for r in rows), "by_stop": [fmean(col) for col in zip(*rows)]}


def report(study, route_data, planted, natural, pairs, prediction, opus, codex):
    predicted = predict(pairs, *prediction)
    results = {"e55": {k: route_score(v) for k, v in route_data.items()},
               "e54": plot_score(*planted), "pool": pool_score(*natural),
               "e56": {"opus": decision_score(predicted, opus), "codex": decision_score(predicted, codex),
                       "agreement": concordance(opus, codex)},
               "digests": {"packets": digest(study.manifest), "predictions": digest(predicted),
                           "choices": digest([opus, codex])}}
    frozen(study.root / "results.json", results, create=True)
    print(json.dumps(results, indent=2))
