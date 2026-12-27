"""Small synthetic checks for E42–46. No model files or downloaded stories required."""

from itertools import product
import random

import numpy as np
import pytest

from storybench.validate import arena, engagement, passages, plot_fit, plot_style, reader_link, repetition


def test_vectors_preserve_input_order_across_partial_replay(tmp_path):
    calls = []

    def stub(lines):
        calls.extend(lines)
        return np.array([[len(s)] * passages.WIDTH for s in lines])

    cache = tmp_path / "v.sqlite"
    first = "First. Second!\nThird."
    second = "Last?"
    list(passages.vectors([second], cache, encoder_factory=lambda: stub))
    result = dict(passages.vectors([first, second, second], cache, encoder_factory=lambda: stub))
    assert list(result) == [first, second] and calls == [second, "First.", "Second!", "Third."]
    assert result[first][:, 0].tolist() == [6, 7, 6]
    replay = dict(passages.vectors([first], cache, encoder_factory=lambda: pytest.fail("unexpected inference")))
    np.testing.assert_array_equal(replay[first], result[first])


def test_middle_control_preserves_baseline_and_endpoints():
    v = passages.unit(np.random.default_rng(0).normal(size=(21, 10)))
    x = engagement.sections(v)
    changed = engagement.shuffle_middle(x, random.Random(0))
    np.testing.assert_equal(x[[0, -1]], changed[[0, -1]])
    np.testing.assert_allclose(np.sort(x, axis=0), np.sort(changed, axis=0))
    a, b = (engagement.features("Sentence. " * 21, z) for z in (x, changed))
    np.testing.assert_allclose(a[:6], b[:6])
    assert not np.allclose(a[6:], b[6:])
    with pytest.raises(ValueError):
        engagement.sections(v[:7])


def test_return_needs_a_gap():
    x = np.eye(8)
    x[-1] = x[0]
    assert engagement.order_features(x)[-1] == 1
    np.testing.assert_allclose(engagement.order_features(np.ones((8, 1))), 0)


def test_fold_excludes_repeated_prompts_and_text():
    pairs = [(str(i), f"x{i}", f"y{i}") for i in range(8)] + [("0", "x7", "x6")]
    covered = []
    for train, test in engagement.splits(pairs):
        covered += test
        assert not {pairs[i][0] for i in train} & {pairs[i][0] for i in test}
        assert not {t for i in train for t in pairs[i][1:]} & {t for i in test for t in pairs[i][1:]}
    assert sorted(covered) == list(range(len(pairs)))


def test_prompt_fit_matches_explicit_regression_with_dummies():
    rng = np.random.default_rng(3)
    groups = np.repeat(np.arange(12), 6)
    y, x, z = rng.normal(size=(3, len(groups)))
    y += x * .5 + z + groups
    controls = np.column_stack([np.eye(12)[groups], z])
    target = np.column_stack([y, x])
    residual = target - controls @ np.linalg.lstsq(controls, target, rcond=None)[0]
    got = engagement.partial_ci(list(groups), y, x, z[:, None], draws=50)
    assert got[0] == pytest.approx(np.corrcoef(residual.T)[0, 1])


def test_placebo_bootstrap_excludes_even_resampled_copies():
    x = passages.unit(np.random.default_rng(0).normal(size=(4, 3, 2, 6)))
    sample = [0, 0, 1, 3]
    same, placebo = repetition.contrasts(x)
    value = repetition.estimates(same, placebo, np.array([[2, 1, 0, 1]]))[0]
    for w in range(3):
        def diff(p, q):
            own = x[p, w, 0] @ x[p, w, 1] if p == q else (x[p, w] @ x[q, w].T).mean()
            rivals = [x[p, w, i] @ x[q, other, j] for other, i, j in product(range(3), range(2), range(2)) if w != other]
            return own - np.mean(rivals)

        direct = np.mean([diff(p, p) for p in sample]) - np.mean([diff(p, q) for p in sample for q in sample if p != q])
        assert value[w] == pytest.approx(direct)


def test_writer_fingerprint_cancels_but_prompt_specific_repetition_survives():
    # Every writer has a private unit vector that never varies by prompt.
    x = np.broadcast_to(np.eye(3)[None, :, None], (6, 3, 2, 3))
    writers = ["a", "b", "c"]
    r = repetition.summary(x, writers, draws=50)
    assert r["same"] == r["placebo"] == 1
    np.testing.assert_allclose(r["corrected"], 0, atol=1e-12)
    repeated = np.repeat(np.eye(18).reshape(6, 3, 1, 18), 2, axis=2)
    assert repetition.summary(repeated, writers, draws=50)["corrected"][0] == 1
    assert repetition.permutation_p(repeated, 1, draws=99) < .05


def test_cross_summary_uses_only_opposite_views():
    x = np.repeat(np.eye(12).reshape(4, 3, 1, 12), 2, axis=2)
    blank = np.zeros_like(x)
    x, y = np.concatenate((x, blank), axis=3), np.concatenate((blank, x), axis=3)
    r = repetition.summary(x, list("abc"), other=y, draws=50)
    np.testing.assert_allclose(r["corrected"], 0, atol=1e-12)
    assert repetition.summary(x, list("abc"), other=x, draws=50)["corrected"][0] == 1


def test_missing_samples_and_ambiguous_retrieval():
    rows = [{"prompt_id": "p", "story_id": k, "writer": "w", "text": k} for k in "ab"]
    with pytest.raises(ValueError):
        repetition.matrix(rows[:1], {})
    hits = repetition.retrieve(rows, rows, lambda a, b: 1)
    assert hits["top_one"][0] == .5


def test_readers_are_distinct_and_order_invariant():
    rows = [{"Story ID": i, "Worker ID": r, "Prompt": i // 2, "Story": "some text", "Model": "m",
             "Surprise": (r + i) % 5, "Coherence": (2 * i + r) % 5, "Engagement": (i - r) % 5}
            for i, r in product(range(24), range(3))]
    g, z = reader_link.observations(rows)
    assert len(g) == 24 * 6
    _, shared = reader_link.observations(rows, shared=True)
    assert len(shared) == 24 * 3
    # First reader's own engagement cannot be assigned to either of their two surprise rows.
    assert not np.any(z[:2, -1] == shared[0, -1])
    perm = reader_link.slopes(*reader_link.observations(rows[::-1]), draws=50)
    assert reader_link.slopes(g, z, draws=50)["high"][0] == pytest.approx(perm["high"][0])
    rows[0]["Worker ID"] = rows[1]["Worker ID"]
    with pytest.raises(ValueError, match="distinct"):
        reader_link.observations(rows)


def test_plot_style_rejects_missing_and_malformed_choices():
    assert [plot_style.choice(s) for s in ("A++", "B (slightly)", None, "", "Both")] == ["A", "B", None, None, None]
    r = {k: {"wp": "p", "model": w, "story": k} for k, w in zip(("ref", "story_a", "story_b"), "xyz")}
    total, valid = plot_style.comparisons([dict(r, evaluation=v) for v in (
        {"plot_similarity": "A", "style_similarity": "B+"}, {"plot_similarity": "A"}, "")])
    assert total == 3 and len(valid) == 1 and valid[0]["answer"] == "A"


def test_plot_features_are_symmetric_and_fits_respect_weighting():
    vecs = passages.unit(np.random.default_rng(1).normal(size=(16, 8)))
    a = plot_fit.Story.make("A. B. C. D.", vecs[:4])
    b = plot_fit.Story.make("I left. You stayed. " * 6, vecs[4:])
    np.testing.assert_allclose(plot_fit.features(a, b), plot_fit.features(b, a))
    x, y = vecs[:4], np.array([1., 0., 0., 1.])
    count = np.array([1, 2, 1, 3])
    explicit = arena.fit(np.repeat(x, count, axis=0), np.repeat(y, count))
    np.testing.assert_allclose(arena.fit(x, y, sample_weight=count), explicit)


def test_cross_release_link_holds_out_both_ids_and_unresolved_pool():
    rows = [{"prompt": "q", "ref": "x", "a": "y", "b": "z"}]
    item = {k: {"wp": "p", "story": "x", "model": "m"} for k in ("ref", "story_a", "story_b")}
    links = plot_fit.links_by_text(rows, [{"input": item}])
    assert links == {"p": "q"}
    assert plot_fit.exclusions({"p"}, set("pqrs"), links) == set("pq")
    assert plot_fit.exclusions({"s"}, set("pqrs"), links) == set("prs")
    with pytest.raises(ValueError):
        plot_fit.links_by_text(rows + [dict(rows[0], prompt="p")], [])
