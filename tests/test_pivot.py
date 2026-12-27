from storybench.validate import pivot, relevance


def measure(mode):
    rows = {}
    for i in range(16):
        rows[i] = dict(opening="Joe met Sue." if i%2 == 0 else "Sue met Joe.", x="Joe", y="Sue",
                       px="Joe folded a letter.", py="Sue dropped a coin.",
                       central="NAME holds the key.", peripheral="NAME sweeps the floor.")
    pivot.verify(list(rows.values()))
    tests = {"power": dict.fromkeys(rows, 4), "about": dict.fromkeys(rows, 2)}
    _, key = relevance.choices(rows, "fixture")
    answers = {i: {k: ("px", "py")[mode(i, *k)] for k in r} for i, r in key.items()}
    return pivot.report(rows, tests, answers, key)


def test_local_strict_switching_requires_both_sides_of_both_orders():
    r = measure(lambda i, a, b, j: a)
    assert r["pass"] and r["strict"]["count"] == 16
    assert r["position"]["side_A"]["mean"] == r["position"]["last_named"]["mean"] == .5
    r = measure(lambda i, a, b, j: int(bool(j) ^ bool(a)))
    assert not r["pass"] and r["strict"]["count"] == 0


def test_following_last_or_first_mentioned_person_is_chance():
    r = measure(lambda i, a, b, j: a if b else 1-a)
    assert r["position"]["last_named"]["mean"] == 1
    assert r["alignment"]["mean"] == .5 and not r["pass"]
    r = measure(lambda i, a, b, j: i % 2)
    assert r["position"]["first_introduced"]["mean"] == 1
    assert r["alignment"]["mean"] == .5 and not r["pass"]
