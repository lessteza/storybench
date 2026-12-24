import numpy as np

from storybench.runs import write_jsonl
from storybench.validate import arena as a


def test_selection():
    story = "word " * 300
    assert a.usable("Write a short story about a lighthouse.", story, story)
    assert not a.usable("Write a poem and a story about a lighthouse.", story, story)
    assert not a.usable("What is a lighthouse?", story, story)
    assert not a.usable("Write a short story about a lighthouse.", story, "too short")


def test_weights_recover_a_known_rule():
    rng = np.random.default_rng(0)
    x = rng.normal(size=(600, 2))
    y = x @ [2.0, 0.0] + rng.logistic(size=600) > 0
    x = np.where(y[:, None], x, -x)  # chosen story minus the other
    p = a.held_out(x, [str(i) for i in range(600)])
    assert (p > 0.5).mean() > 0.7
    noise = a.held_out(rng.normal(size=(600, 2)), [str(i) for i in range(600)])
    assert 0.42 < (noise > 0.5).mean() < 0.58


def test_report_shows_a_lean(tmp_path):
    for m in a.MEASURES:
        write_jsonl(tmp_path / f"arena_{m}_j.jsonl", [{"id": i, "group": str(i), "right": float(i % 2), "longer": float(i % 2), "log_length": 0.3 if i % 2 else -0.3,
                                                       "good_model": "claude-x" if i % 2 else "o3", "bad_model": "o3" if i % 2 else "claude-x"} for i in range(40)])
    text = a.report(tmp_path, "j")
    assert "picks the longer story: people 0.50" in text and "judge 1.00" in text and "40 pairs" in text


def test_compare_judges(tmp_path):
    for m, good in (("judge", 1.0), ("simple", 0.0), ("rubric", 0.5)):
        write_jsonl(tmp_path / f"arena_{m}_j.jsonl", [{"id": i, "group": str(i), "right": good, "longer": 1.0, "log_length": 0.1 if i < 5 else 0.9} for i in range(10)])
    text = a.compare_judges(tmp_path, "j")
    assert "judge minus simple: +1.00" in text and "lengths within 1.25, 5 pairs" in text and "no choice 1.00" in text


def test_strengths_take_length_out():
    """Model x writes long and wins only because of it; model y is truly better at equal length."""
    rng = np.random.default_rng(1)
    true, rows = {"x": 0.0, "y": 1.5, "z": 0.0}, []
    for _ in range(3000):
        m, n = rng.choice(list(true), 2, replace=False)
        length = rng.normal(1.0 * ((m == "x") - (n == "x")), 0.5)
        rows.append((m, n, length, float(true[m] - true[n] + 2 * length + rng.logistic() > 0)))
    w = a.strengths(rows)
    assert w["y"] - w["x"] > 1 and abs(w["x"] - w["z"]) < 0.4
    no_length = a.strengths([(m, n, 0.0, v) for m, n, _, v in rows])
    assert no_length["x"] > no_length["z"] + 1
