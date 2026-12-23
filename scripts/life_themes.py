"""Which life themes do models keep returning to? Free: StoryScope's labels, no model calls (plan-2026-12-23d.md, E25).

    python scripts/life_themes.py data/external/storyscope/features.parquet

One human and five model stories per prompt. Labels were made by a model. "Effective" is the exponential of the entropy: how many
equally common labels would give the same spread. "Same as" is the overlap of a prompt's labels between two writers (Jaccard), minus
what stories for different prompts share.
"""

import math
import random
import re
import sys
from collections import Counter, defaultdict

import pyarrow.parquet as pq

FIELDS = {"PLT_THM_004": "themes", "PLT_THM_006": "basic plot", "PLT_STR_009": "stakes", "AGENT_ATTR_021": "how the main character changes",
          "AGENT_MOT_003": "motives", "SOC_DYN_011": "the central relationship"}
WRITERS = ["human", "gpt", "claude", "gemini", "deepseek", "kimi"]
MIN_SHARE = 0.005  # rarer spellings are label noise


def labels(value) -> frozenset:
    parts = str(value).split("|") if value not in (None, "None", "") else []
    names = (re.sub(r"[^a-z]+", "_", x.split(":")[0].split(" (")[0].lower()).strip("_").replace("_or_", "_") for x in parts)
    return frozenset(x for x in names if x)


def effective(count: Counter) -> float:
    n = sum(count.values())
    return math.exp(-sum(c / n * math.log(c / n) for c in count.values() if c))


def jaccard(a, b) -> float:
    return len(a & b) / len(a | b)


if __name__ == "__main__":
    cols = pq.read_table(sys.argv[1], columns=["prompt_id", "source", *FIELDS]).to_pydict()
    rng = random.Random(0)
    for f, name in FIELDS.items():
        by = defaultdict(dict)
        for p, s, v in zip(cols["prompt_id"], cols["source"], cols[f]):
            by[p][s] = labels(v)
        rows = [r for r in by.values() if all(r.get(w) for w in WRITERS)]
        total = Counter(x for r in rows for w in WRITERS for x in r[w])
        keep = {x for x, c in total.items() if c >= MIN_SHARE * len(rows) * len(WRITERS)}
        rows = [{w: r[w] & keep for w in WRITERS} for r in rows]
        rows = [r for r in rows if all(r.values())]
        n = len(rows)
        count = {w: Counter(x for r in rows for x in r[w]) for w in WRITERS}
        boots = defaultdict(list)
        for _ in range(100):
            pick = rng.choices(rows, k=n)
            e = {w: effective(Counter(x for r in pick for x in r[w])) for w in WRITERS}
            for w in WRITERS[1:]:
                boots[w].append(e["human"] - e[w])
        print(f"\n## {name} ({f}): {n} prompts, {len(keep)} labels")
        for w in WRITERS:
            share = {x: count[w][x] / n for x in keep}
            line = f"  {w:9} effective {effective(count[w]):5.2f}, per story {sum(count[w].values()) / n:.2f}, top: " + ", ".join(
                f"{x[:28]} {s:.2f}" for x, s in sorted(share.items(), key=lambda t: -t[1])[:3])
            if w != "human":
                b = sorted(boots[w])
                line += f" | human minus this {effective(count['human']) - effective(count[w]):+.2f} ({b[5]:+.2f} to {b[94]:+.2f})"
            print(line)
        mean = {x: sum(count[w][x] for w in WRITERS[1:]) / 5 / n for x in keep}
        gap = sorted(keep, key=lambda x: mean[x] - count["human"][x] / n)
        show = lambda xs: ", ".join(f"{x} {count['human'][x] / n:.2f} -> {mean[x]:.2f}" for x in xs)  # noqa: E731
        print("  models more often (human -> model mean): " + show([x for x in gap[::-1] if mean[x] > count["human"][x] / n][:3]))
        print("  models less often: " + show([x for x in gap if mean[x] < count["human"][x] / n][:3]))
        other = rows[1:] + rows[:1]
        def same(pairs):
            return sum(jaccard(r[a], r[b]) - jaccard(r[a], o[b]) for r, o in zip(rows, other) for a, b in pairs) / n / len(pairs)
        mm = [(a, b) for a in WRITERS[1:] for b in WRITERS[1:] if a < b]
        print(f"  agreement on a prompt beyond chance: model-model {same(mm):.3f}, human-model {same([('human', w) for w in WRITERS[1:]]):.3f}")
