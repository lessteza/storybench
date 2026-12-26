"""Free looks after E38 B: both sets of 40 briefs together, and whether the score adds to the judge in matching people."""

import random

import numpy as np

from storybench.config import DATA
from storybench.metrics.stats import clustered_ci
from storybench.runs import read_jsonl
from storybench.validate import arena, current as c, table as t

if __name__ == "__main__":
    out = DATA / "validation" / "current"
    w = t.own_strengths(out, "claude-sonnet-5.5-cli")
    board = arena.board(DATA / "external" / "arena-board", c.DATE)
    rows = [r for n in ("table_continuity", "table_continuity_fresh") for r in read_jsonl(out / f"{n}.jsonl") if r.get("parsed")]
    names = sorted(w, key=w.get, reverse=True)
    people = {m: board[c.STORIES[m][1]] for m in names}
    vec = lambda d, ms=names: [d[m] for m in ms]  # noqa: E731
    words = t.means([(r["model"], r["brief"], r["words"]) for r in rows])
    for label, f in (("mean severity", lambda r: r["severity"]), ("serious share", lambda r: float(r["severity"] >= 3))):
        items = [(r["model"], r["brief"], f(r)) for r in rows]
        s, rel = t.means(items), t.reliability(items)
        r = c.r_of(vec(s), vec(w))
        print(f"{label}, {len(rows)} stories: reliability {rel:.2f}, r judge {r:+.2f}, corrected {r / rel ** .5:+.2f}, people {c.r_of(vec(s), vec(people)):+.2f}, "
              f"judge held equal {t.partial(vec(s), vec(people), vec(w)):+.2f}, length {c.r_of(vec(s), vec(words)):+.2f}, judge with length held equal {t.partial(vec(s), vec(w), vec(words)):+.2f}")
        if label == "mean severity":
            rng, z, both = random.Random(0), lambda x: (np.array(x) - np.mean(x)) / np.std(x), []
            for _ in range(2000):
                ms = rng.choices(names, k=len(names))
                if len(set(ms)) > 3:
                    both.append(t.partial(vec(s, ms), vec(people, ms), vec(w, ms)))
            both.sort()
            print(f"  judge held equal, resampling models: {both[100]:+.2f} to {both[-100]:+.2f}; sum of both scores with people {c.r_of(z(vec(w)) - z(vec(s)), vec(people)):.2f}, judge alone {c.r_of(vec(w), vec(people)):.2f}")
            for m in names:
                print("  {}: {:.2f} ({:.2f}-{:.2f}), serious {:.3f}".format(m, *clustered_ci((k, v) for n, k, v in items if n == m), np.mean([r["severity"] >= 3 for r in rows if r["model"] == m])))
    s = t.means([(r["model"], r["brief"], r["severity"]) for r in rows])
    z = lambda x: (np.array(x) - np.mean(x)) / np.std(x)  # noqa: E731
    y, g = z(vec(people)), np.array([m.startswith("gem") for m in names])
    for label, cols in (("judge", [vec(w)]), ("judge and holds together", [vec(w), vec(s)])):
        x = np.column_stack([np.ones(len(names)), *map(z, cols)])
        beta = np.linalg.lstsq(x, y, rcond=None)[0]
        left = [float(y[i] - x[i] @ np.linalg.lstsq(np.delete(x, i, 0), np.delete(y, i), rcond=None)[0]) for i in range(len(names))]
        print(f"people from {label}: weights {np.round(beta[1:], 2)}, left-one-out r {c.r_of(y - np.array(left), y):.2f}, Google's four above prediction {np.mean(np.array(left)[g]):+.2f} sd")
    rng, gain = random.Random(1), []
    for _ in range(2000):
        ms = rng.choices(names, k=len(names))
        gain.append(c.r_of(z(vec(w, ms)) - z(vec(s, ms)), vec(people, ms)) - c.r_of(vec(w, ms), vec(people, ms)))
    gain.sort()
    print(f"gain in r from adding holds together with equal weight: {gain[100]:+.2f} to {gain[-100]:+.2f}")
