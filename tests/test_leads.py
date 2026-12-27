"""No stories, data or clients required."""

import pytest

from storybench.validate import leads, leads_report as report, rewrites, reuse
from storybench.validate.leads_writer import MODELS, opening_writers, source_writers


def mysteries():
    fields = ("opening", "favored", "rival", "clue", "action", *leads.PATHS)
    rows = {i: {k: f"{k} {i}" for k in fields} for i in range(32)}
    checks = {i: {"lean": True, "unknown": False, **report.EFFECTS} for i in rows}
    picks = {m: {i: {(a, b, j): a for a, b in leads.PAIRS for j in range(2)} for i in rows}
             for m in MODELS}
    return rows, checks, picks


def test_opening_and_clue_are_identical_for_all_later_choices():
    rows, _, _ = mysteries()
    assert list(opening_writers().values()).count("opus") == 16
    assert list(source_writers().values()).count("opus") == 12
    tasks, key = leads.alternatives(rows, "new")
    for i, items in tasks.items():
        for a, b in leads.PAIRS:
            x, y = (items[a, b, j] for j in (0, 1))
            assert set(x) == {"opening", "A", "B"}
            assert x["A"] == y["B"] == rows[i][key[i][a, b, 0]["A"]]
            assert x["opening"] == y["opening"] == (rows[i]["opening"] if a == "clue" else
                                                      rows[i]["opening"]+"\n\n"+rows[i]["clue"])


def test_construction_cannot_be_rescued_by_unanimous_preferences():
    rows, checks, picks = mysteries()
    for i in range(8):
        checks[i]["correct"] = "I"
    assert report.score63(rows, checks, picks)["pass"]
    checks[8]["correct"] = "I"
    out = report.score63(rows, checks, picks)
    assert not out["pass"] and not out["distraction"]
    assert out["scores"]["correct_divert"]["mean"] == 1
    assert out["effects"]["correct"] == {"R": 23, "I": 9}
    del picks["codex"]
    with pytest.raises(ValueError):
        report.score63(rows, checks, picks)


def roles():
    checks = {name: {i: report.WHO.copy() for i in range(24)} for name in MODELS}
    comparisons = {name: {i: {(a, b): report.target(a, b) for a in leads.ROLES for b in leads.OUTCOMES}
                          for i in range(24)} for name in MODELS}
    return checks, comparisons


def test_changed_role_swaps_both_decisions_but_keeps_unknowns():
    checks, calls = roles()
    assert calls["opus"][0] == {("maker", "maker"): "M", ("maker", "peer"): "D",
                                ("peer", "maker"): "D", ("peer", "peer"): "M",
                                ("maker", "open"): "U", ("peer", "open"): "U"}
    assert report.score64(checks, calls)["pass"]
    for i in range(5):
        calls["opus"][i]["maker", "open"] = "D"
    result = report.score64(checks, calls)
    assert not result["pass"] and result["opus"]["families"]["count"] == 19
    assert result["opus"]["counts"]["U"] == {"U": 43, "D": 5}
    del calls["opus"][0]["peer", "maker"]
    with pytest.raises(ValueError):
        report.score64(checks, calls)


def test_verified_subset_does_not_replace_the_full_sample():
    checks, calls = roles()
    for i in range(7):
        checks["codex"][i]["open"] = "M"
    result = report.score64(checks, calls)
    assert result["verified"] == 17 and not result["pass"]
    assert result["codex"]["groups"]["verified"]["families"]["count"] == 17
    assert result["codex"]["families"]["count"] == 24


def test_disjoint_rewrite_blocks_and_balanced_orientations():
    a = {k: "first "+k for k in ("red", "green", "blue", "white")}
    b = {k: "second "+k for k in a}
    groups = rewrites.blocks(a, b)
    assert sorted(x for pair in groups.values() for x in pair) == sorted(a)
    for row in rewrites.comparisons(a, b, groups, "new").values():
        assert set(row) == set(rewrites.CELLS)
        for linked in (True, False):
            assert sum(v["A"].startswith("first") for (x, y), v in row.items() if (x == y) == linked) == 1
    with pytest.raises(ValueError):
        rewrites.blocks(a, {})


def test_one_reader_failing_on_links_fails_joint_screen():
    calls = {m: {i: {k: "M" if k[0] == k[1] else "D" for k in rewrites.CELLS}
                 for i in range(25)} for m in MODELS}
    for i in range(16):
        calls["codex"][i][0, 0] = "D"
    result = rewrites.score(calls)
    assert not result["pass"] and result["opus"]["pass"]
    assert result["codex"]["linked"] == {"M": 34, "D": 16}
    calls["codex"][0][0, 0] = "M"
    assert rewrites.score(calls)["pass"]


def test_plot_reuse_and_exact_repetition_are_separate():
    item = dict.fromkeys(["plot", *reuse.ELEMENTS], "M")
    assert reuse.detailed(item | {"plot": "D"}) == "M"
    assert reuse.detailed(item | {"recipient": "U"}) == "U"
    assert reuse.detailed(item | {"recipient": "U", "motive": "D"}) == "D"
    with pytest.raises(ValueError):
        reuse.Features.model_validate(item | {"lasting": "?"})
