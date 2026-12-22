"""E5: how often do human and model stories contain earned surprise? Uses StoryScope's published labels; no model calls.

Definition fixed in research/plan-2026-12-22b.md: recontextualization >= 3 and foreshadowing moderate or heavy.
"""
import random
from collections import Counter, defaultdict

import pyarrow.parquet as pq

from storybench.config import DATA

DEPTH, PLANTED = "REV_SUR_003", "REV_SUR_009"
SOURCES = ["human", "claude", "gpt", "gemini", "kimi", "deepseek"]
MEASURES = {
    "earned surprise": lambda d, p: d >= 3 and p,
    "depth >= 3": lambda d, p: d >= 3,
    "depth >= 4": lambda d, p: d >= 4,
    "foreshadowed": lambda d, p: p,
}


def main() -> None:
    rows = pq.read_table(DATA / "external/storyscope/features.parquet",
                         columns=["prompt_id", "source", DEPTH, PLANTED]).to_pylist()
    print("depth values", Counter(r[DEPTH] for r in rows).most_common(8))
    print("foreshadowing values", Counter(r[PLANTED] for r in rows).most_common(8))
    by_prompt: dict = defaultdict(dict)
    for r in rows:
        if str(r[DEPTH])[:1].isdigit():
            planted = (r[PLANTED] or "") in ("moderately_foreshadowed", "heavily_signposted")
            by_prompt[r["prompt_id"]][r["source"]] = (int(str(r[DEPTH])[0]), planted)
    full = [v for v in by_prompt.values() if len(v) == len(SOURCES)]
    print(f"{len(full)} prompts with all six stories labelled\n")
    rng = random.Random(0)
    draws = [Counter(rng.choices(range(len(full)), k=len(full))) for _ in range(300)]
    print("| Measure | " + " | ".join(SOURCES) + " | human minus best model (90% interval) |")
    print("|---|" + "---|" * (len(SOURCES) + 1))
    for name, f in MEASURES.items():
        hits = {s: [bool(f(*v[s])) for v in full] for s in SOURCES}
        rate = {s: sum(h) / len(full) for s, h in hits.items()}
        best = max(SOURCES[1:], key=rate.get)
        diff = [a - b for a, b in zip(hits["human"], hits[best])]
        boot = sorted(sum(diff[i] * k for i, k in d.items()) / len(full) for d in draws)
        print(f"| {name} | " + " | ".join(f"{rate[s]:.3f}" for s in SOURCES)
              + f" | {rate['human'] - rate[best]:+.3f} ({boot[15]:+.3f} to {boot[284]:+.3f}), {best} |")
    print("\nMean depth: " + ", ".join(f"{s} {sum(v[s][0] for v in full) / len(full):.2f}" for s in SOURCES))
    print("Foreshadowed among depth >= 3: " + ", ".join(
        f"{s} {sum(v[s][1] for v in full if v[s][0] >= 3) / max(1, sum(v[s][0] >= 3 for v in full)):.2f}" for s in SOURCES))


if __name__ == "__main__":
    main()
