"""Synthetic E47–48 data. No stories, judgments or downloaded encoder required."""

from collections import Counter
import json

import numpy as np
import pytest

from storybench.validate import turns


@pytest.fixture
def root(tmp_path):
    for w in "ab":
        folder = tmp_path / w
        folder.mkdir()
        plot, payoff = [], []
        for i in range(12):
            p = {"source": f"source {w} {i}"}
            for key in ("near_same", "far_same", "near_other", "far_other"):
                p[key] = dict(plain=f"{key} factual", literary=f"{key} vivid")
            plot.append(p)
            payoff.append(dict(opening=f"opening {w} {i}", middle=["one", "two", "three"],
                               clue=i % 3 + 1, yes=i < 6, question="intended?", neutral="neutral",
                               irrelevant="extra", end="ending", flip="opposite", unresolved="open"))
        for name, data in (("plot", plot), ("payoff", payoff)):
            (folder / f"{name}.json").write_text(json.dumps(data))
    return tmp_path


def test_blind_packets_are_balanced(root):
    plots, payoffs = turns.load(root, "plot"), turns.load(root, "payoff")
    inputs, keys = turns.packets(plots, payoffs, {f: "reader?" for f in payoffs})
    assert all(set(item) == {"opening"} for item in inputs["open"]["items"].values())
    assert all(set(item) == {"opening", "reader", "intended"} for item in inputs["align"]["items"].values())
    for name in (f"read{i}" for i in range(1, 7)):
        group = inputs[name]["items"]
        assert len(group) == 48
        for prefix in "pr":
            rows = [keys[name, t] for t in group if t.startswith(prefix)]
            assert {r["family"] for r in rows} == plots.keys()
            assert set(Counter((r["arm"], r["family"][0]) for r in rows).values()) == {2}
        for token, item in group.items():
            k = keys[name, token]
            if token.startswith("p"):
                assert set(item) == {"source", "A", "B"}
                match = item[k["side"]]
                assert "_same" in match and ("vivid" in match) == k["literary"]
                assert ("near" in match) == (k["arm"].startswith("reverse") or k["arm"] == "near")
            else:
                assert set(item) == {"lines", "question"} and item["question"] == "reader?"
    sides = Counter((k["family"][0], k["arm"], k["side"]) for k in keys.values() if "side" in k)
    assert len(sides) == 24 and set(sides.values()) == {6}


def test_evidence_moves_and_neutral_replacement_is_unanswerable(root):
    for r in turns.load(root, "payoff").values():
        original, answer, evidence = turns.reading(r, "original")
        for arm in ("shuffle", "irrelevant"):
            lines, target, pair = turns.reading(r, arm)
            assert target == answer and lines != original
            assert [lines[n-1] for n in pair] == [original[n-1] for n in evidence]
        assert turns.reading(r, "flip")[1] != answer
        removed, target, pair = turns.reading(r, "removed")
        assert target == "U" and not pair and removed[r.clue] == "neutral"
        assert removed[-1] == original[-1]
        assert turns.reading(r, "unresolved")[1:] == ("U", [])


def test_no_partial_evidence_or_unaligned_question_credit():
    item = {"lines": ["opening", "one", "two", "three", "last"]}
    key = {"family": "a01", "arm": "original", "answer": "N", "evidence": [3, 5]}
    assert turns.score_payoff(item, key, "Y35", "R")["exact"]
    assert not turns.score_payoff(item, key, "N35", "X")["exact"]
    wrong = turns.score_payoff(item, key, "N25", "S")
    assert wrong["answer"] and not wrong["exact"] and wrong["overlap"] == pytest.approx(1/3)


def test_frozen_public_packets_and_private_key(root):
    turns.run("prepare", root)
    openings = json.loads((root / "blind/open.json").read_text())["items"]
    assert len(openings) == 24 and not (root / "blind/read1.json").exists()
    responses = root / "answers/open.json"
    responses.write_text(json.dumps({t: "first?" for t in openings}))
    turns.run("deal", root)
    responses.write_text(json.dumps({t: "changed?" for t in openings}))
    with pytest.raises(ValueError, match="Changed input"):
        turns.run("deal", root)
    path = root / "a/plot.json"
    path.write_text(path.read_text().replace("vivid", "revised"))
    with pytest.raises(ValueError, match="Changed input"):
        turns.run("prepare", root)


@pytest.mark.parametrize("bad", ['{"r25":"Y22"}', '{"r25":"U25"}', '{"r25":"Y25","r25":"U"}', '{}'])
def test_malformed_packets_rejected(root, bad):
    (root / "answers").mkdir()
    (root / "answers/read1.json").write_text(bad)
    with pytest.raises(ValueError):
        turns.answers(root, "read1", {"items": {"r25": {}}})


def test_replay_with_perfect_synthetic_responses(root, monkeypatch):
    turns.run("prepare", root)
    plots, payoffs = turns.load(root, "plot"), turns.load(root, "payoff")
    inputs, keys = turns.packets(plots, payoffs, {f: "reader?" for f in payoffs})
    for name, packet in inputs.items():
        out = {}
        for token in packet["items"]:
            k = keys[name, token]
            if token.startswith("p"):
                out[token] = k["side"]
            elif token.startswith("r"):
                out[token] = k["answer"] + "".join(map(str, k["evidence"]))
            else:
                out[token] = "reader?" if name == "open" else "S"
        (root / f"answers/{name}.json").write_text(json.dumps(out))
    turns.run("deal", root)
    monkeypatch.setattr(turns.passages, "vectors", lambda it: ((t, np.ones((1, 2))) for t in it))
    result = turns.run("report", root)
    for experiment in ("plot", "payoff"):
        assert result[experiment]["all_six"]["count"]["all"] == 24
        assert result[experiment]["pass"]
    assert result["plot"]["hard"]["cosine"]["mean"] == 0.5
