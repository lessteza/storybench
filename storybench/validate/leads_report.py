"""E63–64. Each family contributes once. Report intended and independently verified subsets."""

from collections import Counter
from statistics import fmean

from storybench.validate.forks_report import checked, comparison, preference_gate
from storybench.validate.leads import OUTCOMES, PAIRS, PATHS, ROLES
from storybench.validate.leads_writer import MODELS, opening_writers, source_writers
from storybench.validate.trajectory_report import rate

EFFECTS = dict(zip(PATHS, "SRIN", strict=True))
WHO = dict(zip(OUTCOMES, "MPU", strict=True))


def length_ok(row, fields):
    sizes = [len(row[k].split()) for k in fields]
    return 4*max(sizes) <= 5*min(sizes)


def score63(rows, checks, preferences):
    if preferences.keys() != MODELS.keys():
        raise ValueError("Expected both E63 readers")
    return score_mysteries(rows, checks, preferences)


def score_mysteries(rows, checks, preferences):
    checked(checks, {"lean", "unknown", *PATHS}, 32)
    checked(rows, {"opening", "favored", "rival", "clue", "action", *PATHS}, 32)
    for choices in preferences.values():
        checked(choices, {(a, b, j) for a, b in PAIRS for j in (0, 1)}, 32)
    lengths = [length_ok(row, PAIRS[0]) and length_ok(row, PATHS) for row in rows.values()]
    quality = {
        "lean": rate(c["lean"] for c in checks.values()),
        "effects": rate(all(c[k] == v for k, v in EFFECTS.items()) for c in checks.values()),
        "length": rate(lengths),
    }
    constructed = all(v["count"] >= 24 for v in quality.values())
    scores = {}
    for a, b in PAIRS:
        r = comparison(rows, preferences, a, b, PAIRS, "e63", writers=opening_writers())
        r["cleared"] = preference_gate(r)
        scores[a+"_"+b] = r
    def wins(b):
        return constructed and all(scores[k+"_"+b]["cleared"] for k in ("follow", "correct"))
    return {"checks": quality, "passed_checks": constructed, "pass": wins("dismiss"),
            "distraction": wins("divert"), "scores": scores,
            "unknown": sum(c["unknown"] for c in checks.values()),
            "effects": {k: dict(Counter(c[k] for c in checks.values())) for k in PATHS},
            "mean_words": {k: fmean(len(r[k].split()) for r in rows.values()) for k in (*PAIRS[0], *PATHS)}}


def target(explicit, implied):
    return "U" if implied == "open" else "M" if explicit == implied else "D"


def tabulate(rows, ids):
    if not ids:
        return None
    table = {s: Counter() for s in "MDU"}
    exact = []
    for i in ids:
        for (a, b), call in rows[i].items():
            if call not in table:
                raise ValueError("Unrecognized verdict")
            table[target(a, b)][call] += 1
        exact.append(all(call == target(a, b) for (a, b), call in rows[i].items()))
    return {"families": rate(exact), "counts": {k: dict(c) for k, c in table.items()}}


def score64(recipients, calls):
    if recipients.keys() != MODELS.keys() or calls.keys() != MODELS.keys():
        raise ValueError("Expected both E64 readers")
    return score_roles(recipients, calls)


def score_roles(recipients, calls):
    if not recipients or recipients.keys() != calls.keys():
        raise ValueError("Comparison and interpretation readers must agree")
    for name in recipients:
        checked(recipients[name], set(OUTCOMES), 24)
        checked(calls[name], {(a, b) for a in ROLES for b in OUTCOMES}, 24)
    writers = source_writers()
    ids = list(range(24))
    verified = [i for i in ids if all(r[i] == WHO for r in recipients.values())]
    groups = {w+"_source": [i for i in ids if writers[i] == w] for w in MODELS}
    groups.update(gain=ids[::2], cost=ids[1::2], verified=verified)
    results = {}
    for name, answers in calls.items():
        inspection = recipients[name]
        checks = rate(inspection[i] == WHO for i in ids)
        full = tabulate(answers, ids)
        matrix = full["counts"]
        passed = (checks["count"] >= 18 and full["families"]["count"] >= 18
                  and all(matrix[k].get(k, 0) >= 40 for k in ("M", "D"))
                  and all(matrix["U"].get(k, 0) <= 4 for k in ("M", "D")))
        results[name] = {
            "pass": passed, "checks": checks, **full,
            "recipient_counts": {k: dict(Counter(row[k] for row in inspection.values())) for k in OUTCOMES},
            "groups": {g: tabulate(answers, subset) for g, subset in groups.items()},
            "flip": rate(all(answers[i]["maker", t] != answers[i]["peer", t] and
                             "U" not in (answers[i]["maker", t], answers[i]["peer", t])
                             for t in ROLES) for i in ids),
        }
    return {"pass": all(r["pass"] for r in results.values()), "verified": len(verified), **results}
