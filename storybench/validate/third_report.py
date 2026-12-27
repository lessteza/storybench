"""Score E56G without ever sending prior choices to Gemini."""

from statistics import fmean

from storybench.validate import routes
from storybench.validate.consult import HELIUM
from storybench.validate.routes_report import STOPS, concordance, decision_score, predict, require
from storybench.validate.trajectory_report import interval
from storybench.validate.turns import digest

ORIGINAL_PICKS = "df196dacc30dc2a5a9ff8fcd1d773ac157ae78741629b7c82e28a7eaac93297c"
ORIGINAL_PREDICTIONS = "1074ebd23dac716d279a47f6a6f352daacda7448864bfe74752162b1e9ad6131"


def agree(a, b):
    return .5 if "pass" in (a, b) else float(a == b)


def score(opus, codex, first, second, affected):
    refs = {"opus": opus, "codex": codex}
    if second is not None:
        refs["repeat"] = second
    for readings in (first, *refs.values()):
        if any(set(row) != set(STOPS) for row in require(readings, 32)):
            raise ValueError("Missing or extra stops")
    out = {}
    for k, reference in refs.items():
        out[k] = concordance(reference, first)
        out[k]["unchanged"] = interval(fmean(agree(reference[i][j], first[i][j]) for j in STOPS)
                                       for i in sorted(first) if i not in affected)
    categories = {"agree": [], "disagree": [], "pass": []}
    for i in sorted(first):
        for j in STOPS:
            a, b = opus[i][j], codex[i][j]
            k = "pass" if "pass" in (a, b) else "agree" if a == b else "disagree"
            categories[k].append((a, b, first[i][j]))
    out["subsets"] = {
        k: {"n": len(items),
            "with_opus": fmean(agree(a, g) for a, b, g in items),
            "with_codex": fmean(agree(b, g) for a, b, g in items),
            "declined": sum(g == "pass" for a, b, g in items),
            "same_as_both": sum(g == a == b and g != "pass" for a, b, g in items)}
        for k, items in categories.items() if items}
    out["declined"] = sum(p == "pass" for row in first.values() for p in row.values())
    out["affected_prompts"] = len(affected)
    out["primary_pass"] = (all(out[k]["mean"] >= .65 and out[k]["ci90"][0] > .5 for k in ("opus", "codex"))
                           and out["declined"] <= 32)
    out["pass"] = None
    if second is not None:
        out["reverse_declined"] = sum(p == "pass" for row in second.values() for p in row.values())
        out["pass"] = out["primary_pass"] and out["repeat"]["mean"] >= .75
    return out


async def replication(study, sample, first, second, affected):
    predictions = predict(sample, *await routes.estimates(study, sample))
    opus = await routes.decisions(study, sample, routes.WRITER)
    codex = await routes.decisions(study, sample, routes.READER)
    if digest([opus, codex]) != ORIGINAL_PICKS or digest(predictions) != ORIGINAL_PREDICTIONS:
        raise ValueError("E56 choices or predictions changed")
    result = score(opus, codex, first, second, affected)
    result["prediction"] = decision_score(predictions, first)
    _, sides = routes.excerpts(sample, HELIUM)
    result["position"] = {side: sum(first[i][j] == row[j][side] for i, row in sides.items()
                                     for j in STOPS) for side in "AB"}
    return result
