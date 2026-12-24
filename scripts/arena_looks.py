"""Free looks at the finished Arena answers (exploration, after E33; not part of its rules).

    python scripts/arena_looks.py [JUDGE]
"""

import collections
import json
import random
import sys

from storybench.config import DATA
from storybench.metrics.stats import clustered_ci, group_means

FAMILY = {"claude": "Claude", "gemini": "Gemini", "gemma": "Gemma", "gpt": "OpenAI", "chatgpt": "OpenAI", "o3": "OpenAI", "o4": "OpenAI", "qwen": "Qwen", "qwq": "Qwen",
          "mistral": "Mistral", "magistral": "Mistral", "deepseek": "DeepSeek", "grok": "Grok", "llama": "Llama", "amazon": "Amazon"}
family = lambda m: next((v for k, v in FAMILY.items() if m.startswith(k)), "other")  # noqa: E731
show = lambda t: f"{t[0]:.2f} ({t[1]:.2f} to {t[2]:.2f})"  # noqa: E731


def corr(x, y):
    mx, my = sum(x) / len(x), sum(y) / len(y)
    sxy, sxx, syy = (sum((a - p) * (b - q) for a, b in zip(u, v)) for u, v, p, q in ((x, y, mx, my), (x, x, mx, mx), (y, y, my, my)))
    return sxy / (sxx * syy) ** 0.5


if __name__ == "__main__":
    judge = sys.argv[1] if len(sys.argv) > 1 else "claude-sonnet-5.5-cli"
    data = {m: [json.loads(x) for x in open(DATA / "validation" / "arena" / f"arena_{m}_{judge}.jsonl")] for m in ("judge", "humor", "goal", "payoff", "arc")}
    for name, keep in (("lengths within 1.25", lambda r: abs(r["log_length"]) <= 0.223), ("lengths further apart", lambda r: abs(r["log_length"]) > 0.223)):
        print(f"{name}: " + "; ".join(f"{m} {show(clustered_ci((r['group'], r['right']) for r in rs if keep(r)))}" for m, rs in data.items())
              + f"; longer {show(clustered_ci((r['group'], r['longer']) for r in data['judge'] if keep(r)))}; {sum(map(keep, data['judge'])) // 2} pairs")
    val = {m: group_means((r["id"], r["right"]) for r in rs if r["right"] is not None) for m, rs in data.items()}
    info = {r["id"]: r for r in data["judge"]}
    sure = [i for i, v in val["judge"].items() if v != 0.5]
    print(f"judge gives the same answer in both orders on {len(sure) / len(val['judge']):.2f}; right among those {show(clustered_ci((info[i]['group'], val['judge'][i]) for i in sure))}")
    same = [1 - abs(val["humor"][i] - val["judge"][i]) for i in val["judge"]]
    print(f"humor agrees with the judge {sum(same) / len(same):.2f}")

    def table(ids):
        people, ours = collections.defaultdict(list), collections.defaultdict(list)
        for i in ids:
            g, b = family(info[i]["good_model"]), family(info[i]["bad_model"])
            if g != b:
                for f, p, j in ((g, 1, val["judge"][i]), (b, 0, 1 - val["judge"][i])):
                    people[f].append(p)
                    ours[f].append(j)
        return {f: (sum(people[f]) / len(people[f]), sum(ours[f]) / len(ours[f]), len(people[f])) for f in people if len(people[f]) >= 15 and f != "other"}
    t, ids = table(info), sorted(info)
    for f, (p, j, n) in sorted(t.items(), key=lambda kv: -kv[1][0]):
        print(f"  {f}: people {p:.2f}, judge {j:.2f}, {n} pairs")
    rng, rs = random.Random(0), []
    for _ in range(2000):
        s = table(rng.choices(ids, k=len(ids)))
        rs.append(corr([v[0] for v in s.values()], [v[1] for v in s.values()]))
    rs.sort()
    print(f"win rates by family, people against judge: r {corr([v[0] for v in t.values()], [v[1] for v in t.values()]):.2f} (90%: {rs[100]:.2f} to {rs[1899]:.2f}), {len(t)} families")
