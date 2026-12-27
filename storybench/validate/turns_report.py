"""Family-level reports for E47–50, given scored rows in any order."""

from collections import Counter
from statistics import fmean

from storybench.metrics.stats import mean_ci

HARD = ("hard_plain", "hard_literary")
REVERSE = ("reverse_plain", "reverse_literary")
PLOT = HARD + REVERSE + ("near", "far")
RESOLVED = ("original", "flip", "irrelevant", "shuffle")
CONTROLS = ("unresolved", "removed")
PAYOFF = RESOLVED + CONTROLS


def _families(rows: list[dict], arms: tuple[str, ...]) -> dict:
    grouped = {}
    for row in rows:
        family, arm = row["family"], row["arm"]
        versions = grouped.setdefault(family, {})
        if arm in versions:
            raise ValueError(f"Duplicate {arm} for {family}")
        versions[arm] = row
    if Counter(key[:1] for key in grouped) != {"a": 12, "b": 12}:
        raise ValueError("Expected twelve families in each of a and b")
    for key, versions in grouped.items():
        if versions.keys() != set(arms):
            raise ValueError(f"Expected all six arms for {key}")
    # Keep seeded resampling independent of the order in which readings arrived.
    return dict(sorted(grouped.items()))


def _measure(values: dict[str, float], *, interval=True, binary=False) -> dict:
    groups = {"all": list(values.values())}
    for prefix in ("a", "b"):
        groups[prefix] = [x for key, x in values.items() if key.startswith(prefix)]
    result = {"mean": fmean(groups["all"]), "a": fmean(groups["a"]), "b": fmean(groups["b"])}
    if binary:
        result["count"] = {key: int(sum(xs)) for key, xs in groups.items()}
    if binary or interval:
        _, lo, hi = mean_ci(groups["all"])
        if binary and result["mean"] in (0, 1):
            # Two-sided 90% Clopper-Pearson limits for zero or n successes.
            bound = .05 ** (1 / len(values))
            lo, hi = (bound, 1.) if result["mean"] else (0., 1 - bound)
            result["ci_method"] = "exact binomial"
        result["ci90"] = [lo, hi]
    return result


def _means(families: dict, arms: tuple[str, ...], field: str) -> dict[str, float]:
    return {key: fmean(f[arm][field] for arm in arms) for key, f in families.items()}


def _summary(families: dict, arms: tuple[str, ...], fields: tuple[str, ...], *, intervals=(), binary=()) -> dict:
    result = {}
    for name in fields:
        values = _means(families, arms, name)
        result[name] = _measure(values, interval=name in intervals, binary=name in binary)
    return result


def _all_right(families: dict, arms: tuple[str, ...], field: str) -> dict:
    return _measure({key: all(f[arm][field] == 1 for arm in arms) for key, f in families.items()},
                    binary=True)


def _difference(left: dict[str, float], right: dict[str, float]) -> dict:
    return _measure({key: x - right[key] for key, x in left.items()})


def _positive(difference: dict) -> bool:
    return difference["mean"] > 0 and difference["ci90"][0] > 0


def plot(rows: list[dict]) -> dict:
    """E47. Equal weight per voice within a pair and per family across pairs."""
    families = _families(rows, PLOT)
    accuracy = ("judge", "words", "cosine", "length")
    fields = accuracy + ("literary",)
    mixed = fields + ("near_overlap",)
    arms = {arm: _summary(families, (arm,), mixed) for arm in HARD + REVERSE}
    for arm in ("near", "far"):
        arms[arm] = _summary(families, (arm,), fields, binary=("judge",))
    overall = _summary(families, PLOT, fields, intervals=fields)
    overall["near_overlap"] = _measure(_means(families, HARD + REVERSE, "near_overlap"))
    hard = _summary(families, HARD, mixed, intervals=accuracy)
    reverse = _summary(families, REVERSE, mixed, intervals=("judge",))
    judge = _means(families, HARD, "judge")
    differences = {f"hard_minus_{field}": _difference(judge, _means(families, HARD, field))
                   for field in ("words", "cosine", "length")}
    both = _all_right(families, HARD, "judge")
    counts = both["count"]
    checks = {
        "both_hard_at_least_18": counts["all"] >= 18,
        "both_hard_at_least_8_each": min(counts["a"], counts["b"]) >= 8,
        "above_words": _positive(differences["hard_minus_words"]),
        "above_cosine": _positive(differences["hard_minus_cosine"]),
        "reverse_at_least_80pct": reverse["judge"]["mean"] >= .8,
        "near_at_least_80pct": arms["near"]["judge"]["mean"] >= .8,
        "far_at_least_80pct": arms["far"]["judge"]["mean"] >= .8,
    }
    return {"arms": arms, "overall": overall, "hard": hard, "reverse": reverse,
            "both_hard": both, "all_six": _all_right(families, PLOT, "judge"),
            "differences": differences, "checks": checks, "pass": all(checks.values())}


def payoff(rows: list[dict]) -> dict:
    """E48. Alignment is already included in answer and exact, and never filters controls."""
    families = _families(rows, PAYOFF)
    if any(len({row["aligned"] for row in f.values()}) != 1 for f in families.values()):
        raise ValueError("Question alignment must be constant within a family")
    fields = ("answer", "exact")
    resolved = fields + ("clue", "overlap")
    arms = {arm: _summary(families, (arm,), resolved) for arm in RESOLVED}
    for arm in CONTROLS:
        arms[arm] = _summary(families, (arm,), fields + ("definite",), binary=("definite",))
    differences = {
        "clue_minus_overlap": _difference(_means(families, RESOLVED, "clue"),
                                          _means(families, RESOLVED, "overlap")),
        "definite_removed_minus_unresolved": _difference(_means(families, ("removed",), "definite"),
                                                         _means(families, ("unresolved",), "definite")),
    }
    complete = _all_right(families, PAYOFF, "exact")
    counts = complete["count"]
    checks = {
        "all_six_at_least_18": counts["all"] >= 18,
        "all_six_at_least_8_each": min(counts["a"], counts["b"]) >= 8,
        "unresolved_at_most_2": arms["unresolved"]["definite"]["count"]["all"] <= 2,
        "removed_at_most_2": arms["removed"]["definite"]["count"]["all"] <= 2,
    }
    return {"arms": arms, "overall": _summary(families, PAYOFF, fields, intervals=fields),
            "resolved": _summary(families, RESOLVED, resolved, intervals=resolved),
            "aligned": _all_right(families, PAYOFF, "aligned"),
            "all_four": _all_right(families, RESOLVED, "exact"), "all_six": complete,
            "differences": differences, "checks": checks, "pass": all(checks.values())}


def question_difference(given: list[dict], reader: list[dict]) -> dict:
    """E50. Pair the same families with and without help identifying the intended question."""
    def complete(rows):
        return {key: int(all(row["exact"] for row in versions.values()))
                for key, versions in _families(rows, PAYOFF).items()}

    help_on, help_off = complete(given), complete(reader)
    if help_on.keys() != help_off.keys():
        raise ValueError("Mismatched families in the two readings")
    return _difference(help_on, help_off)


SINGLE = ("near_same", "far_same", "near_motive", "far_motive", "near_result", "far_result")


def _single_rank(family: dict, field: str) -> float:
    """Compare only within a setting, with half credit for tied similarity."""
    scores = []
    for setting in ("near", "far"):
        match = family[f"{setting}_same"][field]
        for change in ("motive", "result"):
            decoy = family[f"{setting}_{change}"][field]
            if field == "judge":
                # Correctness is acceptance on matches and rejection on decoys.
                decoy = not decoy
            scores.append(.5 if match == decoy else float(match > decoy))
    return fmean(scores)


def single(rows: list[dict]) -> dict:
    """E49. Give matches and decoys equal total weight within each setting."""
    families = _families(rows, SINGLE)
    arms = {arm: _summary(families, (arm,), ("judge",), binary=("judge",)) for arm in SINGLE}
    balanced = {}
    for setting in ("near", "far"):
        balanced[setting] = {
            key: (.5 * f[f"{setting}_same"]["judge"] + .25 * f[f"{setting}_motive"]["judge"]
                  + .25 * f[f"{setting}_result"]["judge"])
            for key, f in families.items()
        }
    balanced["overall"] = {key: (balanced["near"][key] + balanced["far"][key]) / 2
                           for key in families}
    ranking = {field: _measure({key: _single_rank(f, field) for key, f in families.items()})
               for field in ("judge", "words", "cosine")}
    complete = _all_right(families, SINGLE, "judge")
    counts = complete["count"]
    checks = {
        "all_six_at_least_18": counts["all"] >= 18,
        "all_six_at_least_8_each": min(counts["a"], counts["b"]) >= 8,
        **{f"{arm}_at_least_80pct": arms[arm]["judge"]["mean"] >= .8 for arm in SINGLE},
    }
    return {
        "arms": arms,
        "both_matches": _all_right(families, ("near_same", "far_same"), "judge"),
        "motive_rejected": _measure(_means(families, ("near_motive", "far_motive"), "judge")),
        "result_rejected": _measure(_means(families, ("near_result", "far_result"), "judge")),
        "balanced": {name: _measure(values) for name, values in balanced.items()},
        "ranking": ranking,
        "all_six": complete, "checks": checks, "pass": all(checks.values()),
    }
