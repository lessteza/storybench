from storybench.metrics import bt
from storybench.stages.controls import make_controls
from storybench.stages.judge import parse_winner, plan_pairs
from storybench.stages.read import chunk, verify_evidence
from storybench.runs import parse_json


def test_parse_winner():
    assert parse_winner("1. A\n2. B\nWINNER: B") == "B"
    assert parse_winner("**WINNER: A**") == "A"
    assert parse_winner("I like both") is None


def test_parse_json_lenient():
    assert parse_json('Sure! {"surprise": 4, "x": {"y": 1}} done') == {"surprise": 4, "x": {"y": 1}}
    assert parse_json("no json") is None


def test_chunk_balances():
    text = "\n\n".join(f"Paragraph {i} " + "word " * 20 for i in range(9))
    parts = chunk(text, 3)
    assert len(parts) == 3 and all(p.count("Paragraph") == 3 for p in parts)


def test_verify_evidence():
    earlier = "The lamp had been lit every night for forty years, she told him."
    assert verify_evidence("The lamp had been lit every night for forty years", earlier)
    assert not verify_evidence("The moon rose over the silent harbor that night", earlier)
    assert not verify_evidence("", earlier)


def test_bt_orders_players():
    outcomes = [("a", "b")] * 8 + [("b", "a")] * 2 + [("b", "c")] * 8 + [("c", "b")] * 2
    s = bt.fit(outcomes)
    assert s["a"] > s["b"] > s["c"]


def _story(w, p, k, n=6):
    text = "\n\n".join(f"{w} paragraph {i} of prompt {p}." for i in range(n))
    return {"story_id": f"{w}__{p}__s{k}", "writer": w, "family": w, "prompt_id": p,
            "sample_idx": k, "text": text, "title": "T", "words": len(text.split())}


def test_controls_and_pairs():
    stories = [_story(w, p, k) for w in ("x", "y", "z") for p in ("p1", "p2") for k in (0, 1)]
    ctl = make_controls(stories, per_prompt=2)
    assert {c["control"] for c in ctl} == {"shuffle", "swap"}
    for c in ctl:
        base = next(s for s in stories if s["story_id"] == c["story_id"].split("__ctl-")[0])
        assert c["text"] != base["text"]
    pairs = plan_pairs(stories)
    assert len(pairs) == 2 * 3 * 2 * 2  # prompts x writer pairs x samples x orders


def test_novelty_report_helpers():
    from storybench.stages.novelty import _same, _n_clusters
    rows = [{"prompt_id": "p", "story_id": str(i), "cluster": {"m": g}} for i, g in enumerate([0, 0, 1])]
    assert _same(rows[0], rows[1], "m") and not _same(rows[0], rows[2], "m")
    assert _n_clusters(rows, "m") == 2


def test_rubric_overall_and_faceoff_report():
    import json
    from storybench.validate.baselines import RUBRIC_NEGATIVE, RUBRIC_POSITIVE, rubric_overall
    from storybench.validate.faceoff import build_report
    d = {k: 8 for k in RUBRIC_POSITIVE} | {k: 2 for k in RUBRIC_NEGATIVE}
    assert rubric_overall(json.dumps(d)) == 8.0
    assert rubric_overall('{"Coherence": 5}') is None
    rows = [{"pair": 0, "method": "ours", "chosen_first": True, "correct": True},
            {"pair": 0, "method": "ours", "chosen_first": False, "correct": True},
            {"pair": 0, "method": "generic", "chosen_first": True, "correct": False},
            {"pair": 0, "method": "generic", "chosen_first": False, "correct": True},
            {"pair": 0, "method": "rubric", "correct": 0.5}]
    text = build_report(rows, "j", 1)
    assert "| ours | **1.000**" in text and "ours − generic: +0.500" in text
