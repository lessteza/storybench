"""E42: does the order in which subjects recur predict people's engagement? Plan dated 2026-12-27."""

from __future__ import annotations

import random
import re
from collections import defaultdict

import numpy as np

from storybench.metrics.stats import clustered_ci
from storybench.runs import paragraphs
from storybench.validate import arena, hanna, litbench, passages

BASE = ("log_words", "log_words_per_sentence", "log_paragraphs", "dialogue", "vocabulary", "similarity")
ORDER = ("adjacency", "late_change", "opening_return", "mean_return", "final_return")
K = 8


def sections(vectors: np.ndarray) -> np.ndarray:
    if len(vectors) < K:
        raise ValueError("Need at least eight sentences")
    return passages.unit(np.array([v.mean(axis=0, dtype=float) for v in np.array_split(vectors, K)]))


def relatedness(s: np.ndarray) -> float:
    return float(s[np.triu_indices(K, 1)].mean())


def order_features(blocks: np.ndarray) -> np.ndarray:
    s = blocks @ blocks.T
    adjacent = s.diagonal(offset=1)
    # A topic that never went away is a weak return. Compare each link to BOTH inward neighbours.
    returns = [max(s[i, j] - (s[i - 1, j] + s[i, j + 1]) / 2 for j in range(i - 2)) for i in range(3, K)]
    return np.array([adjacent.mean() - relatedness(s), adjacent[-3:].mean() - adjacent[:3].mean(),
                     s[0, -1] - s[0, 2:6].mean(), np.mean(returns), returns[-1]])


def features(text: str, blocks: np.ndarray) -> np.ndarray:
    lines = passages.sentences(text)
    n = len(text.split())
    tokens = re.findall(r"\w+", text.lower())
    base = [np.log(n), np.log(n / len(lines)), np.log(max(1, len(paragraphs(text)))),
            np.mean([bool(re.search('["“”]', s)) for s in lines]),
            len(set(tokens)) / max(1, len(tokens)), relatedness(blocks @ blocks.T)]
    return np.r_[base, order_features(blocks)]


def shuffle_middle(x: np.ndarray, rng: random.Random) -> np.ndarray:
    order = list(range(1, K - 1))
    while order == sorted(order):
        rng.shuffle(order)
    return x[[0, *order, K - 1]]


def weights(differences: np.ndarray) -> np.ndarray:
    """Chosen minus rejected, with no intercept. Negating both order and outcome gives the same loss."""
    scale = np.sqrt((differences ** 2).mean(axis=0))
    scale[scale == 0] = 1
    return arena.fit(differences / scale, np.ones(len(differences)), ridge=1) / scale


def splits(pairs: list[tuple[str, str, str]], folds: int = 5):
    prompts = sorted({p for p, _, _ in pairs})
    if len(prompts) < folds:
        raise ValueError("Too few prompts for grouped validation")
    random.Random(0).shuffle(prompts)
    assignment = {p: i % folds for i, p in enumerate(prompts)}
    for f in range(folds):
        test = [i for i, (p, _, _) in enumerate(pairs) if assignment[p] == f]
        seen = {text for i in test for text in pairs[i][1:]}
        train = [i for i, (p, a, b) in enumerate(pairs) if assignment[p] != f and a not in seen and b not in seen]
        yield train, test


def credit(margin: np.ndarray) -> np.ndarray:
    return .5 * (1 + np.sign(margin))


def evaluate(pairs: list[tuple[str, str, str]], blocks: dict[str, np.ndarray]) -> tuple[dict, np.ndarray]:
    xs = {t: features(t, x) for t, x in blocks.items()}
    x = np.stack([xs[a] - xs[b] for _, a, b in pairs])
    base = len(BASE)
    wb, wf = np.empty_like(x[:, :base]), np.empty_like(x)
    for train, test in splits(pairs):
        wb[test] = weights(x[train, :base])
        wf[test] = weights(x[train])

    plain = (wb * x[:, :base]).sum(axis=1)
    full = (wf * x).sum(axis=1)
    order = (wf[:, base:] * x[:, base:]).sum(axis=1)
    rng = random.Random(0)
    shuffled = {t: order_features(shuffle_middle(v, rng)) for t, v in blocks.items()}
    controls = defaultdict(list)
    for i, (_, a, b) in enumerate(pairs):
        for t, rival in ((a, b), (b, a)):
            swap = order_features(np.vstack((blocks[t][:-2], blocks[rival][-2:])))
            for key, other in (("middle", shuffled[t]), ("ending", swap)):
                delta = wf[i, base:] @ (xs[t][base:] - other)
                controls[key].append(credit(delta))

    prompts = [p for p, _, _ in pairs]
    result = {}
    length = x[:, 0]
    baseline_loss, full_loss = np.logaddexp(0, -plain), np.logaddexp(0, -full)
    for label, keep in (("all", np.ones(len(x), dtype=bool)), ("similar_length", np.abs(length) <= np.log(1.25) + 1e-12)):
        ids = np.flatnonzero(keep)
        groups = [prompts[i] for i in ids]

        def ci(values):
            return clustered_ci(zip(groups, values[ids]))

        unequal = [i for i in ids if length[i] != 0]
        result[label] = {"pairs": len(ids), "prompts": len(set(groups)),
                         "baseline_loss": ci(baseline_loss), "full_loss": ci(full_loss),
                         "loss_change": ci(full_loss - baseline_loss),
                         "picks_longer": clustered_ci((prompts[i], credit(full[i] * length[i])) for i in unequal),
                         "agreement": {k: ci(credit(m)) for k, m in (("longer", length), ("baseline", plain),
                                                                    ("full", full), ("order_only", order))}}
    result["intact"] = {k: clustered_ci(zip(prompts, np.array(v).reshape(-1, 2).mean(axis=1))) for k, v in controls.items()}
    return result, weights(x)[base:]


def prompt_products(groups: list[str], z: np.ndarray, draws: int) -> np.ndarray:
    """Original and bootstrap cross-products after projecting out prompt effects."""
    by = defaultdict(list)
    for g, row in zip(groups, z, strict=True):
        by[g].append(row)
    grams = []
    for rows in by.values():
        centered = rows - np.mean(rows, axis=0)
        grams.append(centered.T @ centered)
    p = len(by)
    counts = np.random.default_rng(0).multinomial(p, np.ones(p) / p, size=draws)
    return np.einsum("bp,pij->bij", np.vstack([np.ones(p), counts]), np.array(grams))


def partial_ci(groups: list[str], outcome: np.ndarray, prediction: np.ndarray,
               controls: np.ndarray, draws: int = 2000) -> list[float]:
    """Partial r. Refit the remaining controls for each bootstrap draw of prompts."""
    products = prompt_products(groups, np.column_stack([outcome, prediction, controls]), draws)
    cross, design = products[:, :2, 2:], products[:, 2:, 2:]
    residual = products[:, :2, :2] - cross @ np.linalg.pinv(design, hermitian=True) @ cross.transpose(0, 2, 1)
    if np.any(residual[:, [0, 1], [0, 1]] <= 0):
        raise ValueError("No residual variation for a partial correlation")
    r = residual[:, 0, 1] / np.sqrt(residual[:, 0, 0] * residual[:, 1, 1])
    return [float(r[0]), *np.quantile(r[1:], [.05, .95]).tolist()]


def transfer(rows: list[dict], order_weights: np.ndarray) -> dict:
    lookup = {t: order_features(sections(v)) @ order_weights for t, v in passages.vectors(r["text"] for r in rows)}
    systems = sorted({r["system"] for r in rows})
    controls = np.array([[np.log(len(r["text"].split())), *(r["system"] == k for k in systems[1:])] for r in rows])
    prompts = [r["prompt"] for r in rows]
    pred = np.array([lookup[r["text"]] for r in rows])
    target = np.array([r["human"]["Engagement"] for r in rows])
    coherence = np.array([r["human"]["Coherence"] for r in rows])
    return {"stories": len(rows), "prompts": len(set(prompts)), "systems": len(systems),
            "engagement": partial_ci(prompts, target, pred, controls),
            "with_coherence": partial_ci(prompts, target, pred, np.column_stack([controls, coherence]))}


def run() -> dict:
    items = litbench.load_pairs(10**6)
    pairs = [(r["prompt"], r["chosen_story"], r["rejected_story"]) for r in items]
    usable = {t for t in {s for _, a, b in pairs for s in (a, b)} if len(passages.sentences(t)) >= K}
    pairs = [(p, a, b) for p, a, b in pairs if a in usable and b in usable]
    blocks = {t: sections(v) for t, v in passages.vectors(s for _, a, b in pairs for s in (a, b))}
    data, w = evaluate(pairs, blocks)
    stories = hanna.load_hanna()
    rows = [s for s in stories if len(passages.sentences(s["text"])) >= K]
    prompts = {p for p, _, _ in pairs}
    if any(s["text"] in blocks or s["prompt"] in prompts for s in rows):
        raise ValueError("The transfer test shares prompts or stories with training")
    direct = transfer(rows, w)
    r = direct["engagement"]
    passed = (data["all"]["loss_change"][2] < 0 and min(s[0] for s in data["intact"].values()) >= .75
              and r[0] >= .10 and r[1] > 0)
    return {"litbench": data, "hanna": direct, "excluded_pairs": len(items) - len(pairs),
            "excluded_stories": len(stories) - len(rows), "order_weights": dict(zip(ORDER, w.tolist())),
            "candidate": bool(passed)}
