import random
from collections import Counter

from storybench.validate import current, table as t


def test_triplets_use_other_makers_and_are_even():
    models = sorted(current.STORIES)
    assert t.maker("gemma-4-31b-it-reasoning") == t.maker("gemini-4-argon-high") == "google"
    assert t.maker("qwen3.8-27b") == "qwen" and t.maker("mistral-5-flash-high") == t.maker("mistral-large-4-high")
    got = t.triplets(models, 7)
    assert len(got) == t.TRIPLETS and got == t.triplets(models, 7)
    used = Counter(m for _, a, b in got for m in (a, b))
    assert set(used) == set(models) and max(used.values()) - min(used.values()) <= 2
    assert all(t.maker(r) not in (t.maker(a), t.maker(b)) for r, a, b in got)


def test_reliability_tells_signal_from_noise():
    rng = random.Random(1)
    signal = [(f"m{i}", k, i / 10 + rng.gauss(0, 0.3)) for i in range(20) for k in range(40)]
    noise = [(f"m{i}", k, rng.random()) for i in range(20) for k in range(40)]
    assert t.reliability(signal) > 0.95 and t.reliability(noise) < 0.6


def test_partial_removes_a_shared_cause():
    rng = random.Random(2)
    z = [rng.gauss(0, 1) for _ in range(500)]
    x, y = ([v + rng.gauss(0, 0.5) for v in z] for _ in range(2))
    assert current.r_of(x, y) > 0.7 and abs(t.partial(x, y, z)) < 0.15


def test_fresh_briefs_do_not_repeat(tmp_path):
    for k in range(400):
        f = tmp_path / "stories_wc" / "m" / f"story_wc_{k}.txt"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("x")
    old, new = t.pick_briefs(tmp_path, ["m"]), t.pick_briefs(tmp_path, ["m"], start=t.BRIEFS)
    assert len(old) == len(new) == t.BRIEFS and not set(old) & set(new)


def test_third():
    strong, weak = t.third({f"m{i}": i for i in range(23)})
    assert len(strong) == len(weak) == 7 and "m22" in strong and "m0" in weak
