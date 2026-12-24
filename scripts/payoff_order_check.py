"""Would checking the quoted lines have saved the payoff question? Free, reads finished answers (exploration, after E27).

    python scripts/payoff_order_check.py [JUDGE]

A story's claim counts only if two quoted lines are found in it with the early one first. A void claim cannot win.
"""

import json
import random
import re
import sys

from storybench.config import DATA
from storybench.metrics.stats import clustered_ci, group_means, mean_ci, paired_diff_ci
from storybench.validate import sabotage
from storybench.validate.checked import claimed
from storybench.validate.litbench import fresh_pairs


def score(rows, texts):
    out = []
    for r in rows:
        good, bad = texts[r["group"]]
        # the stored answer does not say who was A: the scored verdict tells
        w = re.findall(r"WINNER:\W*(A|B|NEITHER)\b", r["text"], re.I)[-1].upper()
        if w == "NEITHER":
            out.append((r["group"], 0.5))
            continue
        good_side = w if r["right"] == 1 else "AB".replace(w, "")
        ok = {s: claimed(r["text"], s, good if s == good_side else bad) is not None for s in "AB"}
        w = w if ok["A"] == ok["B"] == True else "A" if ok["A"] else "B" if ok["B"] else None  # noqa: E712
        out.append((r["group"], 0.5 if w is None else float(w == good_side)))
    return out


if __name__ == "__main__":
    judge = sys.argv[1] if len(sys.argv) > 1 else "claude-sonnet-5.5-cli"
    load = lambda n: [json.loads(x) for x in open(DATA / "validation" / "planted" / f"payoff_{n}_{judge}.jsonl")]  # noqa: E731
    show = lambda t: f"{t[0]:.2f} ({t[1]:.2f} to {t[2]:.2f})"  # noqa: E731
    rng, picked = random.Random(0), sabotage.pick_stories(20)
    texts = {f"{kind}-{k}": ("\n\n".join(x["paras"]), "\n\n".join(sabotage.sabotage(x["paras"], picked[(k + 1) % 20]["paras"], kind, rng)))
             for kind in ("shuffle", "swap") for k, x in enumerate(picked)}
    broken = load("broken")
    for kind in ("shuffle", "swap"):
        rs = [r for r in broken if r["kind"] == kind]
        new = score(rs, texts)
        print(f"intact over {kind}: before {show(clustered_ci((r['group'], r['right']) for r in rs))}, checked {show(clustered_ci(new))}, "
              f"neither {sum(v == 0.5 for _, v in new) / len(new):.2f}")
    pairs = {i: (p["chosen_story"], p["rejected_story"]) for i, p in enumerate(fresh_pairs()[:200])}
    for name in ("people", "people100"):
        rs = load(name)
        new = score(rs, pairs)
        longer = group_means((r["group"], r["longer"]) for r in rs)
        d = paired_diff_ci(group_means(new), longer)
        print(f"{name}: before {show(mean_ci(list(group_means((r['group'], r['right']) for r in rs).values())))}, checked {show(clustered_ci(new))}, "
              f"over the longer story {d[0]:+.2f} ({d[1]:+.2f} to {d[2]:+.2f}), neither {sum(v == 0.5 for _, v in new) / len(new):.2f}")
