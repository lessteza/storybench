from collections import Counter

from storybench.validate import current as c


def test_story_text_is_cleaned(tmp_path):
    d = tmp_path / "stories_wc" / "m"
    d.mkdir(parents=True)
    (d / "story_wc_3.txt").write_text("<story>\nIt rained. [2] She left. [4]\n\nThe door [sic] stayed open. [9]\n</story>")
    assert c.story(tmp_path, "m", 3) == "It rained. She left.\n\nThe door [sic] stayed open."
    assert c.story(tmp_path, "m", 4) is None


def test_table_is_read(tmp_path):
    (tmp_path / "README.md").write_text("| 1 | **Model A (high)** | 4.5 | 97% | 4.4 to 4.6 |\n| 2 | Model B‡ | -0.2 | 46% | x |\n")
    assert c.their_table(tmp_path) == {"Model A (high)": 4.5, "Model B": -0.2}


def test_pairs_are_even():
    pairs = c.draw([f"m{i}" for i in range(10)], 200)
    used = Counter(m for a, b, *_ in pairs for m in (a, b))
    assert max(used.values()) - min(used.values()) <= 2 and all(a != b for a, b, *_ in pairs)
    assert 0.4 < sum(p[3] for p in pairs) / 200 < 0.6
    assert len(Counter(frozenset(p[:2]) for p in pairs)) == 45
