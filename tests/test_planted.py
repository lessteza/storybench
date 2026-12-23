from collections import Counter

from storybench.validate import planted as p


def test_versions_differ_only_in_what_is_planted():
    s = [f"S{i}." for i in range(1, 13)]
    for exp, versions in p.VERSIONS.items():
        parts = {k: f"<{k}>" for k in p.KEYS[exp]}
        texts = {v: p.assemble(exp, 1, s, parts, v) for v in versions}
        assert len(set(texts.values())) == len(versions)
        assert len({len(t.split()) for t in texts.values()}) == 1
    assert p.assemble("uncertainty", 0, s, {"vague": "V"}, "vague").endswith("S9.")
    even, odd = (p.assemble("threat", k, s, {x: x for x in p.KEYS["threat"]}, "both") for k in (0, 1))
    assert even.index("threat") < even.index("odd") and odd.index("odd") < odd.index("threat")


def test_plan_balances_sides_and_stories():
    for exp in p.PLAN:
        jobs = p.plan(exp, list(range(16)))
        for q, mode, pairs in p.PLAN[exp]:
            for low, high in pairs:
                js = [j for j in jobs if (j["q"], j["mode"], j["low"], j["high"]) == (q, mode, low, high)]
                assert len(js) == 32 and sum(j["high_first"] for j in js) == 16
                assert Counter(j["low_id"] for j in js) == Counter(j["high_id"] for j in js)
                assert all((j["low_id"] == j["high_id"]) == (mode == "same") for j in js)


def test_synergy_is_zero_when_parts_only_add_up():
    flat = {k: 0.7 for k in range(5)}
    cell = {("plain", "threat"): flat, ("plain", "odd"): flat, ("threat", "both"): flat, ("odd", "both"): flat}
    assert abs(p.synergy(cell)[0]) < 1e-9
    cell[("odd", "both")] = {k: 0.9 for k in range(5)}
    assert abs(p.synergy(cell)[0] - 0.1) < 1e-9


def test_length_check():
    good = {k: "w " * 30 for k in p.KEYS["hint"]}
    assert not p.problems("hint", good)
    assert p.problems("hint", {**good, "twist": "too short"})


def test_payoff_answers():
    assert p.payoff_right("... WINNER: A", True) == 1 and p.payoff_right("**WINNER: B**", True) == 0
    assert p.payoff_right("WINNER: NEITHER", False) == 0.5
    assert p.payoff_right("ERROR x WINNER: A", True) is None and p.payoff_right("no idea", True) is None
    assert len(p.NEW_SETTINGS) == 16 and not set(p.NEW_SETTINGS) & set(p.SETTINGS)
