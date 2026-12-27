"""Keep real and planted choices separate, with no live readers in tests."""

from datetime import datetime, timedelta

import pytest

from storybench.validate import clues, questions, read_on


def test_hold_the_mystery_fixed():
    cases = {i: {"opening": "a shared event", "answer": "one", "clue": "two", "pause": "three"}
             for i in range(32)}
    checks = {i: {k: {"puzzle": label, "routes_left": 2} for k, label in clues.LABEL.items()}
              for i in cases}
    choices = {n: {i: {(a, b, j): a for a, b in clues.PAIRS for j in range(2)}
                   for i in cases} for n in ("opus", "codex")}
    assert clues.score(cases, checks, choices)["pass"]
    for i in range(9):
        checks[i]["answer"]["puzzle"] = "advanced"
    out = clues.score(cases, checks, choices)
    assert not out["pass"] and out["clue_answer"]["mean"] == 1
    for i in cases:
        checks[i]["answer"]["puzzle"] = "answered"
        choices["opus"][i]["clue", "answer", 0] = "answer"
    out = clues.score(cases, checks, choices)
    assert out["clue_answer"]["mean"] == .75 and not out["pass"]


def row(p, a, b, delay=100):
    return {"prompt": p, "chosen_story": (a+" ")*180, "rejected_story": (b+" ")*180,
            "chosen_timestamp": datetime(2000, 1, 1),
            "rejected_timestamp": datetime(2000, 1, 1)+timedelta(seconds=delay)}


def test_fresh_sample_rejects_earlier_prompts_even_with_other_texts():
    rows = [row("old", "m", "n"), row("other", "z", "q"), row("old", "used", "t"),
            row("known", "k", "w"), row("older", "past", "s"),
            row("late", "p", "r", 901), row("has_link", "x", "https://example.org")]
    excluded = [row("Known", "d", "e")]
    prior = {0: {"texts": {"a": "USED "*180}}}
    panel = {0: {"pool": {"source": ["past "*90, "past "*90]}}}
    result = questions.select(rows, excluded, prior, panel, n=1)
    assert result[0]["row"] == 1
    swapped = [row("other", "q", "z")]
    assert questions.select(swapped, [], {}, {}, n=1)[0]["texts"] == result[0]["texts"]
    with pytest.raises(ValueError):
        questions.select(rows, excluded, prior, panel, n=2)


def test_question_needs_verbatim_evidence_and_cannot_score_an_absence():
    test = {"question": "Why?", "quote": "no rain", "clue": True, "stakes": False}
    questions.validate("With no\nrain", test)
    with pytest.raises(ValueError):
        questions.validate("With rain", test)
    with pytest.raises(ValueError):
        questions.validate("With no rain", dict(test, question="", quote=""))
    output = questions.predictions({0: {"a": "no rain", "b": "x y z"}},
                                   {0: {"a": test, "b": dict(test, clue=False, stakes=True)}})
    assert output == {0: {"score": "tie", "length": "b"}}


def test_real_excerpts_reverse_without_exposing_scores():
    tasks, key = questions.pairs({0: {"a": "one", "b": "two"}})
    assert tasks[0][0]["A"] == tasks[0][1]["B"]
    assert key[0][0]["A"] == key[0][1]["B"]
    assert set(tasks[0][0]) == {"A", "B"}


def test_votes_never_decide_pass_and_too_many_ties_fail():
    predictions = {i: {"score": "a", "length": "tie"} for i in range(64)}
    choices = {i: {0: "a", 1: "a"} for i in predictions}
    labels = {i: {"votes": -10, "earlier": 20} for i in predictions}
    out = questions.score(predictions, choices, labels)
    assert out["pass"] and out["votes"]["score"]["mean"] == 0
    for i in range(17):
        predictions[i]["score"] = "tie"
    out = questions.score(predictions, choices, labels)
    assert not out["pass"] and out["score"]["half"] == 34
    assert out["score"]["mean"] == (47 + 17*.5) / 64
    choices[0][1] = "pass"
    out = questions.score(predictions, choices, labels)
    assert out["usable"] == 127 and out["repeat"]["mean"] == 63.5/64
    del choices[0][1]
    with pytest.raises(ValueError):
        questions.score(predictions, choices, labels)


def test_holdout_requires_both_readers_and_never_counts_unanimous_passes():
    texts = {i: {"a": "one", "b": "two words"} for i in range(128)}
    labels = {i: {"votes": 9, "earlier": -3} for i in texts}
    decisions = {k: {i: {0: "a", 1: "a"} for i in texts} for k in ("opus", "codex")}
    results = read_on.score(texts, decisions, labels)
    assert results["pass"] and results["unanimous"]["wins"] == 128
    for k in decisions:
        decisions[k][0] = {0: "pass", 1: "pass"}
    for i in range(1, 128):
        decisions["codex"][i][0] = "b"
    results = read_on.score(texts, decisions, labels)
    assert not results["pass"] and results["opus"]["pass"]
    assert results["unanimous"]["votes"] is None
    assert results["agreement"]["mean"] == .5
    assert results["codex"]["repeat"]["mean"] == .5/128
    with pytest.raises(ValueError):
        read_on.score(texts, {"opus": decisions["opus"]}, labels)
