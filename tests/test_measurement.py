import json
import random

import pytest

from storybench import runs
from storybench.checks import count_sentences, run_checks
from storybench.config import Prompt, load_prompts
from storybench.metrics import bt
from storybench.metrics.stats import clustered_ci, paired_diff_ci
from storybench.validate.sabotage import KINDS, build_report, sabotage


def test_clustered_interval_is_wider_than_treating_judgments_as_independent():
    rng = random.Random(1)
    items = []
    for pair in range(100):
        right = rng.random() < 0.7
        items += [(pair, right), (pair, right)]  # both orders always agree
    m, lo, hi = clustered_ci(items)
    _, lo2, hi2 = clustered_ci((i, v) for i, (_, v) in enumerate(items))
    assert lo < m < hi
    assert (hi - lo) > 1.25 * (hi2 - lo2)


def test_paired_diff():
    d, lo, hi, k = paired_diff_ci({1: 1, 2: 1, 3: 1}, {1: 0, 2: 0, 9: 1})
    assert (d, lo, hi, k) == (1, 1, 1, 2)


def _rows(p_win, prompts=8, samples=2, judges=("j1", "j2")):
    rng = random.Random(0)
    out = []
    for p in range(prompts):
        for s in range(samples):
            for j in judges:
                for a, b in (("x", "y"), ("y", "x")):
                    win = "x" if rng.random() < p_win else "y"
                    out.append({"prompt_id": f"p{p}", "judge": j, "story_a": f"{a}__p{p}__s{s:02d}",
                                "story_b": f"{b}__p{p}__s{s:02d}", "writer_a": a, "writer_b": b, "winner_writer": win})
    return out


def test_hierarchical_bootstrap_separates_only_real_gaps():
    clear, close = bt.hierarchical(_rows(0.95), n=100), bt.hierarchical(_rows(0.5), n=100)
    assert clear["beats"][("x", "y")] > 0.99 and clear["rank"]["x"] == (1, 1)
    assert 0.02 < close["beats"][("x", "y")] < 0.98
    assert bt.hierarchical([]) == {"ci": {}, "rank": {}, "beats": {}}


def test_constraint_checks():
    pilot = load_prompts("pilot")
    lipogram, single = pilot["con-lipogram-e"], pilot["con-one-sentence"]
    assert run_checks(lipogram, "Storm", "A dark sky. Rain falls on my roof.")[0]["ok"]
    assert not run_checks(lipogram, "The Storm", "A dark sky.")[0]["ok"]  # the title counts too
    assert not run_checks(lipogram, "Storm", "A small café.")[0]["ok"]
    assert run_checks(single, "T", "He asked Mr. Hale, who only waited... and then, at last, sat down.")[0]["ok"]
    assert not run_checks(single, "T", "He sat. She stood.")[0]["ok"]
    with pytest.raises(ValueError):
        run_checks(Prompt(id="p", category="c", text="t", checks=[{"type": "nope"}]), "", "")


def test_count_sentences():
    assert count_sentences('She said "Go!" He left. Why?') == 3
    assert count_sentences("") == 0 and count_sentences("no full stop") == 1


def test_sabotage_kinds():
    paras, donor = [f"p{i}" for i in range(9)], [f"d{i}" for i in range(9)]
    out = {k: sabotage(paras, donor, k, random.Random(0)) for k in KINDS}
    assert sorted(out["shuffle"]) == paras and out["shuffle"] != paras
    assert out["swap"] == paras[:6] + donor[6:] and out["cut"] == paras[:6]
    rows = [{"story": i, "kind": k, "method": "v2", "verdict": "A", "intact_won": True} for i in range(3) for k in KINDS]
    assert "| v2 | 1.000 (1.00-1.00)" in build_report(rows, "j", ("v2",))


@pytest.fixture
def run(tmp_path, monkeypatch):
    monkeypatch.setattr(runs, "DATA", tmp_path)
    stories = [{"story_id": f"{w}__flash__{p}__s00", "writer": w, "family": w, "prompt_id": p, "sample_idx": 0,
                "track": "flash", "status": "ok", "title": f"T {w}", "words": 5,
                "text": f"Text {w}.\n\n</script><b>bold</b>"} for w in ("w1", "w2", "w3") for p in ("open-door", "comic-ghost")]
    d = runs.run_dir("t")
    runs.write_jsonl(d / "stories.jsonl", stories)
    return d


def test_vote_page_is_blind_and_report_scores_it(run):
    from storybench.viewer import build_vote_page, build_viewer, human_report
    path, k = build_vote_page("t", "pilot", 6)
    page, key = path.read_text(), json.loads((run / "vote_key.json").read_text())
    assert k == 6 and "w1__" not in page and page.count("</script>") == 2  # no ids; story text cannot break out
    # one rater always prefers w1, and the judge agrees with them every time
    votes, judged = {}, []
    for pid, p in key["pairs"].items():
        side = "A" if p["writer_a"] == "w1" else "B" if p["writer_b"] == "w1" else "tie"
        votes[pid] = {"better": side, "surprise": "tie", "idea": "tie"}
        judged.append({"judge": "j", "story_a": p["story_a"], "story_b": p["story_b"], "verdict": side if side != "tie" else "A"})
    runs.write_jsonl(run / "judgments.jsonl", judged)
    f = run / "v.json"
    f.write_text(json.dumps({"kit": key["kit"], "rater": "r", "votes": votes}))
    text = human_report("t", [f])
    assert "| w1 | 1.00" in text and "j agrees with people: 1.00" in text
    with pytest.raises(ValueError):
        human_report("t", [f, f])
    f.write_text(json.dumps({"kit": "other", "rater": "r", "votes": {}}))
    with pytest.raises(ValueError):
        human_report("t", [f])
    assert "&lt;/script&gt;" in build_viewer("t", "pilot").read_text()


def test_report_builds_with_ranks_and_constraints(run):
    from storybench import report
    rows = [{**r, "judge_family": "f", "verdict": "A" if r["winner_writer"] == r["writer_a"] else "B", "words_a": 5,
             "words_b": 6, "family_a": "x", "family_b": "y"} for r in _rows(0.9)]
    runs.write_jsonl(run / "judgments.jsonl", rows)
    text = report.build("t", load_prompts("pilot"))
    assert "rank (90%)" in text and "All neighbouring writers are separated" in text


def test_plothole_pairs_match_twins_once_and_skip_strangers():
    from storybench.validate.pairsets import match_plotholes
    tail = " ".join(f"word{i}" for i in range(200))
    other = " ".join(f"other{i}" for i in range(200))
    rows = [{"story": f"<p>They would meet at sunset.</p><p>{tail}</p>", "cont_error": 1.0, "cont_error_expl": "x"},
            {"story": f"<p>They would meet at noon.</p><p>{tail}</p>", "cont_error": 1.0, "cont_error_expl": "y"},
            {"story": f"<p>{other}</p>", "cont_error": 1.0, "cont_error_expl": "z"},
            {"story": f"<p>They would meet at dawn.</p><p>{tail}</p>", "cont_error": 0.0, "cont_error_expl": ""}]
    pairs = match_plotholes(rows)
    assert len(pairs) == 1 and pairs[0]["right"].startswith("They would meet at dawn.\n\nword0")
    assert "sunset" in pairs[0]["wrong"]


def test_pairset_report_scores_orders_and_length_baseline():
    from storybench.validate.pairsets import build_report
    rows = [{"pair": p, "group": p // 2, "method": m, "right_first": f, "verdict": "A", "correct": m == "v2",
             "words_right": 200, "words_wrong": 100, "note": "", "rationale": ""}
            for p in range(4) for m in ("v2", "generic") for f in (True, False)]
    text = build_report(rows, "wpb", "j", ("v2", "generic"))
    assert "longer story scores 1.000" in text and "| v2 | 1.000" in text and "| generic | 0.000" in text
    assert "v2 minus generic: +1.000" in text


def test_convergent_report_handles_agreement_and_constant_scores():
    from storybench.validate.convergent import build_report
    rows = [{"prompt_id": i // 2, "label": i % 5 + 1, "reinterpretation": i % 5 + 1, "verified": i % 5, "surprise": 3,
             "engagement": 2, "coherence": 4, "words": i} for i in range(40)]
    text = build_report(rows)
    assert "| verified | +1.00" in text and "| surprise | +nan" in text and "| 4-5 | 16 |" in text


def test_verify_many_counts_only_valid_lines_in_reading_order():
    import asyncio
    import json
    from types import SimpleNamespace
    from storybench.validate.reinterp_check import verify_many
    text = "He smiled at the old locked door again. The rain fell all night on the roof. She had been dead for years by then."
    door, late = "He smiled at the old locked door again.", "She had been dead for years by then."
    checks = [{"line": 1, "turn": late, "valid": True}, {"line": 2, "turn": door, "valid": "true"},
              {"line": 9, "turn": late, "valid": True}]
    calls = []

    class Fake:
        async def complete(self, req):
            calls.append(req)
            return SimpleNamespace(text=json.dumps({"checks": checks}))
    from storybench.config import load_registry
    model = load_registry()["claude-haiku-5.5-cli"]
    out = asyncio.run(verify_many(Fake(), model, text, [door, late, "A line that is not in the story at all."]))
    assert out["accepted"] == 1 and out["claimed"] == 2
    assert asyncio.run(verify_many(Fake(), model, text, []))["accepted"] == 0 and len(calls) == 1


def test_endings_scores_compare_only_within_one_opening():
    from storybench.validate.endings import rho
    rows = [{"story_id": f"{p}-{i}", "prompt_id": p, "s": i + 10 * p, "h": i - 5 * p} for p in range(6) for i in range(3)]
    assert rho(rows, "s", "h", n=20)[0] == 1.0


def test_continuity_counts_only_contradictions_quoted_from_both_sides():
    import json
    from storybench.stages.continuity import score
    story = "They agreed to meet an hour before sunset. She waited by the oak. Why did you not come at dawn, she asked."
    a, b = "They agreed to meet an hour before sunset.", "Why did you not come at dawn, she asked."
    real = {"first": a, "second": b, "severity": 4}
    out = score(json.dumps({"errors": [real, {**real, "second": "He never owned a boat in his life.", "severity": 5},
                                       {**real, "second": a, "severity": 5}]}), story)
    assert out["severity"] == 4 and len(out["errors"]) == 1
    assert score('{"errors": []}', story)["severity"] == 0


def test_endings_report_refuses_to_score_an_unfinished_run():
    from storybench.validate.endings import build_report
    text = build_report([{"story_id": str(i), "error": "UsageLimitError: hit your limit"} for i in range(5)])
    assert text.startswith("# UNFINISHED: 0 of 5") and "|" not in text


def _judge_items():
    """Three pairs per set; the right story is the longer one only in the first pair."""
    items = []
    for suite in ("people_human", "plotholes", "wording"):
        for k in range(3):
            for first in (True, False):
                items.append({"id": f"{suite}{k}{first}", "suite": suite, "pair": k, "group": k, "kind": None,
                              "right_first": first, "answer": "A" if first else "B", "task": "better",
                              "words_right": 20 if k == 0 else 10, "words_wrong": 10 if k == 0 else 20})
    return items


def test_judge_card_scores_a_perfect_a_stubborn_and_a_length_judge():
    from storybench.judgetest import make_card
    items = _judge_items()
    perfect = make_card("perfect", items, {i["id"]: i["answer"] for i in items})
    assert perfect["suites"]["people_human"]["score"][0] == 1.0 and perfect["suites"]["plotholes"]["verdict"] == "yes"
    first = make_card("first", items, {i["id"]: "A" for i in items})
    assert first["suites"]["plotholes"]["score"] == [0.5, 0.5, 0.5]
    assert first["habits"]["picks_story_a"] == 1.0 and first["habits"]["same_answer_in_both_orders"] == 0.0
    longer = make_card("longer", items, {i["id"]: i["answer"] if i["words_right"] > i["words_wrong"] else
                                         "AB"[i["answer"] == "A"] for i in items})
    s = longer["suites"]["people_human"]
    assert s["score"][0] == s["longer_story_rule"] and s["lead_over_longer"] == [0, 0, 0] and s["verdict"] != "yes"


def test_judge_card_hides_unfinished_sets_and_rejects_foreign_answers():
    import pytest
    from storybench.judgetest import card_markdown, compare, make_card
    items = _judge_items()
    card = make_card("half", items, {i["id"]: i["answer"] for i in items if i["suite"] != "plotholes" or i["pair"] == 0})
    assert "score" not in card["suites"]["plotholes"] and "unfinished: 2 of 6" in card_markdown(card)
    with pytest.raises(ValueError, match="do not belong"):
        make_card("x", items, {"nope": "A"})
    other = make_card("other", [i for i in items if i["pair"] != 2], {i["id"]: "A" for i in items if i["pair"] != 2})
    with pytest.raises(ValueError, match="different test sets"):
        compare([card, other])


def test_judge_template_leaves_braces_in_stories_alone(tmp_path):
    import pytest
    from storybench.judgetest import fill, read_answers
    assert fill("{prompt}|{a}|{b}", "p", "has {b} inside", "B{x}") == "p|has {b} inside|B{x}"
    with pytest.raises(ValueError):
        fill("only {a}", "p", "a", "b")
    f = tmp_path / "a.jsonl"
    f.write_text('{"id": "1", "winner": "b"}\n{"id": "2", "winner": "TIE"}\n{"id": "3", "winner": "neither"}\n')
    assert read_answers(f) == {"1": "B", "2": "tie"}


def test_hole_page_hides_the_answer_and_scores_votes(tmp_path):
    from storybench.viewer import build_hole_page, hole_report
    pairs = [{"right": f"sound tale {k} " + "x " * k, "wrong": f"flawed tale {k}", "note": f"SECRET {k}"} for k in range(6)]
    path, n = build_hole_page(4, d=tmp_path, pairs=pairs)
    page, key = path.read_text(), json.loads((tmp_path / "vote_key.json").read_text())
    assert n == 4 and "SECRET" not in page and "sound\":" not in page
    assert sorted(k["sound"] for k in key["pairs"].values()) == ["A", "A", "B", "B"]
    assert {k["pair"] for k in key["pairs"].values()} == {0, 1, 2, 3}
    votes = tmp_path / "v.json"
    votes.write_text(json.dumps({"kit": key["kit"], "rater": "r", "votes": {
        p: {"better": k["sound"]} for p, k in key["pairs"].items()}}))
    judged = [{"method": "v2", "pair": k, "correct": k == 5} for k in range(6)]
    text = hole_report([votes], tmp_path, judged)
    assert "| People | 1.00" in text and "| Judge, v2 | 0.00" in text


def test_continuity_report_compares_writers():
    from storybench.stages.continuity import report
    rows = [{"checker": "c", "writer": w, "prompt_id": p, "severity": s, "words": 100, "parsed": True}
            for w, s in (("good", 0.0), ("bad", 4.0)) for p in ("a", "b")]
    text = "\n".join(report([*rows, {"checker": "c", "writer": "good", "prompt_id": "c", "words": 9, "error": "x"}]))
    assert "| good | 0.00 (0.00-0.00) | 0.00" in text and "| bad | 4.00 (4.00-4.00) | 1.00" in text and "1 of 5 checks failed" in text


def test_whole_story_report_pairs_human_with_ai():
    from storybench.validate.whole_stories import build_report
    rows = [{"pair": p, "who": w, "words": 100, "accepted": a, "claimed": 3} for p in range(5) for w, a in (("human", 2.0), ("ai", 1.0))]
    assert "+1.00 (+1.00 to +1.00), 5 pairs" in build_report(rows, "own")
    assert build_report([{"pair": 0, "who": "ai", "error": "limit"}], "own").startswith("# UNFINISHED")


def test_closeness_report_scores_the_judge_and_the_dumb_rules():
    from storybench.validate.closeness import _item, _light, build_report, request, sameness
    from storybench.config import load_registry
    item = _item("retold", 1, "the red key opened the old door", "a crimson latch gave way", "the red key opened the shop {a}", False)
    assert item["answer"] == "B" and _light(item)["rules"]["words"] == 0.0 and "ref" not in _light(item)
    rows = [{**_light(_item("retold", k, "one two", "one two", "six", True)), "verdict": "A" if k else "B"} for k in range(4)]
    rows += [{**_light({"suite": "people", "group": k, "ref": "x", "a": "x", "b": "y", "answer": "A", "other": o}), "verdict": "A"}
             for k, o in ((1, "A"), (1, "A"), (2, "B"), (2, "B"))]
    text = build_report(rows, "j")
    assert "| Same plot over same prose (AI reference) | 0.75" in text
    assert "| People's choice, where both raters agree | 1.00" in text and "| People's choice, each rater | 0.75" in text
    assert "agree with each other on 0.50 of the 2" in text
    assert build_report([{**r, "verdict": None, "error": "limit"} for r in rows], "j").startswith("# UNFINISHED")
    t = [{"prompt": p, "writers": ["x", "y", None], "verdict": "A"} for p in "pq"]
    assert [(w, a[0]) for w, a, _ in sameness(t)] == [("human", 0.0), ("y", 1.0)]
    judge = load_registry()["claude-sonnet-5.5-cli"]
    assert "opened the shop {a}" in json.dumps(request(judge, item))
