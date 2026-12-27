"""Synthetic check of the E77 reader comparison."""

import numpy as np
import pytest

from storybench.validate import installments as m


def test_no_partial_conditions_or_inconsistent_average():
    placeholder = dict.fromkeys(("condition", *m.FIELDS), " ")
    row = {"condition": "3", "dffi_1": "2", "dffi_2": "3", "dffi_avg": "2.5", "enjoy_avg": "5"}
    arms = m.parse([row, placeholder], (0, 0, 1))
    assert arms["cliff"].tolist() == [[3, 2, 2.5, 5]]
    for change in ({"dffi_avg": "1"}, {"condition": ""}, {"dffi_1": "4.5"}, {"enjoy_avg": "8"}):
        with pytest.raises(ValueError):
            m.parse([row | change, placeholder], (0, 0, 1))


def test_weighted_cross_product_equals_explicit_reader_resampling():
    x = np.array([[5., 4, 4.5, 4], [2, 4, 3, 3], [2, 2, 2, 7]])
    y = np.array([[3., 5, 4, 6], [2, 4, 3, 3]])
    rng = np.random.default_rng(123)
    a, b = m.counts(3, rng, 50), m.counts(2, rng, 50)
    left = m.compare(x, y, a, b)
    right = m.compare(y, x, b, a)
    diffs = []
    for nx, ny in zip(a, b, strict=True):
        p, q = x.repeat(nx, axis=0), y.repeat(ny, axis=0)
        direct = np.mean([.5+.5*np.sign(i-j) for i in p for j in q], axis=0)
        diffs.append(direct[0]-direct[3])
    np.testing.assert_allclose(left["over_enjoyment"]["ci90"], np.quantile(diffs[1:], [.05, .95]))
    assert left["over_enjoyment"]["estimate"] == pytest.approx(diffs[0])
    assert left["series"]["tie"] == pytest.approx(2/6)
    for name in m.MEASURES:
        assert left[name]["probability"]["estimate"] + right[name]["probability"]["estimate"] == pytest.approx(1)


def test_equal_gains_on_enjoyment_and_series_fail_the_dissociation():
    arms = {k: np.ones((4, 4)) for k in m.ARMS.values()}
    arms["cliff"] += 2
    assert not m.summarize(arms, draws=20)["pass"]
    arms["cliff"][:, 3] -= 2
    assert m.summarize(arms, draws=20)["pass"]
