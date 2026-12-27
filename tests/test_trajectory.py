"""E51–53. No downloads or inference."""

import json
from datetime import datetime, timedelta

import pytest

from storybench.validate import trajectory as run
from storybench.validate import trajectory_packets as packets
from storybench.validate import trajectory_report as score
from storybench.validate import trajectory_votes as votes


def test_blinding_including_the_rotated_control():
    cards = {i: {k: {"choice": f"{i}/{k}", "pivot": 2} for k in ("source", "match", "foil", "independent")}
             for i in range(16)}
    mixed = run.comparisons(cards, public=False)
    for bit in (0, 1):
        rows = {i: v for i, v in mixed.items() if i % 2 == bit}
        groups = list(packets.packets("long_pairs_" + str(bit), rows, 8))
        assert len(groups) == 4
        for batch in groups:
            seen = set()
            for family, arm, pair in batch.values():
                assert all(set(card) == {"choice"} for card in pair)
                ids = {int(card["choice"].split("/")[0]) for card in pair}
                assert ids == ({family, (family + 1) % 16} if arm == "other" else {family})
                assert not ids & seen
                seen.update(ids)


def test_one_story_per_context_and_replay():
    rows = {i: {k: [f"{k}{i}"] for k in "abcd"} for i in range(64)}
    groups = list(packets.packets("public_cards", rows, 8))
    assert groups == list(packets.packets("public_cards", rows, 8))
    assert len(groups) == 32
    assert all(len({item[0] for item in g.values()}) == 8 for g in groups)
    assert {(i, k) for g in groups for i, k, _ in g.values()} == {(i, k) for i in rows for k in rows[i]}


def test_decoding_requires_all_ids_once_and_valid_cause():
    row = {"p_goal": 76, "p_hurdle": 100, "goal_state": "O", "hurdle_state": "Y", "cause": 1}
    items = {"a": {"passages": ["1", "2"]}}
    good = json.dumps({"a": row})
    assert packets.decode(good, items, run.Progress, run.check_position)["a"] == row
    for bad in ("{}", good[:-1] + "," + good[1:], json.dumps({"a": {**row, "cause": 2}}),
                json.dumps({"a": {**row, "p_goal": 101}}), json.dumps({"a": {**row, "p_goal": True}})):
        with pytest.raises(ValueError):
            packets.decode(bad, items, run.Progress, run.check_position)


async def test_report_cannot_contact_backend_for_missing_packets(tmp_path):
    study = packets.Study(live=False, root=tmp_path)
    assert study.client is None
    with pytest.raises(FileNotFoundError):
        await study.batch("x", {0: {"a": ["opening"]}}, run.CARD, run.Card)
    assert not list(tmp_path.iterdir())


def test_prefixes_do_not_disclose_writer_questions_or_outcomes():
    story = {k: k for k in packets.PathStory.model_fields}
    arms = run.branches(story)
    assert len(arms) == 11
    assert arms["s2"] == ["opening", "preparation"]
    assert arms["r2"] == ["opening", "success"]
    assert arms["s5"] == ["opening", "preparation", "action", "success", "ending"]
    assert arms["r5"] == ["opening", "success", "action", "preparation", "ending"]
    for k in ("failure", "luck", "surprise"):
        assert arms[k] == arms["s3"] + [k]
    assert all("goal" not in seq and "hurdle" not in seq for seq in arms.values())


def test_transition_locks_desire_uses_previous_uncertainty_and_demands_support():
    opening = {"p_goal": 50, "desire": 80}
    a = {"p_goal": 75, "cause": 1}
    b = {"p_goal": 25, "cause": 2}
    assert score.movement(opening, [a, b]) == 50_000_000
    assert score.movement(opening, [a, b], raw=True) == 75
    assert score.transition(80, a, {**b, "cause": 0}) == 0
    assert score.transition(80, a, {**b, "cause": 0}, raw=True) == 50
    assert score.transition(0, a, b) == 0


def test_misses_count_and_controls_are_separate_requirements():
    initial = {i: {"s": {"p_goal": 50, "desire": 90}} for i in range(16)}
    aligned = {i: {"s": {"goal": True, "hurdle": i < 12}} for i in initial}
    neutral = {"p_goal": 50, "p_hurdle": 50, "cause": 0}
    hit = {"p_goal": 75, "p_hurdle": 100, "cause": 2, "goal_state": "O", "hurdle_state": "Y"}
    miss = {**hit, "p_goal": 20, "p_hurdle": 0, "hurdle_state": "N"}
    rows = {i: {**dict.fromkeys(["s2", "s3", "r2", "r3", "r4", "r5", "surprise"], neutral),
                "s4": hit, "failure": miss, "luck": {**hit, "cause": 0},
                "s5": {**neutral, "goal_state": "N" if i % 2 else "Y"}} for i in initial}
    result = score.path_score(initial, rows, aligned)
    assert result["pass"] and result["criteria"]["joint"]["count"] == 12
    assert result["criteria"]["raw_luck"]["count"] == 0
    for i in range(5):
        rows[i]["luck"] = hit
    assert not score.path_score(initial, rows, aligned)["pass"]


def test_foil_and_placebo_caps_are_binding():
    yes = dict.fromkeys(score.ELEMENTS, True)
    no = {**yes, "motive": False}
    story = {"paragraphs": ["test"], "pivot": 1}
    plots = {i: dict.fromkeys(["source", "match", "foil", "independent"], story) for i in range(16)}
    pairs = {i: {"match": yes, "foil": no, "independent": yes, "other": no} for i in plots}
    assert score.plot_score(plots, plots, pairs)["pass"]
    for i in range(3):
        pairs[i]["foil"] = yes
    result = score.plot_score(plots, plots, pairs)
    assert not result["pass"] and result["complete"]["count"] == 13
    pairs[0]["foil"] = no
    pairs[0]["other"] = pairs[1]["other"] = yes
    assert not score.plot_score(plots, plots, pairs)["pass"]


def test_panel_blind_to_preference_order_time_filter_and_overlap():
    t = datetime(2026, 12, 1)
    def row(a, b, prompt="fresh", gap=900):
        return {"prompt": prompt, "chosen_story": (a + " ") * 200, "chosen_timestamp": t,
                "rejected_story": (b + " ") * 200, "rejected_timestamp": t + timedelta(seconds=gap)}
    excluded = [row("x", "y", " Old prompt ")]
    rows = [row("a", "b"), row("c", "d", gap=901), row("e", "f", "old    PROMPT")]
    panel = votes.select(rows, excluded, n=1)[0]
    assert panel["row"] == 0
    assert panel == votes.select([row("b", "a"), *rows[1:]], excluded, n=1)[0]
    with pytest.raises(ValueError):
        votes.select([row("X", "b"), *rows[1:]], excluded, n=1)
    with pytest.raises(ValueError):
        votes.select([row("a", "b", gap=901), *rows[1:]], excluded, n=1)


def test_segmentation_preserves_order_and_has_fallback():
    for sep in (" ", ". ", "\n"):
        text = sep.join(f"word{i}" for i in range(197))
        parts = votes.segments(text)
        assert len(parts) == 5 and min(len(s.split()) for s in parts) >= 39
        assert " ".join(parts).split() == text.split()


def test_ties_and_direction_in_reader_checks():
    preds = {str(i): {"strict": 0, "movement": 1, "length": -1} for i in range(64)}
    targets = {i: {"votes": 10 if i < 47 else -1, "earlier": -60} for i in range(64)}
    result = score.reader_score(preds, targets)
    assert result["movement"]["pass"]
    assert not result["strict"]["pass"]
    assert result["strict"]["ties"] == 64 and result["strict"]["mean"] == .5
    assert result["movement"]["vs_length"]["mean"] == (47-17)/64
    for i in range(17):
        preds[str(i)]["movement"] = 0
    assert not score.reader_score(preds, targets)["movement"]["pass"]
