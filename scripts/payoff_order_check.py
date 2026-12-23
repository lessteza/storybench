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
from storybench.validate.litbench import fresh_pairs
from storybench.validate.reinterp_check import find_pos


def halves(answer: str) -> dict:
    """The part of the answer about each story."""
    at = [(m.start(), m.group(1)) for m in re.finditer(r"^\W*story ([AB])\b", answer, re.I | re.M)]
    first = {}
    for pos, s in at:
        first.setdefault(s.upper(), pos)
    end = answer.rfind("WINNER")
    order = sorted((p, s) for s, p in first.items())
    return {s: answer[p:(order[i + 1][0] if i + 1 < len(order) else end)] for i, (p, s) in enumerate(order)}


def valid(part: str, text: str) -> bool:
    found = [find_pos(q, text) for q in re.findall(r'["“]([^"”]{12,})["”]', part)]
    found = [f for f in found if f != -1]
    return len(found) >= 2 and found[0] < found[1]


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
        h = halves(r["text"])
        ok = {s: valid(h.get(s, ""), good if s == good_side else bad) for s in "AB"}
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
