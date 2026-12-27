"""E67. A constant preference must not pass the context reversal check."""

from collections import Counter

import pytest

from storybench.validate import relevance as r, relevance_report


def example():
    return dict(opening="May saw Ava and Jo arrive.", x="Ava", y="Jo",
                px="Ava hid a receipt.", py="Jo pocketed a needle.",
                central="NAME has the only key.", peripheral="NAME tunes the piano.")


def test_controls_retain_the_very_same_words_and_choices():
    row = example()
    setups = r.contexts(row)
    assert len(set(setups.values())) == 4
    assert all(Counter(x.split()) == Counter(setups[0, 0].split()) for x in setups.values())
    tasks, keys = r.choices({0: row}, "one")
    for i, j in r.CONTEXTS:
        a, b = (tasks[0][i, j, k] for k in (0, 1))
        assert a["A"] == b["B"] == row[keys[0][i, j, 0]["A"]]
        assert a["opening"] == b["opening"] == setups[i, j]
        assert set(a) == {"opening", "A", "B"}
    with pytest.raises(ValueError):
        r.contexts(row | {"peripheral": "NAME greets Ava."})


def test_compact_scene_unpacks_without_rewriting():
    text = " quietly checked the pockets of the old coat on the hook by the open front door."
    compact = dict(opening="Here Ava and Jo arrived.", x="Ava"+text, y="Jo"+text)
    scene = r.Scene.model_validate(compact)
    assert (scene.x, scene.y, scene.px, scene.py) == ("Ava", "Jo", compact["x"], compact["y"])
    with pytest.raises(ValueError):
        r.Scene.model_validate(compact | {"x": "Jo"+text})
    with pytest.raises(ValueError):
        r.Scene.model_validate(compact | {"x": "Ava"})


def test_all_six_checks_hide_the_answer():
    row = example()
    for about in (False, True):
        tasks, key = r.check_items({0: row}, about)
        assert len(tasks[0]) == (2 if about else 4)
        for k, t in tasks[0].items():
            assert t[key[0][k]] == row["xy"[k[0]]]
            assert set(t) == {"A", "B", "story"}
            if about:
                assert "key" not in str(t)


@pytest.mark.parametrize("switch", (False, True))
def test_preference_for_one_character_is_chance(switch):
    rows = {i: example() for i in range(32)}
    tests = {"power": dict.fromkeys(rows, 4), "about": dict.fromkeys(rows, 2)}
    picks = {m: {i: {(a, b, j): "py" if switch and a else "px"
                     for a, b in r.CONTEXTS for j in (0, 1)} for i in rows} for m in r.MODELS}
    result = relevance_report.score(rows, tests, picks)
    assert result["pass"] is switch
    assert result["alignment"]["mean"] == (1 if switch else .5)
    assert result["first_character"]["shift"]["mean"] == int(switch)
    assert result["strict"]["count"] == int(switch)*32
