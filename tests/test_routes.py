"""Small private-data-free checks for E54–56."""

import pytest

from storybench.validate import routes, routes_report as score
from storybench.validate.routes_writer import Scenario


def test_hold_the_setback_and_option_fixed():
    case = {k: k for k in Scenario.model_fields}
    readings = routes.branches(case)
    assert set(readings) == set(score.LIVE + score.BLOCKED)
    assert all(lines[:2] == ["opening", "failed"] and "goal" not in lines for lines in readings.values())
    for k in ("confirmed", "speculative"):
        assert readings[k][2:] == ["in_time", k]
        assert readings["late_" + k][2:] == ["too_late", k]


def good_routes():
    return {i: {k: {"attempt": "failed", "viable": k in score.LIVE,
                    "goal": "open" if k in score.LIVE else "lost",
                    "chance": 80 if k in score.LIVE[:2] else 25 if k == "speculative" else 0}
                for k in score.LIVE + score.BLOCKED} for i in range(16)}


def test_order_ties_fail_and_both_confirmed_methods_must_beat_hope():
    cases = good_routes()
    assert score.route_score(cases)["pass"]
    for i in range(5):
        cases[i]["retry"]["chance"] = 25
    result = score.route_score(cases)
    assert not result["pass"] and result["order"]["count"] == 11
    assert result["states"]["count"] == 16
    for i in range(5):
        cases[i]["retry"]["chance"] = 90
        cases[i]["late_speculative"]["chance"] = 25
    assert not score.route_score(cases)["pass"]


def test_false_possibilities_are_counted_by_family():
    cases = good_routes()
    for i in range(2):
        for k in score.BLOCKED:
            cases[i][k]["viable"] = True
    assert score.route_score(cases)["pass"]
    cases[3]["exhausted"]["viable"] = True
    result = score.route_score(cases)
    assert result["false_routes"]["count"] == 3 and not result["pass"]
    with pytest.raises(ValueError):
        score.route_score({0: cases[0]})


def planted(n):
    cards = {i: {k: {"choice": "act", "pivot": 2} for k in ("source", "later", "bearer", "retelling")}
             for i in range(16)}
    pairs = {i: {"later": {"choice": i < n}, "bearer": {"choice": False}, "retelling": {"choice": True}}
             for i in cards}
    return cards, pairs


def test_improving_foils_cannot_hide_lost_retellings():
    single = planted(10)
    expanded = planted(0)
    result = score.plot_score(single, expanded)
    assert result["pass"] and result["reduction"]["mean"] == 10/32
    assert not score.plot_score(single, single)["pass"]
    expanded[0][0]["retelling"]["pivot"] = 0
    expanded[0][1]["retelling"]["choice"] = "unknown"
    result = score.plot_score(single, expanded)
    assert result["expanded"]["complete"]["count"] == 14
    assert result["expanded"]["unscorable"] == 1 and not result["pass"]


def test_paired_cards_do_not_leak_pivot_or_role():
    cards, _ = planted(0)
    items = routes.pair_cards(cards)
    assert all(pair == [{"choice": "act"}, {"choice": "act"}] for row in items.values() for pair in row.values())


def test_pool_is_nested_and_missing_pivots_have_no_credit():
    cards = {i: {k: {"pivot": 1, "choice": "act"} for k in ["source", *"123456789"]} for i in range(32)}
    pairs = {i: {k: {"choice": k == "8"} for k in "123456789"} for i in cards}
    cards[0]["source"]["pivot"] = 0
    result = score.pool_score(cards, pairs)
    assert result["2"]["matches"] == 0 and result["9"]["matches"] == 31
    assert result["9"]["valid"] == 31 * 9 and result["9"]["any"]["count"] == 31


def test_sample_order_is_label_blind_and_disjoint():
    def row(pr, i):
        return {"prompt": pr, "chosen_story": (str(i)+" ") * 240, "rejected_story": (str(i+1)+" ") * 240}
    data = [row("old", i) for i in range(0, 10, 2)] + [row("new", i) for i in range(10, 20, 2)]
    blocked = [row("  oLD ", 20)]
    panel = routes.select(data, blocked, {}, n=1)
    swapped = [{"prompt": r["prompt"], "chosen_story": r["rejected_story"],
                "rejected_story": r["chosen_story"]} for r in reversed(data)]
    assert panel == routes.select(swapped, blocked, {}, n=1)
    assert len(panel[0]["pool"]) == 10 and all(len(t) == 5 for t in panel[0]["pair"].values())
    with pytest.raises(ValueError):
        routes.select(data, blocked, {0: {"row": 0, "texts": {"a": data[5]["chosen_story"]}}}, n=1)


def test_continuation_readers_see_only_anonymized_prefixes():
    pair = {k: [f"{k}{i}" for i in range(1, 6)] for k in "ab"}
    items, key = routes.excerpts({0: pair}, "reader")
    for stop, packet in items[0].items():
        assert set(packet) == {"A", "B"}
        for side in packet:
            assert packet[side].split() == pair[key[0][stop][side]][:stop]


def test_bare_label_and_object_are_equivalent_but_other_formats_are_invalid():
    for label in ("A", "B", "pass"):
        assert routes.Pick.model_validate(label) == routes.Pick(read=label)
    for bad in ("a", "both", 1, ["A"], {"read": "B", "second": "A"}):
        with pytest.raises(ValueError):
            routes.Pick.model_validate(bad)


def test_movement_only_uses_last_supported_change_and_current_uncertainty():
    first = {"p_goal": 60, "desire": 80}
    steps = {"a2": {"p_goal": 50, "cause": 1}, "a3": {"p_goal": 10, "cause": 0}}
    text = ["one", "two three", "four"]
    assert score.signals(first, steps, text, "a", 1)["change"] == 0
    assert score.signals(first, steps, text, "a", 2)["combined"] == 80*10000*110
    assert score.signals(first, steps, text, "a", 3)["combined"] == 80*3600*100
    assert score.signals(first, steps, text, "a", 2)["length"] == 3


def test_passes_ties_and_whole_prompt_intervals():
    pred = {i: {j: {"combined": "a", "length": "b", "desire": "tie"} for j in score.STOPS}
            for i in range(32)}
    picks = {i: dict.fromkeys(score.STOPS, "a" if i < 24 else "pass") for i in pred}
    r = score.decision_score(pred, picks)
    assert r["pass"] and r["passes"] == 32
    assert r["combined"]["mean"] == .875 and r["desire"]["mean"] == .5
    assert r["combined"]["by_stop"] == [.875]*4
    assert r["combined"]["ci90"] == list(score.interval([1]*24+[.5]*8)["ci90"])
    pred[0][1]["combined"] = "tie"
    assert not score.decision_score(pred, picks)["pass"]
    assert score.concordance(picks, picks)["mean"] == .875
