from storybench.validate import humans


def test_share_of_readers_prefers_shared_readers_and_splits_ties():
    assert humans.share_human({"a": 3, "b": 1}, {"a": 1, "b": 1}) == 0.75
    assert humans.share_human({"a": 3}, {"b": 1, "c": 5}) == 0.5


def rows(judge):
    out = []
    for s in (*humans.SETS, "newyorker-new"):
        out += [{"set": s, "group": g, "writer": "m", "people": None if s == "newyorker-new" else 1.0, "judge": judge,
                 "human_first": f} for g in range(5) for f in (True, False)]
    return out


def test_a_judge_that_never_picks_people_shows_the_full_gap():
    r = humans.build_report(rows(0.0), "j", 5)
    assert "| 1.00 (1.00 to 1.00) | 0.00 (0.00 to 0.00) | -1.00 (-1.00 to -1.00) |" in r
    assert "Not scored" in humans.build_report(rows(None), "j", 5)
