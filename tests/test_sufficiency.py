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
