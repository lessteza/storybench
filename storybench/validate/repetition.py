"""E43: excess self-similarity, with writer and assignment controls. See research/plan-2026-12-27.md."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from itertools import chain

import numpy as np

from storybench.config import DATA
from storybench.metrics.stats import clustered_ci
from storybench.runs import read_jsonl
from storybench.validate import closeness, passages


def contrasts(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """x[prompt, writer, sample, dimension]. Return same-prompt gaps and the full placebo matrix."""
    if x.ndim != 4 or x.shape[2] != 2 or min(x.shape[:2]) < 2:
        raise ValueError("Need two samples per writer and at least two writers and prompts")
    midpoint = x.mean(axis=2)
    rivals = (midpoint.sum(axis=1, keepdims=True) - midpoint) / (x.shape[1] - 1)
    own = (x[:, :, 0] * x[:, :, 1]).sum(axis=-1)
    same = own - (midpoint * rivals).sum(axis=-1)
    # Taking dot products of midpoints averages all four sample pairings. Never renormalize them.
    placebo = np.einsum("pwd,qwd->pqw", midpoint, midpoint - rivals)
    placebo[np.diag_indices(len(x))] = 0
    return same, placebo


def estimates(same: np.ndarray, placebo: np.ndarray, counts: np.ndarray) -> np.ndarray:
    """Each row weights prompts by bootstrap multiplicity. Never compare a prompt to a copy of itself."""
    n = counts.sum(axis=1)
    den = n**2 - (counts**2).sum(axis=1)
    if np.any(den <= 0):
        raise ValueError("A placebo needs two distinct prompts")
    cross = np.einsum("bp,bq,pqw->bw", counts, counts, placebo, optimize=True) / den[:, None]
    return counts @ same / n[:, None] - cross


def permutation_p(x: np.ndarray, observed: float, draws: int = 2000) -> float:
    """Randomly pair and label the 2W stories independently in each prompt. One-sided, add-one p."""
    rng = np.random.default_rng(0)
    p, w, _, dim = x.shape
    pool = x.reshape(p, 2 * w, dim)
    hits = 0
    for _ in range(draws):
        order = rng.permuted(np.broadcast_to(np.arange(2 * w), (p, 2 * w)), axis=1)
        same, placebo = contrasts(pool[np.arange(p)[:, None], order].reshape(x.shape))
        value = same.mean() - placebo.sum() / (p * (p - 1) * w)
        hits += value >= observed - 1e-12
    return float((hits + 1) / (draws + 1))


def summary(x: np.ndarray, writers: list[str], *, draws: int = 2000, permute: bool = False,
            other: np.ndarray | None = None) -> dict:
    p = len(x)
    if other is None:
        same, placebo = contrasts(x)
    else:
        if other.shape != x.shape or permute:
            raise ValueError("Cross-summarizer runs require aligned arrays and no permutation")
        # Polarization: retain only (x_i · y_j + y_i · x_j) / 2 in every dot product.
        plus, minus = contrasts((x + other) / 2), contrasts((x - other) / 2)
        same, placebo = plus[0] - minus[0], plus[1] - minus[1]
    raw = same.mean(axis=0)
    off = placebo.sum(axis=(0, 1)) / (p * (p - 1))
    point = raw - off
    counts = np.random.default_rng(0).multinomial(p, np.ones(p) / p, size=draws)
    valid = counts.max(axis=1) < p
    boots = estimates(same, placebo, counts[valid])

    def ci(y, bs):
        return [float(y), *np.quantile(bs, [0.05, 0.95]).tolist()]

    result = {"prompts": p, "same": float(raw.mean()), "placebo": float(off.mean()),
              "corrected": ci(point.mean(), boots.mean(axis=1)), "bootstrap_draws": int(valid.sum()),
              "writers": {w: ci(point[i], boots[:, i]) for i, w in enumerate(writers)}}
    if permute:
        result["permutation_p"] = permutation_p(x, float(point.mean()), draws)
    return result


def released() -> list[dict]:
    """Extract distinct text only. Neither the verdict nor availability of a verdict affects selection."""
    rows = {}
    for triplet in read_jsonl(closeness.SAME / "gpt5_closed.jsonl")[1:]:
        for key in ("ref", "story_a", "story_b"):
            r = triplet[key]
            if w := closeness._model(r):
                rows[r["wp"], w, r["story"]] = {"prompt_id": r["wp"], "writer": w, "text": r["story"]}
    return list(rows.values())


def matrix(rows: list[dict], vectors: dict[str, np.ndarray]) -> tuple[np.ndarray, list[str]]:
    grouped = defaultdict(list)
    for r in rows:
        grouped[r["prompt_id"], r["writer"]].append(r["text"])
    writers = sorted({w for _, w in grouped})
    prompts = sorted({p for p, _ in grouped})
    # Identical samples are legitimate when distinct generation records are available.
    if any(len(grouped[p, w]) != 2 for p in prompts for w in writers):
        raise ValueError("Expected exactly two samples for every prompt and writer")
    x = np.array([[[vectors[t] for t in sorted(grouped[p, w])] for w in writers] for p in prompts], dtype=float)
    return x, writers


def checks(items: list[dict], vectors: dict[str, np.ndarray]) -> dict:
    out = {}
    for suite in ("people", "retold", "retold_by"):
        scores, words = [], []
        for r in items:
            if r["suite"] != suite or r.get("other", r["answer"]) != r["answer"]:
                continue
            group = r.get("prompt_id", r["group"])
            ref, a, b = (vectors[r[k]] for k in ("ref", "a", "b"))
            margin = (ref @ a - ref @ b) * (1 if r["answer"] == "A" else -1)
            scores.append((group, float((np.sign(margin) + 1) / 2)))
            words.append((group, closeness.rules(r)["words"]))
        out[suite] = {"items": len(scores), "groups": len({g for g, _ in scores}),
                      "encoder": clustered_ci(scores), "words": clustered_ci(words)}
    return out


def retrieve(originals: list[dict], rewrites: list[dict], score: Callable[[str, str], float]) -> dict:
    """Fraction of originals retrieving their own rewrite first. Equal top scores split credit."""
    keys = ("story_id", "prompt_id", "writer")
    if sorted(tuple(r[k] for k in keys) for r in originals) != sorted(tuple(r[k] for k in keys) for r in rewrites):
        raise ValueError("Originals and rewrites do not match")
    hits = []
    for r in originals:
        candidates = [s for s in rewrites if s["prompt_id"] == r["prompt_id"]]
        scores = {s["story_id"]: score(r["text"], s["text"]) for s in candidates}
        best = max(scores.values())
        hits.append((r["prompt_id"], float(scores[r["story_id"]] == best) / sum(v == best for v in scores.values())))
    return {"items": len(hits), "top_one": clustered_ci(hits)}


def run(*, pilot: bool = False) -> dict:
    # Cosine is symmetric under A/B exchange, so retain one order per human item.
    people = closeness.people()[::2]
    items = people + closeness.retold()
    rows = released()
    if len(people) != 43 or len(rows) != 44 * 4 * 2:
        raise ValueError("Unexpected E11 sample. Check the public files.")
    originals, rewrites = (read_jsonl(DATA / "runs" / run_id / "stories.jsonl") if pilot else []
                           for run_id in ("cross-test", "style-swap"))
    if pilot and (len(originals) != 72 or len(rewrites) != 72):
        raise ValueError("Need 72 cross-test stories and 72 style-swap rewrites for --pilot")
    texts = chain((r[k] for r in items for k in ("ref", "a", "b")), (r["text"] for r in rows + originals + rewrites))
    vectors = {t: passages.unit(v.mean(axis=0, dtype=float)) for t, v in passages.vectors(texts)}
    control = checks(items, vectors)
    x, writers = matrix(rows, vectors)
    if x.shape[:3] != (44, 4, 2) or [control[k]["items"] for k in control] != [35, 50, 37]:
        raise ValueError("Unexpected matched sample or retelling set")
    main = summary(x, writers, permute=True)
    result = {"checks": control, "released": main}
    people_score = control["people"]["encoder"]
    passed = (people_score[0] >= .70 and people_score[1] > .50
              and min(control[k]["encoder"][0] for k in ("retold", "retold_by")) >= .90
              and main["corrected"][1] > 0 and main["permutation_p"] < .05)
    if pilot:
        retrieval = retrieve(originals, rewrites, lambda x, y: vectors[x] @ vectors[y])
        before, after = (summary(*matrix(rs, vectors)) for rs in (originals, rewrites))
        result["pilot"] = {"retrieval": retrieval, "originals": before, "rewrites": after}
        result["candidate"] = bool(passed and retrieval["top_one"][0] >= .90)
        result["positive_transfer"] = bool(min(before["corrected"][0], after["corrected"][0]) > 0)
    else:
        result["candidate"] = None if passed else False
        result["positive_transfer"] = None
    return result
