import pytest

from storybench.validate import sufficiency as s
from storybench.validate.leads_report import WHO


def example():
    left = {i: {"maker": "M", "peer": "P"} for i in range(24)}
    right = {i: WHO | {"open": "M"} for i in range(24)}
    flags = {i: {(side, k): "Y" if k != "open" else "N"
                 for side, g in (("source", left), ("other", right)) for k in g[i]} for i in range(24)}
    return left, right, flags


def test_failing_to_decide_both_roles_cannot_establish_a_change():
    assert s.combine("U", "U") == s.combine("M", "U") == s.combine("U", "P") == "U"
    assert s.combine("M", "P") == "D"
    assert s.combine("M", "M") == "M"
    result = s.report(*example())
    assert result["pass"] and result["filtered"]["pass"]
    assert result["change"]["mean"] == 1
    assert not result["unfiltered"]["pass"]
    assert result["unfiltered"]["counts"]["U"] == {"M": 24, "D": 24}


def test_refusing_everything_fails_even_with_all_unknowns_right():
    left, right, flags = example()
    for row in flags.values():
        row.update(dict.fromkeys(row, "N"))
    out = s.report(left, right, flags)
    assert out["open"]["count"] == 24 and not out["pass"]
    assert out["filtered"]["counts"]["M"] == {"U": 48}
    assert not out["filtered"]["pass"]


def test_direction_matters_and_missing_cells_stop_scoring():
    left, right, flags = example()
    for row in flags.values():
        row["source", "maker"] = "N"
    assert s.report(left, right, flags)["filtered"]["counts"]["D"] == {"D": 24, "U": 24}
    del flags[0]["source", "maker"]
    with pytest.raises(ValueError):
        s.report(left, right, flags)


def test_surface_cues_look_at_repeated_names_and_collective_language():
    left, right = {}, {}
    for i, rare in enumerate(("red", "blue", "gold")):
        left[i] = {"scene": "The door faced Jo and Kim.", "maker": "Jo " + rare, "peer": "Kim " + rare}
        right[i] = left[i] | {"open": "Jo and Kim both " + rare}
    out = s.shortcuts(left, right)
    assert out["open"] == {"n": 3, "one_name": 3, "no_collective": 3, "words": 3}
    assert out["explicit"] == out["implied"]
    assert out["implied"]["one_name"] == out["implied"]["no_collective"] == 6
    with pytest.raises(ValueError):
        s.shortcuts(left, {0: right[0]})


def test_no_other_versions_of_a_held_out_family_enter_word_counts():
    # With the other endings leaked, four identical instances signal the answer.
    # Holding out the whole family leaves no known words. A tie means open.
    left = {i: {"scene": "Two names", "maker": k, "peer": k} for i, k in enumerate(("red", "blue"))}
    right = {i: row | {"open": ["gold", "green"][i]} for i, row in left.items()}
    out = s.shortcuts(left, right)
    assert out["open"]["words"] == 2
    assert out["explicit"]["words"] == out["implied"]["words"] == 0
