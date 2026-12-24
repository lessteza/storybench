"""Where do model judges rank a maker above or below people? (exploration, after E36 A)

    python scripts/judges_vs_people.py CLONE_OF_LECHMAZUR_WRITING
"""

import collections
import random
import sys
from pathlib import Path

import numpy as np

from storybench.config import DATA
from storybench.validate import arena, current

MAKER = {"Claude": "Anthropic", "GPT": "OpenAI", "Gem": "Google", "Mistral": "Mistral", "MiniMax": "MiniMax", "Muse": "Meta", "Qwen": "Alibaba", "GLM": "Z.ai", "Kimi": "Moonshot", "Grok": "xAI",
         "DeepSeek": "DeepSeek", "Xiaomi": "Xiaomi", "ByteDance": "ByteDance"}

if __name__ == "__main__":
    root = Path(sys.argv[1])
    table, score = current.their_table(root), arena.board(DATA / "external" / "arena-board", current.DATE)
    names = dict(current.STORIES.values()) | current.TABLE_ONLY
    x, y = np.array([score[v] for v in names.values()]), np.array([table[k] for k in names])
    zx, zy = (x - x.mean()) / x.std(), (y - y.mean()) / y.std()
    gap = dict(zip(names, zy - zx))
    by = collections.defaultdict(list)
    for n, g in gap.items():
        by[next((m for k, m in MAKER.items() if n.startswith(k)), "other")].append(g)
    print("Judges minus people, in standard deviations, by maker")
    for m, g in sorted(by.items(), key=lambda kv: -np.mean(kv[1])):
        if len(g) > 1:
            print(f"  {m} ({len(g)}): {np.mean(g):+.2f}")
    print("most above:", [(n, round(float(g), 1)) for n, g in sorted(gap.items(), key=lambda kv: -kv[1])[:8]])
    print("most below:", [(n, round(float(g), 1)) for n, g in sorted(gap.items(), key=lambda kv: kv[1])[:8]])
    for drop in ("Anthropic", "OpenAI", "Google"):
        keep = [i for i, n in enumerate(names) if next((m for k, m in MAKER.items() if n.startswith(k)), "other") != drop]
        print(f"without {drop}: r {np.corrcoef(x[keep], y[keep])[0, 1]:.2f}")
    rng, gg = random.Random(0), by["Google"]
    bs = sorted(np.mean(rng.choices(gg, k=len(gg))) for _ in range(2000))
    print(f"Google {np.mean(gg):+.2f} ({bs[100]:+.2f} to {bs[-100]:+.2f})")
