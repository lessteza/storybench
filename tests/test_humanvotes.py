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
