"""E46: fit a comparison rule to model labels, holding out whole prompts for both plot and reader tests."""

from __future__ import annotations

import json
import random
import re
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from storybench.config import DATA
from storybench.metrics.stats import clustered_ci
from storybench.runs import read_jsonl
from storybench.validate import arena, closeness, engagement, passages, plot_style, repetition


@dataclass
class Story:
    sentences: np.ndarray
    mean: np.ndarray
    quarters: np.ndarray
    change: np.ndarray
    words: set
    bigrams: set
    style: np.ndarray

    @classmethod
    def make(cls, text: str, v: np.ndarray) -> Story:
        if len(v) < 4:
            raise ValueError("Need at least four sentences to align quarters")
        q = passages.unit(np.array([part.mean(axis=0, dtype=float) for part in np.array_split(v, 4)]))
        tokens = re.findall(r"[a-z]+", text.lower().replace("’", "'"))
        dialogue = np.mean([bool(re.search('["“”]', s)) for s in passages.sentences(text)])
        first = sum(t in {"i", "me", "my", "mine", "myself"} for t in tokens) / max(len(tokens), 1)
        n = len(text.split())
        style = np.array([np.log(n), np.log(n / len(v)), dialogue, first])
        return cls(v, passages.unit(v.mean(axis=0, dtype=float)), q, passages.unit(q[-1] - q[0]),
                   closeness._words(text), set(zip(tokens, tokens[1:])), style)


def features(a: Story, b: Story) -> np.ndarray:
    cos = a.sentences @ b.sentences.T
    nearest = (cos.max(axis=0).mean() + cos.max(axis=1).mean()) / 2
    return np.r_[a.mean @ b.mean, (a.quarters * b.quarters).sum(axis=1).mean(), a.change @ b.change,
                 nearest, len(a.words & b.words) / max(1, len(a.words | b.words)),
                 len(a.bigrams & b.bigrams) / max(1, len(a.bigrams | b.bigrams)), -abs(a.style - b.style)]


def fit(x: np.ndarray, conflict: np.ndarray) -> np.ndarray:
    """Training rows are plot choice minus rival. Each stratum supplies half the total weight."""
    if not 0 < conflict.sum() < len(x):
        raise ValueError("Training needs both agreements and disagreements")
    count = np.where(conflict, conflict.sum(), (~conflict).sum())
    weight = .5 * len(x) / count
    scale = np.sqrt(np.mean(x**2, axis=0))
    scale[scale == 0] = 1
    return arena.fit(x / scale, np.ones(len(x)), sample_weight=weight) / scale


def compare(groups: list, x: np.ndarray, w: np.ndarray) -> dict:
    cosine = engagement.credit(x[:, 0])
    fitted = engagement.credit((x * w).sum(axis=1))
    return {"items": len(groups), "groups": len(set(groups)),
            "learned": clustered_ci(zip(groups, fitted)), "cosine": clustered_ci(zip(groups, cosine)),
            "lead": clustered_ci(zip(groups, fitted - cosine))}


def links_by_text(rows: list[dict], annotations: list[dict]) -> dict[str, str]:
    """Match entire prompt groups via identical stories, ignoring every label in the annotation files."""
    by_text = {}
    for r in rows:
        for k in ("ref", "a", "b"):
            if by_text.setdefault(r[k], r["prompt"]) != r["prompt"]:
                raise ValueError("A model text occurs under multiple prompts")
    links = {}
    for a in annotations:
        for k in ("ref", "story_a", "story_b"):
            s = a["input"][k]
            if s["story"] in by_text and s["model"]:
                p = by_text[s["story"]]
                if links.setdefault(s["wp"], p) != p:
                    raise ValueError("Ambiguous matched prompt")
    if len(set(links.values())) != len(links):
        raise ValueError("Cross-file prompt map is not one-to-one")
    return links


def exclusions(held: set, all_prompts: set, links: dict) -> set:
    """Omit nominal prompts, matched prompts and every possible match for unresolved prompts."""
    extra = all_prompts - set(links.values()) if held - links.keys() else set()
    return held | {links[p] for p in held if p in links} | extra


def held_out(rows: list[dict], people: list[dict], difference: Callable, links: dict) -> tuple[dict, np.ndarray]:
    prompts = sorted({r["prompt"] for r in rows})
    random.Random(0).shuffle(prompts)
    folds = {p: i % 5 for i, p in enumerate(prompts)}
    if any(r["prompt"] not in folds for r in people):
        raise ValueError("Missing prompt for a human comparison")
    x = np.stack([difference(r) for r in rows])
    conflict = np.array([r["answer"] != r["style"] for r in rows])
    fold = np.array([folds[r["prompt"]] for r in rows])
    weights, human_weights, training_sizes = [], [], []
    for i in range(5):
        held = {p for p in prompts if folds[p] == i}
        omit = exclusions(held, set(prompts), links)
        train = np.array([r["prompt"] not in omit for r in rows])
        train_texts = {r[k] for r in rows if r["prompt"] not in omit for k in ("ref", "a", "b")}
        if any(r[k] in train_texts for r in people if folds[r["prompt"]] == i for k in ("ref", "a", "b")):
            raise ValueError("A held-out text also occurs on another training prompt")
        weights.append(fit(x[fold != i], conflict[fold != i]))
        human_weights.append(fit(x[train], conflict[train]))
        training_sizes.append(int(train.sum()))
    w = np.stack(weights)
    plot = compare([r["prompt"] for r, use in zip(rows, conflict) if use], x[conflict], w[fold[conflict]])
    human = compare([r["prompt"] for r in people], np.stack([difference(r) for r in people]),
                    np.stack(human_weights)[[folds[r["prompt"]] for r in people]])
    audit = {"matched_prompts": len(links), "different_ids": sum(k != v for k, v in links.items()),
             "unresolved_items": sum(r["prompt"] not in links for r in people), "human_training_sizes": training_sizes}
    return {"conflicts": plot, "human": human, "overlap_audit": audit}, fit(x, conflict)


def run(*, pilot: bool = False) -> dict:
    _, rows = plot_style.comparisons(read_jsonl(closeness.SAME / "gpt5_closed.jsonl")[1:])
    annotations = json.loads((closeness.SAME / "annotation_india.json").read_text())
    people = [dict(r, prompt=annotations[r["group"]]["input"]["ref"]["wp"])
              for r in closeness.people()[::2] if r["answer"] == r["other"]]
    retold = closeness.retold()
    originals, rewrites = (read_jsonl(DATA / "runs" / k / "stories.jsonl") if pilot else []
                           for k in ("cross-test", "style-swap"))
    if len(people) != 35 or len(rows) != 1984 or len(retold) != 87:
        raise ValueError("Unexpected reference sets")
    if pilot and (len(originals) != 72 or len(rewrites) != 72):
        raise ValueError("Need original pilot stories and plain rewrites for --pilot")
    texts = [r[k] for r in rows + people + retold for k in ("ref", "a", "b")]
    texts.extend(r["text"] for r in originals + rewrites)
    stories = {t: Story.make(t, v) for t, v in passages.vectors(texts)}

    @lru_cache(maxsize=8192)
    def pair(a, b):
        return features(stories[a], stories[b])

    def difference(r):
        return (pair(r["ref"], r["a"]) - pair(r["ref"], r["b"])) * (1 if r["answer"] == "A" else -1)

    result, w = held_out(rows, people, difference, links_by_text(rows, annotations))
    for suite in ("retold", "retold_by"):
        selected = [r for r in retold if r["suite"] == suite]
        result[suite] = compare([r["group"] for r in selected], np.stack([difference(r) for r in selected]), w)
    conflict = result["conflicts"]
    passed = (conflict["learned"][1] > .5 and conflict["lead"][1] > 0 and result["human"]["learned"][0] >= .7
              and min(result[k]["learned"][0] for k in ("retold", "retold_by")) >= .9)
    if pilot:
        result["retrieval"] = repetition.retrieve(originals, rewrites, lambda a, b: pair(a, b) @ w)
        result["candidate"] = bool(passed and result["retrieval"]["top_one"][0] >= .9)
    else:
        result["candidate"] = None if passed else False
    return result
