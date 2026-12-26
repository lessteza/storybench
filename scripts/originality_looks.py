"""Free looks at the originality result of E37 (exploration): do strong models converge, or does the judge call clear stories closer?

    python scripts/originality_looks.py CLONE_OF_LECHMAZUR_WRITING [JUDGE]
"""

import math
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np

from storybench.config import DATA
from storybench.runs import read_jsonl
from storybench.validate import arena, current as c, table as t

if __name__ == "__main__":
    root, judge = Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else "claude-sonnet-5.5-cli"
    out = DATA / "validation" / "current"
    judged = [r for r in read_jsonl(out / f"current_{judge}.jsonl") if r["right"] is not None]
    w = arena.strengths([(r["a"], r["b"], r["log_length"], r["right"]) for r in judged])
    names = sorted(w)
    vec = lambda d: [d.get(m, np.nan) for m in names]  # noqa: E731
    rows = [r for r in read_jsonl(out / "table_originality.jsonl") if r["verdict"]]
    sides = lambda rs: [(r[s], r["brief"], float(r["verdict"] == s.upper())) for r in rs for s in "ab"]  # noqa: E731
    close = t.means(sides(rows))
    order = sorted(names, key=w.get)
    third = len(names) // 3
    for label, group in (("weakest third", order[:third]), ("middle", order[third:-third]), ("strongest third", order[-third:])):
        rs = [r for r in rows if r["ref"] in group]
        m = t.means(sides(rs))
        stronger = np.mean([(r["verdict"] == "A") == (w[r["a"]] > w[r["b"]]) for r in rs])
        ok = [n for n in names if n in m]
        print(f"reference by the {label}: {len(rs)} questions, stronger candidate called closer {stronger:.2f}, r with strength {c.r_of([m[n] for n in ok], [w[n] for n in ok]):.2f}")
    print("shared-words rule on the same questions: r with strength {:.2f}, with the judge's closeness {:.2f}".format(
        *(c.r_of(vec(t.means([(r[s], r["brief"], float(r["words_say"] == s.upper())) for r in rows for s in "ab"])), vec(x)) for x in (w, close))))
    briefs, sums = t.pick_briefs(root, names, 120), {m: [] for m in names}
    for k in briefs:
        given = set(re.findall(r"[a-z]{3,}", c.brief(root, k).lower()))
        bags = {m: Counter(x for x in re.findall(r"[a-z]{3,}", c.story(root, m, k).lower()) if x not in given) for m in names}
        df = Counter(x for b in bags.values() for x in b)
        vs = {m: {x: (1 + math.log(n)) * math.log(len(names) / df[x]) for x, n in b.items()} for m, b in bags.items()}
        norm = {m: math.sqrt(sum(v * v for v in d.values())) for m, d in vs.items()}
        for m in names:
            sums[m].append(np.mean([sum(v * vs[n].get(x, 0) for x, v in vs[m].items()) / norm[m] / norm[n] for n in names if t.maker(n) != t.maker(m)]))
    lex = {m: float(np.mean(v)) for m, v in sums.items()}
    print(f"wording shared with other makers' stories (tf-idf, {len(briefs)} briefs): r with strength {c.r_of(vec(lex), vec(w)):.2f}, with the judge's closeness {c.r_of(vec(lex), vec(close)):.2f}")
    for drop in ("gpt-6.3-astra-high", "gpt-oss-120b"):
        ns = [n for n in names if n != drop]
        print(f"without {drop}: r closeness with strength {c.r_of([close[n] for n in ns], [w[n] for n in ns]):.2f}")
