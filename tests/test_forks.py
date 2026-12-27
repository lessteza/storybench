"""Small invented fixtures for E56G–59. No clients, external datasets or saved judgments."""

import json

import pytest

from storybench.validate import accounts, consult, forks, forks_report, third_reader, third_report
from storybench.validate.forks_writer import assignment
from storybench.validate.trajectory_packets import Study, packets


@pytest.mark.parametrize("contact", ["https://example.org/", "x@example.org", "@handle", "u/handle"])
def test_contacts_removed(contact):
    assert consult.UNSAFE.search(contact)
    assert not consult.UNSAFE.search(consult.scrub("keep " + contact))
    assert consult.scrub("[keep me](https://example.org)") == "keep me"


async def test_google_offline_never_queries_and_pins_model_and_text(tmp_path, monkeypatch):
    s = Study(live=False, root=tmp_path)
    inputs = {0: {"a": "a story"}}
    async def blocked(*args):
        pytest.fail("network call")
    monkeypatch.setattr(consult, "consult", blocked)
    with pytest.raises(FileNotFoundError):
        await consult.google(s, "test", inputs, "task", forks.Pick)
    token = next(iter(next(packets("test", inputs, 16))))
    path = tmp_path / "test" / "000.json"
    path.parent.mkdir()
    saved = {"model": consult.HELIUM, "request": "wrong", "text": json.dumps({token: "A"})}
    path.write_text(json.dumps(saved))
    with pytest.raises(ValueError, match="Changed request"):
        await consult.google(s, "test", inputs, "task", forks.Pick)


def test_scrub_and_reverse_preserve_labels_and_stops():
    pair = {0: {"a": ["[yes](https://example.org)"]*4, "b": ["no"]*4}}
    tasks, key, scrubbed = third_reader.prepare(pair)
    assert scrubbed == [0]
    assert third_reader.reverse(third_reader.reverse(tasks)) == tasks
    picks = {0: {j: {"read": "A"} for j in range(1, 5)}}
    answers = third_reader.unblind(picks, third_reader.reverse(key))
    assert all(answers[0][j] == key[0][j]["B"] for j in picks[0])


def test_missing_reverse_pass_is_not_a_pass():
    choices = {i: dict.fromkeys(range(1, 5), "a") for i in range(32)}
    result = third_report.score(choices, choices, choices, None, [0])
    assert result["primary_pass"] and result["pass"] is None
    unstable = {i: dict.fromkeys(range(1, 5), "pass") for i in choices}
    result = third_report.score(choices, choices, choices, unstable, [0])
    assert result["repeat"]["mean"] == .5 and not result["pass"]
    del choices[0][1]
    with pytest.raises(ValueError):
        third_report.score(choices, choices, choices, None, [])


def fixtures():
    cases = {i: {"opening": "a", "route": "x", "detail": "y", "question": "z"} for i in range(32)}
    checks = {i: {k: {"routes_left": 1 if k == "route" else 2, "new_question": k == "question"}
                  for k in forks.ARMS} for i in cases}
    votes = {n: {i: {(a, b, j): a for a, b in forks.PAIRS for j in range(2)} for i in cases}
             for n in forks.MODELS}
    return cases, checks, votes


def test_forks_present_both_orders_separately_without_labels():
    cases, _, _ = fixtures()
    tasks, key = forks.contrasts(cases, "reader")
    assert list(assignment().values()).count("hydrogen") == 16
    for i, row in tasks.items():
        for a, b in forks.PAIRS:
            x, y = (row[a, b, j] for j in range(2))
            assert set(x) == {"A", "B", "opening"}
            assert x["A"] == y["B"] == cases[i][key[i][a, b, 0]["A"]]
    for packet in packets("test", tasks, 16):
        assert len({item[0] for item in packet.values()}) == 16


def test_thresholds_and_partial_coverage():
    cases, checks, votes = fixtures()
    assert forks_report.score57(cases, checks, votes)["pass"]
    del votes["helium"]
    result = forks_report.score57(cases, checks, votes)
    assert result["pass"] is None and result["observed_thresholds"]
    for i in range(9):
        checks[i]["question"]["routes_left"] = 1
    result = forks_report.score57(cases, checks, votes)
    assert result["route_detail"]["mean"] == 1 and not result["observed_thresholds"]
    del votes["opus"][0]["route", "detail", 1]
    with pytest.raises(ValueError):
        forks_report.score57(cases, checks, votes)


def test_position_effect_and_pass_are_distinct():
    cases, _, votes = fixtures()
    for reader in votes:
        _, key = forks.contrasts(cases, reader)
        for i in cases:
            for k in votes[reader][i]:
                votes[reader][i][k] = key[i][k]["A"] if reader != "opus" else "pass"
    out = forks_report.comparison(cases, votes, "route", "detail")
    assert out["mean"] == .5 and out["consistency"]["mean"] == pytest.approx(1/6)
    assert out["position_gap"]["mean"] == pytest.approx(2/3)


def stories():
    return {i: {k: {"scene": "once", "ending": k + " end"}
                for k in ("source", *forks.VARIANTS)} for i in range(16)}


def test_mask_only_the_candidate_and_keep_order():
    for row in forks.comparisons(stories(), "test").values():
        for k in forks.VARIANTS:
            a, b = (row[k, cut] for cut in forks.CUTS)
            assert list(a) == list(b) == ["A", "B"]
            assert set(a.values()) == {"once\n\nsource end", "once"}
            assert all(a[s] == b[s] or a[s] + "\n\n" + k + " end" == b[s] for s in "AB")


def test_unknown_is_neither_a_difference_nor_a_match():
    rows = {i: {(k, cut): forks_report.target(k, cut) for k in forks.VARIANTS for cut in forks.CUTS}
            for i in range(16)}
    assert forks_report.score58({"codex": rows})["pass"] is None
    assert forks_report.score58({"codex": rows, "helium": rows})["pass"]
    for i in range(3):
        rows[i]["match", "hidden"] = "D"
    result = forks_report.evidence(rows)
    assert not result["pass"] and result["complete"]["count"] == 13
    assert result["inconclusive"] == {"D": 3, "U": 45}


def test_same_accounts_different_verdict():
    extra = {i: {"outcome": "loss", "recipient": "peer"} for i in range(16)}
    tasks = accounts.comparisons(stories(), extra, "r")
    assert len(list(packets("x", tasks, 16))) == 12
    for row in tasks.values():
        for c in accounts.CHANGES:
            for j in (0, 1):
                items = [" ".join(row[c, j, t].values()) for t in accounts.LABELS]
                assert len(set(len(x.split()) for x in items)) == 1
                assert len(set(x.split("The surviving")[0] for x in items)) == 1
                assert ("confirmed the first" in items[0]) == (j == 0)
                assert ("confirmed the first" in items[1]) == (j == 1)
    correct = {i: {k: k[2] for k in row} for i, row in tasks.items()}
    assert accounts.score({"codex": correct, "opus": correct})["pass"]
    unsure = {i: dict.fromkeys(row, "U") for i, row in tasks.items()}
    result = accounts.score({"codex": correct, "opus": unsure})
    assert not result["pass"] and sum(result["opus"]["correct"].values()) == 64
