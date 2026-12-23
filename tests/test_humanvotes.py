import json

from storybench.validate import humanvotes


def test_page_hides_the_writer_and_votes_are_scored(tmp_path):
    pairs = [{"id": i, "prompt": "p", "human": f"HUMAN {i}", "model": f"OTHER {i}", "writer": "secret-writer"} for i in range(6)]
    path, k = humanvotes.build_page(pairs, 4, d=tmp_path)
    assert k == 4 and "secret-writer" not in path.read_text()
    key = json.loads((tmp_path / "vote_key.json").read_text())
    assert sorted(v["human"] for v in key["pairs"].values()) == ["A", "A", "B", "B"]
    votes = {"kit": key["kit"], "rater": "x", "votes": {p: {q: v["human"] for q, _ in humanvotes.QUESTIONS} for p, v in key["pairs"].items()}}
    (tmp_path / "v.json").write_text(json.dumps(votes))
    assert "1.00 (1.00-1.00)" in humanvotes.report([tmp_path / "v.json"], tmp_path)


def test_closeness_counts_only_beyond_what_other_readers_say():
    from storybench.validate.humanvotes import pull_of
    say = lambda interest, closer: {"interest": interest, "closer": closer}  # noqa: E731
    everyone_likes_a = {u: {"p": say("A", c)} for u, c in (("x", "A"), ("y", "B"), ("z", "tie"))}
    assert [v for _, v in pull_of(everyone_likes_a, "closer")] == [0, 0]
    own_taste = {"x": {"p": say("A", "A")}, "y": {"p": say("B", "B")}}
    assert [v for _, v in pull_of(own_taste, "closer")] == [1, 1]
    assert pull_of({"x": {"p": say("A", "A")}}, "closer") == []
