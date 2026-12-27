"""Synthetic scores for the E47/E48 reports. No stories or model calls."""

import json

import pytest

from storybench.metrics.stats import mean_ci
from storybench.validate import turns_report as report

FAMILIES = [f"{prefix}{i:02}" for prefix in "ab" for i in range(1, 13)]


def plot_rows():
    return [dict(family=key, arm=arm, judge=1, words=.5, cosine=0, length=1,
                 literary=arm.endswith("literary") or arm == "near",
                 near_overlap=.5 if arm in report.HARD + report.REVERSE else None)
            for key in FAMILIES for arm in report.PLOT]


def payoff_rows():
    return [dict(family=key, arm=arm, aligned=True, answer=True, exact=True,
                 definite=arm in report.RESOLVED,
                 clue=True if arm in report.RESOLVED else None,
                 overlap=1/3 if arm in report.RESOLVED else None)
            for key in FAMILIES for arm in report.PAYOFF]


def test_plot_pairs_voices_before_bootstrapping_and_keeps_ties():
    rows = plot_rows()
    misses = {"a01", "a02", "a03", "a04", "b01", "b02"}
    for row in rows:
        if row["arm"] == "hard_plain" and row["family"] in misses:
            row.update(judge=0, literary=True)
        if row["arm"] == "far" and row["family"] == "b12":
            row.update(judge=0, literary=True)
    result = report.plot(rows[::-1])
    assert result["pass"]  # No requirement to beat the length baseline.
    assert result["both_hard"]["count"] == {"all": 18, "a": 8, "b": 10}
    assert result["all_six"]["count"]["all"] == 17
    assert result["arms"]["hard_plain"]["judge"]["mean"] == 18 / 24
    assert result["arms"]["near"]["judge"]["ci90"] == pytest.approx([.05 ** (1 / 24), 1])
    assert result["hard"]["judge"]["mean"] == 42 / 48
    assert result["overall"]["literary"]["mean"] == pytest.approx(79 / 144)
    assert result["overall"]["near_overlap"]["mean"] == .5
    assert "near_overlap" not in result["arms"]["far"]
    diff = result["differences"]["hard_minus_words"]
    expected = mean_ci([0. if key in misses else .5 for key in FAMILIES])
    assert [diff["mean"], *diff["ci90"]] == list(expected)
    json.dumps(result, allow_nan=False)


def test_plot_checks_each_set_each_control_and_strict_interval_limits():
    rows = plot_rows()
    for row in rows:
        if row["family"] in FAMILIES[:5] and row["arm"] != "hard_literary":
            row.update(judge=0)
        row["cosine"] = 0 if row["family"] == "b12" else row["judge"]
    result = report.plot(rows)
    diff = result["differences"]["hard_minus_cosine"]
    assert diff["mean"] > 0 and diff["ci90"][0] == 0
    assert not result["pass"]
    assert {k for k, v in result["checks"].items() if v} == {"both_hard_at_least_18", "above_words"}


def test_payoff_separates_evidence_from_answers_and_counts_both_controls():
    rows = payoff_rows()
    for row in rows:
        key, arm = row["family"], row["arm"]
        if key == "a01":
            row.update(aligned=False, answer=False, exact=False)
        if key == "a02" and arm == "shuffle":
            row.update(clue=False, exact=False)
        if (arm == "removed" and key in ("a03", "b01")) or (arm == "unresolved" and key in ("a04", "b02")):
            row.update(definite=True, answer=False, exact=False)
    result = report.payoff(rows)
    assert result["pass"]
    assert result["aligned"]["count"]["all"] == 23
    assert result["all_four"]["count"] == {"all": 22, "a": 10, "b": 12}
    assert result["all_six"]["count"] == {"all": 18, "a": 8, "b": 10}
    assert result["resolved"]["answer"]["mean"] == 92 / 96
    assert result["resolved"]["exact"]["mean"] == 91 / 96
    assert result["resolved"]["clue"]["mean"] == 95 / 96
    assert result["differences"]["clue_minus_overlap"]["mean"] == pytest.approx(95 / 96 - 1 / 3)
    for arm in report.CONTROLS:
        assert result["arms"][arm]["definite"]["count"]["all"] == 2
        assert "overlap" not in result["arms"][arm]
    json.dumps(result, allow_nan=False)


def test_misalignment_does_not_excuse_false_resolutions():
    rows = payoff_rows()
    for row in rows:
        if row["family"] in FAMILIES[:5]:
            row.update(aligned=False, answer=False, exact=False)
            if row["arm"] == "removed" and row["family"] in FAMILIES[:3]:
                row["definite"] = True
    result = report.payoff(rows)
    assert not result["pass"]
    assert result["all_six"]["count"]["all"] == 19
    assert {k for k, v in result["checks"].items() if not v} == {"all_six_at_least_8_each", "removed_at_most_2"}
    assert result["differences"]["definite_removed_minus_unresolved"]["mean"] == 3 / 24


def test_exact_binomial_bounds_at_both_extremes():
    result = report.payoff(payoff_rows())
    bound = .05 ** (1 / 24)
    assert result["all_six"]["ci90"] == pytest.approx([bound, 1])
    assert result["arms"]["removed"]["definite"]["ci90"] == pytest.approx([0, 1 - bound])


def test_each_set_can_reach_eight_without_reaching_eighteen_total():
    misses = {"a01", "a02", "a03", "a04", "b01", "b02", "b03"}
    plot, payoff = plot_rows(), payoff_rows()
    for row in plot:
        if row["family"] in misses and row["arm"] == "hard_literary":
            row.update(judge=0, literary=False)
    for row in payoff:
        if row["family"] in misses and row["arm"] == "flip":
            row.update(answer=False, exact=False)
    for result, key in [(report.plot(plot), "both_hard"), (report.payoff(payoff), "all_six")]:
        assert not result["pass"]
        assert {k for k, v in result["checks"].items() if not v} == {f"{key}_at_least_18"}


def test_rejects_invalid_family_structure():
    rows = payoff_rows()
    with pytest.raises(ValueError, match="twelve"):
        report.payoff(rows[6:])
    with pytest.raises(ValueError, match="six arms"):
        report.payoff(rows[1:])
    with pytest.raises(ValueError, match="Duplicate"):
        report.payoff(rows + rows[:1])
    rows[0]["aligned"] = False
    with pytest.raises(ValueError, match="alignment"):
        report.payoff(rows)


def single_rows():
    words = dict(near_same=.7, near_motive=.5, near_result=.7,
                 far_same=.2, far_motive=.4, far_result=.6)
    return [dict(family=key, arm=arm, judge=True, words=words[arm],
                 cosine=.9 if arm.endswith("_same") else -.3)
            for key in FAMILIES for arm in report.SINGLE]


def test_single_balances_each_setting_and_ranks_within_families():
    rows = single_rows()
    for row in rows:
        if row["family"] in FAMILIES[:4] and row["arm"] in ("near_same", "near_motive"):
            row["judge"] = False
        if row["family"] in ("b01", "b02") and row["arm"] == "far_result":
            row["judge"] = False
    result = report.single(rows[::-1])
    assert result["pass"]  # A better cosine ranking does not veto a pass.
    assert result["all_six"]["count"] == {"all": 18, "a": 8, "b": 10}
    assert result["arms"]["near_same"]["judge"]["mean"] == 20 / 24
    assert result["both_matches"]["mean"] == 20 / 24
    assert result["motive_rejected"]["mean"] == 44 / 48
    assert result["result_rejected"]["mean"] == 46 / 48
    assert result["balanced"]["near"]["a"] == .75
    assert result["balanced"]["far"]["b"] == 11.5 / 12
    overall = result["balanced"]["overall"]
    expected = mean_ci([.625] * 4 + [1.] * 8 + [.875] * 2 + [1.] * 10)
    assert [overall["mean"], *overall["ci90"]] == list(expected)
    assert result["ranking"]["judge"] == overall
    assert result["ranking"]["words"]["mean"] == .375
    assert result["ranking"]["cosine"]["mean"] == 1
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize("a, b, split, failed", [
    (4, 3, True, "all_six_at_least_18"),
    (5, 0, True, "all_six_at_least_8_each"),
    (3, 2, False, "far_motive_at_least_80pct"),
])
def test_single_checks_total_each_set_and_each_arm(a, b, split, failed):
    rows = single_rows()
    misses = FAMILIES[:a] + FAMILIES[12:12 + b]
    for row in rows:
        arm = "near_result" if split and row["family"] in misses[:4] else "far_motive"
        if row["family"] in misses and row["arm"] == arm:
            row["judge"] = False
    result = report.single(rows)
    assert not result["pass"]
    assert {key for key, passed in result["checks"].items() if not passed} == {failed}
