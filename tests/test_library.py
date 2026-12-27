"""Known small rankings with ties and partially observed verifications."""

import numpy as np
import pytest

from storybench.validate import library, verify_library as verify


def test_missing_field_or_missing_pivot_gives_zero_similarity():
    a = {"pivot": 1, "choice": "keep", "motive": "unknown", "consequence": "unknown."}
    x = library.encode([a, a | {"pivot": 0}], library.SHORT, {"keep": np.ones(384)})
    assert x.shape == (2, 3, 384)
    assert not x[1].any() and not x[0, 1:].any() and x[0, 0].all()


def test_rank_places_ties_last_and_counts_only_candidates():
    scores = np.array([[1., .8, .8], [.2, .1, .4]])
    assert library.ranks(scores, [1, 0]).tolist() == [3, 2]
    with pytest.raises(ValueError):
        library.ranks(np.array([[np.nan]]), [0])


def test_unrelated_same_prompt_answer_is_separate_from_the_changed_fact():
    rows = np.tile([.8, .6, .9], (32, 1))
    found = library.local_scores(rows)
    assert found["E51"]["count"] == 16
    assert found["independent"]["count"] == found["E54"]["count"] == 0


def test_fields_only_match_corresponding_fields():
    m = np.array([[[1., 0], [0, 1]], [[0, 1], [1, 0]], [[1, 0], [0, 1]]])
    result = library.similarities(m, 1)
    assert result.shape == (2, 1, 2)
    assert result[:, 0, :].tolist() == [[0, 1], [0, 1]]


def test_first_accepted_candidate_unknown_and_tied_alternatives():
    scores = np.array([.5, .5, .6, .1])
    known = {0: True, 1: False}
    assert verify.classify(scores, 0, known, 2) == ("outside", 0)
    unresolved = verify.classify(scores, 0, known, 3)
    assert unresolved == ("unresolved", 1)
    blocked = verify.classify(scores, 0, known | {1: True}, 3)
    assert blocked == ("blocked", 0)
    hit = verify.classify(scores, 0, known | {2: False}, 3)
    assert hit == ("returned", 0)
    missed = verify.classify(scores, 0, known | {0: False, 2: True}, 3)
    assert missed == ("rejected", 0)
    bounds = verify.bounds([hit, unresolved, blocked, missed])
    assert bounds["lower"]["count"] == 1 and bounds["upper"]["count"] == 2
    assert bounds["unknown_ahead"] == 1
    with pytest.raises(ValueError):
        verify.classify(scores, 1, {0: True}, 3)


def test_removing_target_does_not_turn_missing_verdicts_into_no_match():
    scores = np.array([.95, .79, .7, .68, .6])
    known = {0: True, 1: False, 2: None}
    assert verify.omission(scores, 0, known, 1) == ("no_return", 1, 0)
    assert verify.omission(scores, 0, known, 3) == ("undecided", 3, 2)
    assert verify.omission(scores, 0, known | {3: True}, 3) == ("some_return", 3, 1)
    assert verify.omission(scores, 4, known, 1) == ("some_return", 1, 0)


def test_absent_target_coverage_counts_all_boundary_ties():
    scores = np.array([.7, .7, .7, .6])
    known = {0: False, 2: True}
    assert verify.omission(scores, 1, known, 1) == ("some_return", 2, 0)
    assert verify.omission(scores, 2, known, 1) == ("undecided", 2, 1)
    with pytest.raises(ValueError):
        verify.omission(scores, 2, known, 4)
    with pytest.raises(ValueError):
        verify.omission(scores, -1, known, 3)


def test_missing_pairs_do_not_all_affect_whether_any_hit_is_returned():
    scores = np.tile(np.arange(352), (32, 1))
    labels = [{351: True}]*16 + [{351: False}]*16
    counts = verify.coverage(scores, labels)
    assert counts["1"]["all"]["counts"] == {"some_return": 16, "no_return": 16}
    assert counts["3"]["all"] == {"n": 32, "counts": {"some_return": 16, "undecided": 16},
                                  "pairs": 96, "missing": 64, "missing_to_decide": 32}
    with pytest.raises(ValueError):
        verify.coverage(scores[:16], labels[:16])
