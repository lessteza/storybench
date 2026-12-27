from collections import Counter

import pytest

from storybench.validate import rule_swap as s


def gold():
    who = {i: s.expected(f) for i, f in enumerate(s.design())}
    flags = {i: {k: "N" if v == "U" else "Y" for k, v in r.items()} for i, r in who.items()}
    return flags, who


def test_same_ending_and_words_but_opposite_answers():
    row = ["X", "Y", "place", "act", "a role", "small", "large", "room", "waited"]
    versions = s.build(row, True, False, True)
    assert len(s.signature({0: versions})) == 64
    assert s.expected((True, False, True))[0, 0] == "P"
    assert s.expected((False, False, False))[1, 1] == "M"
    for j in range(2):
        a, b = [versions[i, j]["story"] for i in range(2)]
        assert a.split("\n\n")[1] == b.split("\n\n")[1]
        assert Counter(a.split()) == Counter(b.split()) and a != b
        assert s.expected((True, False, False))[j, 1-j] == "U"
    assert set(Counter(s.design()).values()) == {3} and len(set(s.design())) == 8
    with pytest.raises(ValueError):
        s.build(row[:6]+["small"]+row[7:], True, False, True)


def test_only_evidence_can_be_restored_by_veto():
    flags, who = gold()
    perfect = s.report(flags, who)
    for name in ("evidence", "roles", "veto"):
        assert perfect[name]["pass"]
        assert perfect[name]["splits"]["inverted"]["decided"]["count"] == 24
    assert perfect["identical_endings"] == {"both_right": 48}
    for row in who.values():
        row.update({k: "M" for k in s.CELLS if row[k] == "U"})
    result = s.report(flags, who)
    assert result["veto"]["pass"] and not result["roles"]["pass"]
    who[0][0, 0] = "U"
    assert s.report(flags, who)["veto"]["families"]["count"] == 23


def test_ending_only_cannot_pass_and_missing_cells_fail_closed():
    flags, who = gold()
    for r in flags.values():
        r.update({k: "YN"[k[1]] for k in s.CELLS})
    result = s.report(flags, who)
    assert result["identical_endings"] == {"same_Y": 24, "same_N": 24}
    assert result["evidence"]["families"]["count"] == 0
    assert result["evidence"]["correct"]["Y"]["count"] == 24
    assert not result["evidence"]["pass"]
    del flags[0][0, 0]
    with pytest.raises(ValueError):
        s.report(flags, who)
