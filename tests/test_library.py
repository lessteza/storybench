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
