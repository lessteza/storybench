import numpy as np
import pytest

from storybench.validate import narrative, thirds


def test_alignment_preserves_order_and_permits_skips():
    x = np.eye(4)
    assert narrative.alignment(x) == pytest.approx(.8)
    assert narrative.alignment(x[::-1]) == pytest.approx(.2)
    assert narrative.alignment(np.zeros((2, 4))) == 0
    y = np.vstack([x[:2], np.zeros((3, 4)), x[2:]])
    assert narrative.alignment(y) == pytest.approx(6.4/11)
    assert narrative.alignment(y.T) == narrative.alignment(y)


def test_disjoint_excludes_reuse_across_positions():
    triples = [("aa", "bb", "cc"), ("dd", "aa", "ee"), ("ff", "gg", "hh")]
    ids = narrative.disjoint(triples)
    assert 2 in ids and len(ids) == 2
    assert len({s for i in ids for s in triples[i]}) == 6


def test_swapping_candidates_reverses_predictions_and_preserves_accuracy():
    vectors = {"source": np.eye(3), "copy": np.eye(3), "reverse": np.eye(3)[::-1]}
    left, right = narrative.predict([("source", "copy", "reverse"), ("source", "reverse", "copy")], vectors)
    assert left["gaps"]["ordered"] > 0 and left["gaps"]["reverse"] < 0
    assert all(v == -right["gaps"][k] for k, v in left["gaps"].items())
    out = narrative.evaluate([left, right], [True, False])
    assert out["methods"]["ordered"]["accuracy"] == 1
    assert out["methods"]["average"]["accuracy"] == .5
    assert all(v["accuracy"] == v["swapped"] for v in out["methods"].values())
    with pytest.raises(ValueError):
        narrative.evaluate([left], [0])


def test_endpoints_and_outcome_ticks_are_not_choice_labels():
    segments = thirds.positions(np.eye(5))
    assert np.flatnonzero(segments["last"]).tolist() == [3, 4]
    assert np.flatnonzero(segments["first"]).tolist() == [0, 1]
    scores = {"first": 1., "last": -1.}
    low = thirds.row(scores, [True, [False]*2, [True]*2, [True]*2])
    high = thirds.row(scores, [False, [True]*3, [False]*3, [True, False, False]])
    group = thirds.grouped([low, high], "outcomes")
    assert group["contrast"] == 2 and not group["one"]["n"]
    assert thirds.grouped([low], "outcomes")["contrast"] is None
    with pytest.raises(ValueError):
        thirds.row(scores, [True, [True], [True, True], [False, True]])
