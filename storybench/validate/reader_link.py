"""E45: surprise, coherence and engagement supplied by three different HANNA readers."""

from __future__ import annotations

import csv
import itertools
from collections import defaultdict
from pathlib import Path

import numpy as np

from storybench.validate.engagement import prompt_products
from storybench.validate.hanna import HANNA_CSV


def observations(rows: list[dict], *, shared: bool = False) -> tuple[list[str], np.ndarray]:
    """Center ratings per reader before assigning roles. Never infer identities from file order."""
    fields = ("Surprise", "Coherence", "Engagement")
    ratings = np.array([[float(r[k]) for k in fields] for r in rows])
    readers, stories = defaultdict(list), defaultdict(list)
    systems = sorted({r["Model"] for r in rows})
    for i, r in enumerate(rows):
        readers[r["Worker ID"]].append(i)
        stories[r["Story ID"]].append(i)
    for idx in readers.values():
        ratings[idx] -= ratings[idx].mean(axis=0)
    ratings /= ratings.std(axis=0)
    prompts, points = [], []
    for idx in stories.values():
        if len(idx) != 3 or len({rows[i]["Worker ID"] for i in idx}) != 3:
            raise ValueError("Each story needs three distinct readers")
        row = rows[idx[0]]
        control = [np.log(len(row["Story"].split())), *(row["Model"] == s for s in systems[1:])]
        roles = ((i, i, i) for i in idx) if shared else itertools.permutations(idx)
        for a, b, c in roles:
            x, y, z = ratings[a, 0], ratings[b, 1], ratings[c, 2]
            prompts.append(row["Prompt"])
            points.append([x, y, x * y, *control, z])
    return prompts, np.asarray(points)


def slopes(prompts: list[str], points: np.ndarray, draws: int = 2000) -> dict:
    grams = prompt_products(prompts, points, draws)
    beta = (np.linalg.pinv(grams[:, :-1, :-1], hermitian=True) @ grams[:, :-1, -1:])[:, :, 0]

    def ci(b):
        return [float(b[0]), *np.quantile(b[1:], [.05, .95]).tolist()]

    return {"average": ci(beta[:, 0]), "interaction": ci(beta[:, 2]), "high": ci(beta[:, 0] + beta[:, 2])}


def run(path: Path = HANNA_CSV) -> dict:
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    separate = slopes(*observations(rows))
    shared = slopes(*observations(rows, shared=True))
    return {"stories": len({r["Story ID"] for r in rows}), "prompts": len({r["Prompt"] for r in rows}),
            "workers": len({r["Worker ID"] for r in rows}), "separate": separate, "shared": shared,
            "high_positive": separate["high"][1] > 0, "amplification": separate["interaction"][1] > 0}
