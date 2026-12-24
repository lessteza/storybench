"""Free looks after E36 (exploration): how robust, how many judgments are needed, Google's place.

    python scripts/current_looks.py CLONE_OF_LECHMAZUR_WRITING [JUDGE]
"""

import random
import sys
from pathlib import Path

import numpy as np

from storybench.config import DATA
from storybench.runs import read_jsonl
from storybench.validate import arena, current as c

if __name__ == "__main__":
    root, judge = Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else "claude-sonnet-5.5-cli"
    rows = [r for r in read_jsonl(DATA / "validation" / "current" / f"current_{judge}.jsonl") if r["right"] is not None]
    score, table = arena.board(DATA / "external" / "arena-board", c.DATE), c.their_table(root)
    raw = {r["model_name"]: r["rating"] for r in __import__("pyarrow.parquet").parquet.read_table(
        DATA / "external" / "arena-board" / "text-latest.parquet", filters=[("category", "=", "creative_writing")]).to_pylist()}
    names = sorted({m for r in rows for m in (r["a"], r["b"])})
    fit = lambda rs: arena.strengths([(r["a"], r["b"], r["log_length"], r["right"]) for r in rs])  # noqa: E731
    w = fit(rows)
    people = {m: score[c.STORIES[m][1]] for m in names}
    r = lambda ms, v=w, p=people: c.r_of([v[m] for m in ms], [p[m] for m in ms])  # noqa: E731
    print(f"all {r(names):.2f}; against scores not corrected for length {r(names, p={m: raw[c.STORIES[m][1]] for m in names}):.2f}")
    print("leaving one model out: {:.2f} to {:.2f}".format(*(f(r([m for m in names if m != x]) for x in names) for f in (min, max))))
    print(f"without Google {r([m for m in names if not m.startswith('gem')]):.2f}; without Claude (the judge's maker) {r([m for m in names if not m.startswith('claude')]):.2f}")
    top = sorted(names, key=people.get)[-12:]
    print(f"only the 12 models people score highest {r(top):.2f}")
    rng = random.Random(0)
    for n in (100, 200, 350):
        ds = [fit(rng.sample(rows, n)) for _ in range(200)]
        a, b = ([c.r_of([d.get(m, 0) for m in names], [v[m] for m in names]) for d in ds] for v in (people, {m: table[c.STORIES[m][0]] for m in names}))
        print(f"{n} judgments: with people {np.mean(a):.2f}, with their ranking {np.mean(b):.2f}")
    for near, label in ((True, "Google's story meets another maker's: judge picks Google"),):
        rs = [x for x in rows if x["a"].startswith("gemini") != x["b"].startswith("gemini")]
        got = [x["right"] if x["a"].startswith("gemini") else 1 - x["right"] for x in rs]
        higher = [people[x["a"]] > people[x["b"]] if x["a"].startswith("gemini") else people[x["b"]] > people[x["a"]] for x in rs]
        print(f"{label} {np.mean(got):.2f} of {len(rs)}; people score the Google model higher in {np.mean(higher):.2f}")
