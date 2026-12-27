"""Synthetic panels, no R or external files required."""

import numpy as np
import pytest

from storybench.validate import chapters, panels, held_chapters as held


def test_checksum_precedes_r(tmp_path, monkeypatch):
    src = tmp_path / "unknown"
    src.write_bytes(b"not real")
    monkeypatch.setattr(chapters.subprocess, "run", lambda *a, **kw: pytest.fail("invoked R"))
    with pytest.raises(ValueError, match="pinned"):
        chapters.panel(src)


def test_offsets_and_two_way_effects():
    rng = np.random.default_rng(11)
    a = rng.normal(size=(21, 27, 5))
    x = chapters.design(a)
    np.testing.assert_equal(x[:, :, 5], a[:, 2:, 1])
    np.testing.assert_equal(x[:, :, 6], a[:, :-2, 1])
    z = chapters.centered(x)
    np.testing.assert_allclose(z.mean(axis=1), 0, atol=1e-12)
    np.testing.assert_allclose(z.mean(axis=0), 0, atol=1e-12)
    changed = x+rng.normal(size=(21, 1, 7))+rng.normal(size=(1, 25, 7))
    assert chapters.statistics(changed) == pytest.approx(chapters.statistics(x))
    z = z.reshape(-1, 7)
    z /= z.std(axis=0)
    b = np.linalg.lstsq(z[:, :2], z[:, 5], rcond=None)[0]
    assert chapters.statistics(x)["forward"] == pytest.approx(b[0])


def test_next_effect_is_distinct_from_previous_interest():
    a = np.random.default_rng(4).normal(size=(30, 27, 5))
    a[:, 1:, 1] = a[:, :-1, 0]
    out = chapters.bootstrap(a, draws=15)
    assert out["forward"]["estimate"] == pytest.approx(1)
    assert out["direction"]["ci90"][0] > .7
    with pytest.raises(ValueError):
        chapters.statistics(np.zeros((5, 6, 7)))
    with pytest.raises(ValueError):
        chapters.splits(a, sizes=(16,), draws=4)


def test_ties_and_interior_alignment():
    x = np.array([[1., 0, -1, 0]])
    assert panels.direction(x, -x)[0] == .25
    alternating = np.array([[1., -1]*13])
    d = panels.compare(alternating, alternating)
    assert d["all"]["median"] == 1 and d["over_earlier"]["median"] == 1
    assert d["later"]["median"] == 0
    with pytest.raises(ValueError):
        panels.direction(x, x[:, 1:])


def test_panel_roles_cannot_share_a_person():
    a = np.random.default_rng(6).normal(size=(8, 27, 5))
    with pytest.raises(ValueError):
        panels.split(a, np.array([[0, 1, 2, 3, 4, 5, 6, 0]]), 4)
    with pytest.raises(ValueError):
        panels.split(a, np.array([np.arange(8)]), 5)


def test_each_held_step_once_and_no_shared_chapter():
    visited = []
    for train, test in held.folds():
        assert not set(np.r_[train, train+1]) & set(np.r_[test, test+1])
        visited.extend(test.tolist())
    assert visited == list(range(26))


def test_holdout_cannot_change_own_fit_or_scaling():
    rng = np.random.default_rng(7)
    x = rng.normal(size=(3, 26, 2))
    y = rng.normal(size=(3, 26))
    original = held.predict(x, y)
    # Step six touches the same chapter as the final test step in the first fold.
    y[:, :7] += 1000
    x[:, 6] += 1000
    np.testing.assert_allclose(held.predict(x, y)[:, :6], original[:, :6])
    assert np.isfinite(held.predict(np.ones_like(x), y)).all()


def test_ridge_matches_individual_fit():
    rng = np.random.default_rng(8)
    x = rng.normal(size=(2, 26, 3))
    y = rng.normal(size=(2, 26))
    fitted = held.predict(x, y)
    for train, test in held.folds():
        z = (x[1]-x[1, train].mean(0))/x[1, train].std(0)
        w = z[train]
        base = y[1, train].mean()
        b = np.linalg.solve(w.T @ w/len(w)+.1*np.eye(3), w.T @ (y[1, train]-base)/len(w))
        np.testing.assert_allclose(fitted[1, test], base+z[test]@b)
